#!/bin/bash
# Install the base dependencies once. No reference to earlier TreeCount folders.
set -eu
unset PYTHONHOME PYTHONPATH VIRTUAL_ENV
here="$(cd "$(dirname "$0")" && pwd -P)"
source "$here/runtime.sh"
requirements="$here/../Resources/requirements.txt"
if runtime_ok; then
  printf 'TreeCount runtime already installed: %s\n' "$runtime"
  exit 0
fi
mkdir -p "$(dirname "$runtime")"
lock="$runtime.installing"
if ! mkdir "$lock" 2>/dev/null; then
  printf 'Another installation is in progress, or a previous setup was interrupted. If no installer is running, remove the empty lock directory: %s\n' "$lock" >&2
  exit 4
fi
trap 'rmdir "$lock" 2>/dev/null || true' EXIT
if runtime_ok; then exit 0; fi
# Use a base interpreter, never an old application's virtual environment.
# TREECOUNT_PYTHON is an optional absolute path to a user-selected base Python.
base=''
is_base() {
  [ -x "$1" ] && "$1" -c 'import sys; assert (3,11) <= sys.version_info[:2] < (3,14) and sys.prefix == sys.base_prefix' >/dev/null 2>&1
}
if [ -n "${TREECOUNT_PYTHON:-}" ]; then
  if is_base "$TREECOUNT_PYTHON"; then base="$TREECOUNT_PYTHON"; fi
else
  for v in 3.12 3.13 3.11 3; do
    for p in "/opt/homebrew/bin/python$v" "/usr/local/bin/python$v" "/Library/Frameworks/Python.framework/Versions/$v/bin/python$v"; do
      if is_base "$p"; then base="$p"; break 2; fi
    done
  done
fi
if [ -z "$base" ]; then
  printf 'Python 3.11–3.13 is required for this setup (3.12 recommended). Install it from https://www.python.org/downloads/macos/ and run setup again.\n' >&2
  exit 3
fi
printf 'Installing into %s using %s\n' "$runtime" "$base"
printf 'Internet access is needed for this one-time download.\n'
# A failed or interrupted installation is not marked ready. Re-running repairs it.
"$base" -m venv "$runtime"
"$python" -m pip --disable-pip-version-check install --only-binary=:all: -r "$requirements"
"$python" -m pip check
"$python" -c 'import numpy, scipy, PIL, PySide6.QtWidgets, rasterio, affine, skimage, reportlab'
touch "$ready"
printf 'TreeCount runtime is ready. You can now use TreeCount.app offline.\n'
