#!/usr/bin/env bash
# Sube al repositorio los archivos de estado del bot, si han cambiado.
set -e

for file in seen.json state.json approved.json; do
  if [ -f "$file" ]; then git add "$file"; fi
done
if git diff --cached --quiet; then
  echo "Sin cambios en el estado"
  exit 0
fi
git config user.name "github-actions[bot]"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
git commit -m "chore: actualizar estado del bot"
git pull --rebase
git push
