#!/usr/bin/env bash
# Рендеринг архітектурних діаграм у PNG (вихідний код -> docs/architecture/img).
#
# Потрібно: Java 17+, structurizr-cli (https://github.com/structurizr/cli),
#           plantuml.jar, @mermaid-js/mermaid-cli (mmdc).
#   STRUCTURIZR_CLI=/path/to/structurizr.sh PLANTUML_JAR=/path/to/plantuml.jar ./render.sh
set -euo pipefail
cd "$(dirname "$0")"

STRUCTURIZR_CLI="${STRUCTURIZR_CLI:-structurizr.sh}"
PLANTUML_JAR="${PLANTUML_JAR:-plantuml.jar}"
MMDC="${MMDC:-mmdc}"
TMP="$(mktemp -d)"
mkdir -p img

# 1) Structurizr DSL -> C4-PlantUML -> PNG
"$STRUCTURIZR_CLI" export -workspace workspace.dsl -format plantuml/c4plantuml -output "$TMP/puml"
java -Djava.awt.headless=true -jar "$PLANTUML_JAR" -tpng -Sdpi=130 -o "$TMP/png" "$TMP"/puml/*.puml
cp "$TMP/png/structurizr-C4-L1-SystemContext.png" img/c4-l1-system-context.png
cp "$TMP/png/structurizr-C4-L2-Container.png" img/c4-l2-container.png
cp "$TMP/png/structurizr-Deployment-Production.png" img/deployment-production.png

# 2) Mermaid -> PNG
for name in c4-context c4-container devops-lifecycle; do
  "$MMDC" -i "$name.mmd" -o "img/mermaid-$name.png" -b white -s 2 ${MMDC_ARGS:-}
done
echo "Готово: $(ls img | wc -l) файлів у docs/architecture/img"
