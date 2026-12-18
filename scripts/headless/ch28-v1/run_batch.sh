#!/usr/bin/env bash
# Import every executable under bins/, auto-analyze it with Ghidra headless, and
# write one JSON summary per build into out/ (via ghidra_scripts/ExportBuildJson.java).
# Each run starts from a fresh project so repeated runs produce identical JSON.
set -euo pipefail

HERE="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
GHIDRA_HOME="${GHIDRA_HOME:-$HOME/tools/ghidra_12.2_PUBLIC}"
HEADLESS="$GHIDRA_HOME/support/analyzeHeadless"

BINS="$HERE/bins"
OUT="$HERE/out"
WORK="$HERE/work"              # Ghidra project, temp, cache, settings, logs
PROJ_DIR="$WORK/project"
PROJ_NAME="builds"

[[ -x "$HEADLESS" ]] || { echo "analyzeHeadless not found: $HEADLESS" >&2; exit 1; }

rm -rf "$PROJ_DIR" "$WORK/tmp" "$OUT"
mkdir -p "$PROJ_DIR" "$WORK/tmp" "$WORK/cache" "$WORK/settings" "$WORK/home" "$WORK/logs" "$OUT"

# Keep every Ghidra/Java side file inside this folder.
export XDG_CONFIG_HOME="$WORK/settings"
export XDG_CACHE_HOME="$WORK/cache"
export GHIDRA_HEADLESS_JAVA_OPTIONS="-Djava.io.tmpdir=$WORK/tmp \
-Dapplication.tempdir=$WORK/tmp -Dapplication.cachedir=$WORK/cache \
-Dapplication.settingsdir=$WORK/settings -Duser.home=$WORK/home"

"$HEADLESS" "$PROJ_DIR" "$PROJ_NAME" \
	-import "$BINS" -recursive \
	-scriptPath "$HERE/ghidra_scripts" \
	-postScript ExportBuildJson.java "$OUT" \
	-log "$WORK/logs/headless.log" \
	-scriptlog "$WORK/logs/script.log" \
	-overwrite

expected=$(find "$BINS" -mindepth 2 -maxdepth 2 -type f | wc -l)
actual=$(find "$OUT" -name '*.json' | wc -l)
echo "JSON files: $actual / $expected"
[[ "$actual" -eq "$expected" ]] || { echo "missing JSON output" >&2; exit 1; }
