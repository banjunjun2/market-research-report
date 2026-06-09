# 数据采集 SOP(可选 · 装了数据接口才需要)

> **谁需要读这个**:只有当用户**装了 Sorftime MCP/CLI(或其他电商数据接口)且选择"实时抓取"**时才用到。
> 没装接口 / 用户自备数据的情况下,**整份文档跳过**,Skill 的确认流程与 HTML 输出不受影响。
> 本文档是 [kickoff-standard.md](kickoff-standard.md) §5 的执行版。

---

## 0. 通道选择(开工先定)

| 目标平台 | 推荐通道 | 说明 |
|------|------|------|
| Amazon(各国站) | `sorftime-cli` 或 MCP | CLI 覆盖 Amazon 47 端点;详见 sorftime-cli skill |
| Shopee / TikTok / Walmart / 1688 | **MCP** | `sorftime-cli` 实测**只覆盖 Amazon**,非 Amazon 平台会 404 → 必须用 MCP |

> **铁律**:开工前实测目标平台端点能通(`get_time` 能通 ≠ 数据接口能通)。别假设 CLI 万能。
> 若挂了 `mcp__sorftime__*` 工具,直接调对应 MCP 工具最省事;需要自定义批量编排再用下面的脚手架。

---

## 1. 防限流(最常踩)

- **串行调用,间隔 2–3s**。不要并发,否则触发较长封禁窗口。
- 报错先判类型:限流 / 配额耗尽 / 封装层问题——不要无脑重试。
- 大响应(Top100、评论)**先落盘再提字段**,不要直接进上下文(撑爆 + 浪费)。

---

## 2. 配额预估(开工前算)

- 估算总调用 = N 国 × M 接口 × 页数。确认月度配额够用再开抓。
- 优先砍"非必需"高消耗调用(如逐格历史 YoY)。配额紧张时降级:只抓 Top100 一页 + 趋势,不抓逐月。

---

## 3. 站点编码对照(别猜)

各平台 domain/站点码查官方对照表,猜错会返回空/404。常用:

| 平台 | 站点码示例 |
|------|------|
| Shopee | VN=201、TH=204、MY=205(ID/SG/PH/TW/BR 另查) |
| Amazon | 用站点字母码:US/GB/DE/FR/IT/ES/NL/AE… |
| TikTok / Temu | 用各自参数,不通用 |

> 本仓的 MCP 工具参数里已带 enum(如 `amzSite`、`site`),优先按工具枚举值填,别手敲猜测。

---

## 4. 编码与换行(Windows 尤其)

- 脚本统一 **UTF-8 + LF**。
- 打印越南语/泰语/阿拉伯语前设 `PYTHONUTF8=1`,否则 Windows 控制台 GBK 报错(**数据本身没问题,别被假报错带偏**)。

---

## 5. 跨平台字段不一致 → 归一化层

同一份数据各平台 key 不同,**先归一化再聚合**,否则聚合脚本反复踩字段错位:

| 平台 | 字段风格 | 示例 key |
|------|------|------|
| Shopee | 英文 | `SalesCount` / `Price` / `Brand` |
| TikTok | 中文 | `月销量` / `价格` / `品牌` |
| 类目榜 | 套层 | 数据在 `{Products:[...]}` 里 |
| 搜索接口 | 裸 list | 直接返回数组 |

用 [../scripts/normalize.py](../scripts/normalize.py) 统一成 `{title, price, sales, brand, ...}` 再喂聚合。

---

## 6. 抓取脚手架用法(scripts/)

这套脚本解决"串行落盘 + 断点续跑 + 不进上下文":

```
scripts/
├── fetch.sh        # 单次抓取:调一个 MCP 工具,SSE 响应直接落盘到 data/raw/
├── parse_sse.py    # 把 SSE 流解析成干净 JSON
├── run_jobs.sh     # 读 jobs.txt 批量串行抓(2.5s 间隔),已抓的跳过(断点续跑)
└── normalize.py    # 把各平台 JSON 归一化成统一 schema,提精简字段
```

典型流程:

```bash
# 1) 准备任务清单 jobs.txt(每行一个抓取任务,见 run_jobs.sh 注释格式)
# 2) 批量串行抓取(自动 2.5s 间隔 + 断点续跑),原始 JSON 落到 data/raw/
bash scripts/run_jobs.sh jobs.txt
# 3) 归一化 + 提字段,产出 data/clean/*.json 供报告引用
python scripts/normalize.py data/raw/ data/clean/
```

> 脚本是**通用脚手架**,具体 MCP 端点/参数按目标平台填。优先用 `sorftime-cli` skill 里已封装好的 `sf-*.py` 脚本(更完整);本目录脚手架用于无 CLI、纯 MCP curl 的场景。

---

## 7. 先抓样本再写分类器(范围过滤)

- 白牌品类混杂度高:一个类目里热风梳、吹风机、直发器、发饰全混,大量无品牌名。
- **先抓一两页真实样本看标题用词,再写分类器**。别凭想象写正则(如马来语 "air"=水,会误触发"气流"正则)。
- 分类器做成**定义性特征门控**:本品类定义特征是什么(如气流),无该特征一律剔除。
- 产出"被剔除高销量清单"+"存疑待审清单"落盘,可审计可复现。
