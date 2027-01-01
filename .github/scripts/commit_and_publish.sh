#!/usr/bin/env bash
# Usage : commit_and_publish.sh "message" fichier...
# Enregistre les fichiers modifiés, les pousse, puis relance la publication du site
# (un push fait avec le jeton GitHub ne la déclenche pas tout seul).
set -euo pipefail

message=$1
shift
branch=${GITHUB_REF_NAME:?}

git config user.name "github-actions[bot]"
git config user.email "github-actions[bot]@users.noreply.github.com"
git add -- "$@"
if git diff --staged --quiet; then
  echo "Aucun changement"
  exit 0
fi
git commit -m "$message"

# Un autre robot peut pousser au même moment : se recaler et réessayer.
for attempt in 1 2 3 4 5; do
  git pull --rebase origin "$branch"
  git push origin "HEAD:$branch" && break
  [ "$attempt" -lt 5 ] || { echo "::error::Envoi impossible après 5 essais"; exit 1; }
  sleep $((attempt * 3))
done

if [ "$branch" = main ]; then
  gh workflow run build-site.yml --ref main
fi
