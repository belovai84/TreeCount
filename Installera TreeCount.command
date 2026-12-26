#!/bin/bash
# Double-click this file once in Finder, then start TreeCount.app normally.
set -u
root="$(cd "$(dirname "$0")" && pwd -P)" || exit 1
printf '\nTreeCount – lokal installation / local installation\n\n'
printf 'Installerar en separat Python-miljö. Gamla TreeCount-versioner behövs inte.\n'
printf 'Requires internet for the first setup; analysis then runs locally.\n\n'
mkdir -p "$HOME/Library/Logs" || exit 1
log="$HOME/Library/Logs/TreeCount-setup.log"
set -o pipefail
/bin/bash "$root/TreeCount.app/Contents/MacOS/setup-runtime.sh" 2>&1 | tee "$log"
status=$?
if [ "$status" -eq 0 ]; then
  printf '\nKLART / READY! Öppna / Open TreeCount.app.\n'
else
  printf '\nInstallationen misslyckades / Setup failed. Logg / Log: %s\n' "$log"
fi
exit "$status"
