#!/usr/bin/env bash
# verify/smoke_test.sh <config-file>

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/../scripts/lib/common.sh"
load_config "${1:?Usage: smoke_test.sh <config-file>}"

export PYTHONPATH="$INSTALL_ROOT/xacc:${PYTHONPATH:-}"
export LD_LIBRARY_PATH="$INSTALL_ROOT/xacc/lib:$INSTALL_ROOT/exatn/lib:${LD_LIBRARY_PATH:-}"

python3 "$SCRIPT_DIR/../examples/bell_test.py"