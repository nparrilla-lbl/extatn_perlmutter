#!/usr/bin/env bash
# scripts/clean.sh <config-file> — wipe build dirs & install markers to force a full rebuild

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/lib/common.sh"
load_config "${1:?Usage: clean.sh <config-file>}"

log "Removing build dirs under $SRC_ROOT and install tree $INSTALL_ROOT"
rm -rf "$SRC_ROOT"/xacc/build "$SRC_ROOT"/exatn/build "$SRC_ROOT"/tnqvm/build
rm -rf "$INSTALL_ROOT"
log "Clean complete."