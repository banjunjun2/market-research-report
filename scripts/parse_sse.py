#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""parse_sse.py — 把 MCP 的 SSE 响应解析成干净 JSON。

用法:
    python parse_sse.py <in.sse> [out.json]
    # 不给 out.json 时打印到 stdout

SSE 格式形如多行:
    event: message
    data: {"jsonrpc":"2.0","id":1,"result":{"content":[{"type":"text","text":"<真正的JSON字符串>"}]}}

本脚本:拼接所有 data: 行 -> 取 result.content[].text -> 尝试再 json.loads 一层
(MCP 工具结果常是"JSON 字符串套在 text 里")。
"""
import sys, json, io

# Windows 控制台 GBK 兜底:打印越南/泰/阿拉伯语不报错
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")


def parse_sse(raw: str):
    data_parts = []
    for line in raw.splitlines():
        if line.startswith("data:"):
            data_parts.append(line[5:].strip())
    if not data_parts:
        # 也许本来就是裸 JSON
        return json.loads(raw)
    payload = json.loads("".join(data_parts))
    # 钻进 result.content[].text
    result = payload.get("result", payload)
    content = result.get("content") if isinstance(result, dict) else None
    if isinstance(content, list):
        texts = [c.get("text", "") for c in content if isinstance(c, dict)]
        joined = "".join(texts).strip()
        if joined:
            try:
                return json.loads(joined)   # text 里又套了一层 JSON
            except json.JSONDecodeError:
                return {"_raw_text": joined}
    return payload


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    with open(sys.argv[1], "r", encoding="utf-8", errors="replace") as f:
        raw = f.read()
    obj = parse_sse(raw)
    out = json.dumps(obj, ensure_ascii=False, indent=2)
    if len(sys.argv) >= 3:
        with open(sys.argv[2], "w", encoding="utf-8", newline="\n") as f:
            f.write(out)
        print(f"[parse] {sys.argv[1]} -> {sys.argv[2]}")
    else:
        print(out)


if __name__ == "__main__":
    main()
