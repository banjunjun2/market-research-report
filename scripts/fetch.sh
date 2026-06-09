#!/usr/bin/env bash
# fetch.sh — 单次 MCP 抓取(SSE 响应直接落盘,不进上下文)
#
# 用法:
#   bash fetch.sh <tool_name> '<json_args>' <out_file>
# 例:
#   bash fetch.sh product_search '{"amzSite":"US","searchName":"hair dryer"}' data/raw/us_dryer.sse
#
# 说明:
#   - sorftime MCP 走 SSE(text/event-stream),无状态、无需 session。
#   - 本脚本只负责"抓 + 落盘";解析交给 parse_sse.py。
#   - 串行防限流由 run_jobs.sh 控制,单独跑 fetch.sh 时请自己 sleep 2.5s。
set -euo pipefail

MCP_URL="${SORFTIME_MCP_URL:-https://mcp.sorftime.com/mcp}"   # 按实际网关地址覆盖
TOKEN="${SORFTIME_TOKEN:-}"                                    # 若网关需鉴权,导出此环境变量

TOOL="${1:?need tool name}"
ARGS="${2:?need json args}"
OUT="${3:?need out file}"

mkdir -p "$(dirname "$OUT")"

# JSON-RPC over MCP:tools/call
BODY=$(cat <<EOF
{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"${TOOL}","arguments":${ARGS}}}
EOF
)

AUTH=()
[ -n "$TOKEN" ] && AUTH=(-H "Authorization: Bearer ${TOKEN}")

curl -sS -N "$MCP_URL" \
  -H "Content-Type: application/json" \
  -H "Accept: text/event-stream" \
  "${AUTH[@]}" \
  -d "$BODY" > "$OUT"

echo "[fetch] $TOOL -> $OUT ($(wc -c < "$OUT") bytes)"
