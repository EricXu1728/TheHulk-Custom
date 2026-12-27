#!/usr/bin/env bash
# Necessity-based chain scan for one local page.
#
# Usage: scan-necessary.sh <site-port|site-url> [proxy-port] [report-dir]
#
# Unlike scan.sh this does not stop at the first associated flow. It records a
# zero-anchor baseline, a full-anchor run, and one run per removed anchor, then
# writes necessity-report.json into the report directory.
set -euo pipefail

SCRIPT_PATH=$(realpath "$0")
TASK_PATH=$(dirname "$SCRIPT_PATH")
THEHULK_PATH=$(realpath "$TASK_PATH/../..")

usage() {
  echo "Usage: $0 <site-port|site-url> [proxy-port] [report-dir] [--candidate-href <url>]" >&2
  exit 2
}

if [[ $# -lt 1 ]]; then usage; fi
TARGET_INPUT=$1
shift
PROXY_PORT=8899
REPORT_DIR=""
CANDIDATE_HREF=""

if [[ $# -gt 0 && "$1" =~ ^[0-9]+$ ]]; then
  PROXY_PORT=$1
  shift
fi
while [[ $# -gt 0 ]]; do
  case "$1" in
    --candidate-href)
      [[ $# -ge 2 ]] || { usage; exit 2; }
      CANDIDATE_HREF=$2
      shift 2
      ;;
    *)
      # Positional report-dir (back-compatible with the old signature).
      REPORT_DIR=$1
      shift
      ;;
  esac
done
if [[ -n "$REPORT_DIR" && "$REPORT_DIR" =~ ^-- ]]; then usage; fi

if [[ "$TARGET_INPUT" =~ ^[0-9]+$ ]]; then
  SITE_URL="http://127.0.0.1:$TARGET_INPUT/"
elif [[ "$TARGET_INPUT" =~ ^https?://.* ]]; then
  SITE_URL=$TARGET_INPUT
else
  echo "The site target must be a port number or an http(s) URL." >&2
  usage
fi

port_is_open() { timeout 2 bash -c "</dev/tcp/127.0.0.1/$1" 2>/dev/null; }
if ! port_is_open "$PROXY_PORT"; then
  echo "TheHulk proxy is not listening on 127.0.0.1:$PROXY_PORT." >&2
  exit 1
fi

# Derive the report filename from the page so concurrent runs do not collide.
STEM=$(basename "$SITE_URL" | sed 's/\.html.*$//; s/[?#].*$//')
[[ -n "$STEM" ]] || STEM="page"
RUN_ID="NECESSITY-${STEM}-$(date +%m-%d-%H-%M-%S)"
WORKSPACE="tasks/dom-clobbering-site-scan/output/$RUN_ID"
OUTPUT_DIR="$TASK_PATH/output/$RUN_ID"
mkdir -p "$OUTPUT_DIR"
BROWSER_CONFIG="$OUTPUT_DIR/config.browser.yml"
sed "s/PROXY_PORT: 8899/PROXY_PORT: $PROXY_PORT/" \
  "$TASK_PATH/config.browser.yml" > "$BROWSER_CONFIG"

(cd "$THEHULK_PATH/gadget-detection/runtime-analysis" && npm run deploy) >/dev/null
HULK_RUN_ID="$RUN_ID" \
HULK_OUTPUT_DIR="$OUTPUT_DIR" \
HULK_WORKSPACE="$WORKSPACE" \
HULK_SITE_URL="$SITE_URL" \
HULK_CANDIDATE_HREF="$CANDIDATE_HREF" \
HULK_BROWSER_CONFIG="$BROWSER_CONFIG" \
node "$TASK_PATH/discover-chains-necessary.js"

REPORT="$OUTPUT_DIR/necessity-report.json"
if [[ -n "$REPORT_DIR" ]]; then
  mkdir -p "$REPORT_DIR"
  cp "$REPORT" "$REPORT_DIR/$STEM.necessity-report.json"
  cp "$OUTPUT_DIR/necessary-chain-markup.html" "$REPORT_DIR/$STEM.necessary-chain-markup.html"
fi
echo "Report: $REPORT"