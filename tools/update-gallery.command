#!/bin/zsh
set -eu

repo="${PORTFOLIO_REPO:-$HOME/Documents/photo-portfolio}"
source_dir="${PORTFOLIO_SOURCE:-$HOME/Pictures/портфолио}"
if [[ ! -f "$repo/tools/update_gallery.py" ]]; then
  print -u2 "Не найден проект: $repo"
  exit 1
fi

cd "$repo"
/usr/bin/env python3 tools/update_gallery.py --source "$source_dir" "$@"
print '\nЛокальные изменения (скрипт не делает коммит и не публикует):'
git status --short -- docs/