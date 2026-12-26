#!/bin/bash
# TreeCount owns a per-architecture, per-dependency-generation environment.
# This file is sourced only by the two bundled scripts.
runtime="$HOME/Library/Application Support/TreeCount/runtime-v1-$(uname -m)"
python="$runtime/bin/python"
ready="$runtime/.treecount-ready"
logdir="$HOME/Library/Logs"
runtime_ok() {
  [ -f "$ready" ] && [ -x "$python" ] &&
  "$python" -c 'import sys; assert (3,11) <= sys.version_info[:2] < (3,14)' >/dev/null 2>&1
}
