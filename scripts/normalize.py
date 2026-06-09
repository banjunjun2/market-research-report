#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""normalize.py — 跨平台字段归一化(Shopee 英文 / TikTok 中文 / 套层 / 裸 list 统一)。

用法:
    python normalize.py <raw_dir> <clean_dir>
    # 遍历 raw_dir 下的 *.sse / *.json,归一化后写到 clean_dir/<name>.json

为什么需要:同一份数据各平台 key 不同,聚合前必须统一 schema,否则反复踩字段错位。
    Shopee : SalesCount / Price / Brand / Title   (英文)
    TikTok : 月销量 / 价格 / 品牌 / 标题            (中文)
    类目榜 : 数据套在 {"Products":[...]} 里
    搜索   : 直接返回 list

统一后的 schema(可按需扩展):
    {title, price, sales, sales_amount, brand, rating, reviews, url, raw}
"""
import sys, os, json, io, glob

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

# 各平台 key -> 统一字段 的别名表(全部小写匹配)
ALIASES = {
    "title":        ["title", "name", "productname", "标题", "产品名称", "商品名称"],
    "price":        ["price", "saleprice", "价格", "售价", "销售价"],
    "sales":        ["salescount", "monthsales", "salesvolume", "月销量", "销量"],
    "sales_amount": ["salesamount", "月销额", "销售额"],
    "brand":        ["brand", "品牌"],
    "rating":       ["rating", "score", "star", "星级", "评分"],
    "reviews":      ["ratingscount", "reviewcount", "reviews", "评论数", "评论数量"],
    "url":          ["url", "link", "detailurl", "链接", "产品链接"],
    "asin":         ["asin", "productid", "id", "产品id", "商品id"],
}


def _build_lookup():
    lut = {}
    for canon, names in ALIASES.items():
        for n in names:
            lut[n.lower()] = canon
    return lut


LUT = _build_lookup()


def normalize_item(item: dict) -> dict:
    out = {k: None for k in ALIASES}
    for k, v in item.items():
        canon = LUT.get(str(k).strip().lower())
        if canon and out.get(canon) is None:
            out[canon] = v
    out["raw"] = item
    return out


def extract_list(obj):
    """从各种包装结构里挖出产品 list。"""
    if isinstance(obj, list):
        return obj
    if isinstance(obj, dict):
        # 常见套层 key
        for key in ("Products", "products", "data", "Data", "list", "List", "items", "Items", "result", "Result"):
            v = obj.get(key)
            if isinstance(v, list):
                return v
            if isinstance(v, dict):
                inner = extract_list(v)
                if inner:
                    return inner
        # 整个 dict 本身像一条记录
        if any(str(k).lower() in LUT for k in obj):
            return [obj]
    return []


def load_any(path):
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        txt = f.read()
    # .sse 先抽 data: 行
    if path.endswith(".sse") or txt.lstrip().startswith("event:") or "\ndata:" in txt:
        parts = [l[5:].strip() for l in txt.splitlines() if l.startswith("data:")]
        payload = json.loads("".join(parts)) if parts else json.loads(txt)
        result = payload.get("result", payload) if isinstance(payload, dict) else payload
        content = result.get("content") if isinstance(result, dict) else None
        if isinstance(content, list):
            joined = "".join(c.get("text", "") for c in content if isinstance(c, dict)).strip()
            if joined:
                try:
                    return json.loads(joined)
                except json.JSONDecodeError:
                    return {}
        return payload
    return json.loads(txt)


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        sys.exit(1)
    raw_dir, clean_dir = sys.argv[1], sys.argv[2]
    os.makedirs(clean_dir, exist_ok=True)

    files = glob.glob(os.path.join(raw_dir, "*.sse")) + glob.glob(os.path.join(raw_dir, "*.json"))
    if not files:
        print(f"[normalize] {raw_dir} 下没有 .sse / .json")
        return

    for path in sorted(files):
        name = os.path.splitext(os.path.basename(path))[0]
        try:
            obj = load_any(path)
        except Exception as e:
            print(f"[skip] {name}: 解析失败 {e}")
            continue
        items = [normalize_item(it) for it in extract_list(obj) if isinstance(it, dict)]
        out_path = os.path.join(clean_dir, f"{name}.json")
        with open(out_path, "w", encoding="utf-8", newline="\n") as f:
            json.dump(items, f, ensure_ascii=False, indent=2)
        print(f"[ok ] {name}: {len(items)} 条 -> {out_path}")


if __name__ == "__main__":
    main()
