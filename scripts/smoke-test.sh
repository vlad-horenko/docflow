#!/usr/bin/env bash
# Smoke-тест DocFlow: перевірка працездатності після запуску або розгортання.
#
#   scripts/smoke-test.sh BASE_URL [EXPECTED_VERSION] [--full]
#
#   BASE_URL          адреса входу в систему, наприклад http://localhost:8080
#   EXPECTED_VERSION  якщо задано — /healthz має повідомляти саме цю версію
#   --full            додатково виконати наскрізний сценарій через REST API
#                     (створює тестову організацію; для CI, не для production)
#
# Код завершення 0 — усі перевірки пройдено; інакше 1 (сигнал про невдалий реліз).
set -euo pipefail

BASE_URL="${1:?не задано BASE_URL}"
EXPECTED_VERSION=""
FULL=0
shift
for arg in "$@"; do
  case "$arg" in
    --full) FULL=1 ;;
    *) EXPECTED_VERSION="$arg" ;;
  esac
done

RETRIES="${SMOKE_RETRIES:-15}"
DELAY="${SMOKE_DELAY:-4}"
fail() { echo "SMOKE TEST FAILED: $*" >&2; exit 1; }

echo "== 1. Очікування HTTP 200 від ${BASE_URL}/healthz (до ${RETRIES} спроб)"
code=000
for attempt in $(seq 1 "$RETRIES"); do
  code=$(curl -s -o /tmp/smoke_healthz.json -w '%{http_code}' --max-time 5 "${BASE_URL}/healthz" || true)
  echo "   спроба ${attempt}: HTTP ${code}"
  [ "$code" = "200" ] && break
  sleep "$DELAY"
done
[ "$code" = "200" ] || fail "/healthz повернув HTTP ${code}"
echo "   відповідь: $(cat /tmp/smoke_healthz.json)"

if [ -n "$EXPECTED_VERSION" ]; then
  echo "== 2. Перевірка версії (очікується ${EXPECTED_VERSION})"
  grep -q "\"version\":\"${EXPECTED_VERSION}\"" /tmp/smoke_healthz.json \
    || fail "працює інша версія: $(cat /tmp/smoke_healthz.json)"
  echo "   OK"
fi

echo "== 3. Готовність залежностей: ${BASE_URL}/readyz"
code=$(curl -s -o /tmp/smoke_readyz.json -w '%{http_code}' --max-time 5 "${BASE_URL}/readyz" || true)
echo "   HTTP ${code}: $(cat /tmp/smoke_readyz.json 2>/dev/null)"
[ "$code" = "200" ] || fail "/readyz повернув HTTP ${code}"

echo "== 4. Веб-інтерфейс: ${BASE_URL}/"
code=$(curl -s -o /tmp/smoke_index.html -w '%{http_code}' --max-time 5 "${BASE_URL}/" || true)
echo "   HTTP ${code}"
[ "$code" = "200" ] || fail "головна сторінка повернула HTTP ${code}"
grep -q '<div id="root">' /tmp/smoke_index.html || fail "головна сторінка не містить застосунку"

echo "== 5. Метрики не публікуються назовні: ${BASE_URL}/metrics"
code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 "${BASE_URL}/metrics" || true)
echo "   HTTP ${code}"
[ "$code" = "404" ] || fail "/metrics доступний ззовні (HTTP ${code})"

if [ "$FULL" = "1" ]; then
  echo "== 6. Наскрізний сценарій: організація -> документ -> погодження -> статистика"
  api="${BASE_URL}/api/v1"
  json='Content-Type: application/json'
  org=$(curl -sf -X POST "${api}/organizations" -H "$json" -d "{\"name\":\"smoke-$(date +%s)-$$\"}") \
    || fail "не вдалося створити організацію"
  key=$(printf '%s' "$org" | sed -E 's/.*"api_key":"([^"]+)".*/\1/')
  doc=$(curl -sf -X POST "${api}/documents" -H "$json" -H "X-API-Key: ${key}" \
    -d '{"title":"Smoke test document","doc_type":"act","author":"CI Robot"}') || fail "не вдалося створити документ"
  id=$(printf '%s' "$doc" | sed -E 's/^\{"id":([0-9]+),.*/\1/')
  curl -sf -X POST "${api}/documents/${id}/submit" -H "$json" -H "X-API-Key: ${key}" -d '{"actor":"CI Robot"}' > /dev/null \
    || fail "submit не виконано"
  curl -sf -X POST "${api}/documents/${id}/approve" -H "$json" -H "X-API-Key: ${key}" -d '{"actor":"CI Approver"}' > /dev/null \
    || fail "approve не виконано"
  stats=$(curl -sf "${api}/stats" -H "X-API-Key: ${key}") || fail "статистика недоступна"
  echo "   статистика: ${stats}"
  printf '%s' "$stats" | grep -q '"approved":1' || fail "очікувався 1 погоджений документ"
  code=$(curl -s -o /dev/null -w '%{http_code}' "${api}/documents" -H 'X-API-Key: invalid')
  [ "$code" = "401" ] || fail "запит із невірним ключем повернув HTTP ${code}, очікувалось 401"
  echo "   OK"
fi

echo "SMOKE TEST PASSED"
