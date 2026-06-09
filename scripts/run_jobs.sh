#!/usr/bin/env bash
# run_jobs.sh — 批量串行抓取(2.5s 间隔防限流 + 断点续跑)
#
# 用法:
#   bash run_jobs.sh jobs.txt
#
# jobs.txt 每行一个任务,用 TAB 或 " ||| " 分隔三段:
#   <out_name>    <tool_name>    <json_args>
# 例(注意 json 内的引号):
#   us_dryer    product_search    {"amzSite":"US","searchName":"hair dryer"}
#   my_styler   shopee_product_search_from_name   {"site":"MY","name":"hair styler"}
#
# 行为:
#   - 串行执行,每次间隔 SLEEP 秒(默认 2.5s),避免并发触发封禁。
#   - 已存在 data/raw/<out_name>.sse 的任务自动跳过 → 断点续跑。
#   - 以 # 开头的行视为注释。
set -euo pipefail

JOBS="${1:?need jobs file}"
RAW_DIR="${RAW_DIR:-data/raw}"
SLEEP="${SLEEP:-2.5}"
HERE="$(cd "$(dirname "$0")" && pwd)"

mkdir -p "$RAW_DIR"

while IFS= read -r line || [ -n "$line" ]; do
  # 跳过空行与注释
  [[ -z "${line// }" ]] && continue
  [[ "$line" =~ ^[[:space:]]*# ]] && continue

  # 支持 TAB 或 ||| 分隔
  if [[ "$line" == *"|||"* ]]; then
    IFS='|' read -r name _ tool _ args <<< "${line//|||/|}"
  else
    name="$(echo "$line" | awk -F'\t' '{print $1}')"
    tool="$(echo "$line" | awk -F'\t' '{print $2}')"
    args="$(echo "$line" | awk -F'\t' '{print $3}')"
  fi
  name="$(echo "$name" | xargs)"; tool="$(echo "$tool" | xargs)"

  out="$RAW_DIR/${name}.sse"
  if [ -s "$out" ]; then
    echo "[skip] $name (已存在)"
    continue
  fi

  echo "[run ] $name <- $tool"
  bash "$HERE/fetch.sh" "$tool" "$args" "$out" || echo "[warn] $name 抓取失败,继续"
  sleep "$SLEEP"
done < "$JOBS"

echo "[done] 全部任务处理完毕。原始数据在 $RAW_DIR/"
