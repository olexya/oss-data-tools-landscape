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
git pull --rebase origin "$branch"
git push origin "HEAD:$branch"

if [ "$branch" = main ]; then
  gh workflow run build-site.yml --ref main
fi
