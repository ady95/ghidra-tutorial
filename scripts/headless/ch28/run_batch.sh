#!/usr/bin/env bash
# Import every executable under bins/, auto-analyze it with Ghidra headless, and
# keep the results together with the conditions that produced them:
#
#   runs/<run-id>/builds/<build>.json   per-build summary (ghidra_scripts/ExportBuildJson.java)
#   runs/<run-id>/report.md             compare.py report
#   runs/<run-id>/logs/                 analyzeHeadless output, Ghidra log, script log
#   runs/<run-id>/manifest.json         Ghidra/Java versions, command line, input and
#                                       script SHA-256, analysis options per build
#
# Each run gets a fresh Ghidra project, settings, cache and temp dir under
# work/<run-id>/ (removed after a successful run unless --keep-work). Earlier
# runs/ folders are never touched.
#
# Usage: ./run_batch.sh [--option "Analysis Option Name=value"]... [--run-id ID] [--keep-work]
set -euo pipefail

HERE="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
GHIDRA_HOME="${GHIDRA_HOME:-$HOME/tools/ghidra_12.2_PUBLIC}"
HEADLESS="$GHIDRA_HOME/support/analyzeHeadless"
BINS="$HERE/bins"
PROJ_NAME="builds"

usage() { sed -n '2,16s/^# \{0,1\}//p' "${BASH_SOURCE[0]}"; }

OPTIONS=()
RUN_ID=""
KEEP_WORK=0
while [[ $# -gt 0 ]]; do
	case "$1" in
		--option)
			[[ $# -ge 2 && "$2" == ?*=* ]] || { echo "--option needs 'Name=value'" >&2; exit 2; }
			OPTIONS+=("$2"); shift 2 ;;
		--option=*)
			[[ "${1#--option=}" == ?*=* ]] || { echo "--option needs 'Name=value'" >&2; exit 2; }
			OPTIONS+=("${1#--option=}"); shift ;;
		--run-id)
			[[ $# -ge 2 ]] || { echo "--run-id needs a value" >&2; exit 2; }
			RUN_ID="$2"; shift 2 ;;
		--keep-work) KEEP_WORK=1; shift ;;
		-h|--help) usage; exit 0 ;;
		*) echo "unknown argument: $1" >&2; usage >&2; exit 2 ;;
	esac
done

[[ -x "$HEADLESS" ]] || { echo "analyzeHeadless not found: $HEADLESS" >&2; exit 1; }

if [[ -z "$RUN_ID" ]]; then
	RUN_ID="$(date -u +%Y%m%dT%H%M%SZ)-$(od -An -N3 -tx1 /dev/urandom | tr -d ' \n')"
fi
[[ "$RUN_ID" =~ ^[A-Za-z0-9._-]+$ ]] || { echo "invalid run id: $RUN_ID" >&2; exit 2; }

RUN_DIR="$HERE/runs/$RUN_ID"
WORK="$HERE/work/$RUN_ID"      # Ghidra project, temp, cache, settings, home
PROJ_DIR="$WORK/project"
META="$WORK/meta"              # per-build conditions written by ExportBuildJson.java

mkdir -p "$HERE/runs" "$HERE/work"
mkdir "$RUN_DIR" || { echo "run folder already exists: $RUN_DIR" >&2; exit 1; }
mkdir "$WORK" || { echo "work folder already exists: $WORK" >&2; exit 1; }
mkdir -p "$RUN_DIR/builds" "$RUN_DIR/logs" "$PROJ_DIR" "$META" \
	"$WORK/tmp" "$WORK/cache" "$WORK/settings" "$WORK/home"

# Keep every Ghidra/Java side file inside this folder.
export XDG_CONFIG_HOME="$WORK/settings"
export XDG_CACHE_HOME="$WORK/cache"
export GHIDRA_HEADLESS_JAVA_OPTIONS="-Djava.io.tmpdir=$WORK/tmp \
-Dapplication.tempdir=$WORK/tmp -Dapplication.cachedir=$WORK/cache \
-Dapplication.settingsdir=$WORK/settings -Duser.home=$WORK/home"

CMD=("$HEADLESS" "$PROJ_DIR" "$PROJ_NAME"
	-import "$BINS" -recursive
	-scriptPath "$HERE/ghidra_scripts"
	-preScript SetAnalysisOptions.java "${OPTIONS[@]}"
	-postScript ExportBuildJson.java "$RUN_DIR/builds" "$META"
	-log "$RUN_DIR/logs/headless.log"
	-scriptlog "$RUN_DIR/logs/script.log"
	-overwrite)
printf '%s\0' "${CMD[@]}" > "$META/argv.bin"
printf '%s\0' "${OPTIONS[@]}" > "$META/options.bin"

STARTED="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
echo "run $RUN_ID -> $RUN_DIR"
status=0
"${CMD[@]}" 2>&1 | tee "$RUN_DIR/logs/analyzeHeadless.out" || status=$?

expected=$(find "$BINS" -mindepth 2 -maxdepth 2 -type f | wc -l)
actual=$(find "$RUN_DIR/builds" -name '*.json' | wc -l)
echo "JSON files: $actual / $expected"
if [[ "$status" -eq 0 && "$actual" -ne "$expected" ]]; then
	echo "missing JSON output" >&2
	status=1
fi

if [[ "$status" -eq 0 ]]; then
	python3 "$HERE/compare.py" --out-dir "$RUN_DIR/builds" --report "$RUN_DIR/report.md" \
		2>&1 | tee "$RUN_DIR/logs/compare.out" || status=$?
fi

# The manifest is written even for a failed run, so the failure can be explained.
python3 "$HERE/write_manifest.py" \
	--root "$HERE" --run-id "$RUN_ID" --run-dir "$RUN_DIR" --meta-dir "$META" \
	--ghidra-home "$GHIDRA_HOME" --bins "$BINS" \
	--started "$STARTED" --exit-status "$status" \
	2>&1 | tee "$RUN_DIR/logs/manifest.out" || status=$?

if [[ "$status" -eq 0 && "$KEEP_WORK" -eq 0 ]]; then
	rm -rf "$WORK"
fi
echo "run $RUN_ID finished with status $status"
exit "$status"
