#!/usr/bin/env bash
# scripts/install.sh <config-file>
# Orchestrates the full XACC -> ExaTN -> TNQVM build, then runs a smoke test.
#
# Usage:
#   ./scripts/install.sh config/local.env
#   ./scripts/install.sh config/perlmutter-gpu.env
#   FORCE_REBUILD=1 ./scripts/install.sh config/perlmutter-gpu.env   # force rebuild everything

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
CONFIG="${1:?Usage: install.sh <config-file>}"

"$SCRIPT_DIR/build_xacc.sh"  "$CONFIG"
"$SCRIPT_DIR/build_exatn2.sh" "$CONFIG"
"$SCRIPT_DIR/build_tnqvm2.sh" "$CONFIG"

source "$SCRIPT_DIR/lib/common.sh"
load_config "$CONFIG"

log "Running smoke test..."
"$REPO_ROOT/verify/smoke_test.sh" "$CONFIG"

log "All done. Environment for future shells:"
cat <<EOF

  export CRAYPE_LINK_TYPE=dynamic   # (Perlmutter only)
  export PYTHONPATH=$INSTALL_ROOT/xacc:\$PYTHONPATH
  export LD_LIBRARY_PATH=$INSTALL_ROOT/xacc/lib:$INSTALL_ROOT/exatn/lib:\$LD_LIBRARY_PATH

EOF
