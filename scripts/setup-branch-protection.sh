#!/usr/bin/env bash
# Налаштування захисту гілки main через GitHub CLI (альтернатива ручному налаштуванню в UI).
#   gh auth login
#   ./scripts/setup-branch-protection.sh OWNER/REPO
# Правила: заборона прямого push (лише через Pull Request), щонайменше одне схвалення,
# обов'язкові успішні перевірки CI, заборона force-push і видалення гілки.
set -euo pipefail
REPO="${1:?вкажіть репозиторій у форматі OWNER/REPO}"

gh api --method PUT "repos/${REPO}/branches/main/protection" --input - <<'JSON'
{
  "required_status_checks": {
    "strict": true,
    "contexts": [
      "Lint",
      "Test backend",
      "Test frontend",
      "Integration (Docker Compose smoke test)",
      "Security scan (Trivy fs + config)",
      "Build, scan & push (api)",
      "Build, scan & push (web)"
    ]
  },
  "enforce_admins": true,
  "required_pull_request_reviews": {
    "required_approving_review_count": 1,
    "dismiss_stale_reviews": true,
    "require_code_owner_reviews": false
  },
  "restrictions": null,
  "required_linear_history": true,
  "allow_force_pushes": false,
  "allow_deletions": false,
  "required_conversation_resolution": true
}
JSON
echo "Захист гілки main у ${REPO} налаштовано."
