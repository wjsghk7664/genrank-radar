# 最后一口水 (`The Last Sip`) v6 — 基于 GenRank.com API v2 的体检前夜床头禁水时钟与纸质处方单

[English](README.md) · [한국어](README.ko.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md)

- **产品简介**：将 **GenRank.com API v2** 韩国 16 个地区实时体检推荐数据转化为**体检前夜床头禁水倒计时时钟、无蓝光夜间床头守护屏与可打印纸质禁食处方单**。选择预约医院与体检时间，即可获得精确到秒的停水倒计时、当晚实际饮水记录（`+150mL`）、父母大字版药袋处方 PNG（`1080×1350`）、单页冰箱贴打印单（`@media print`）、D-7→当天复访通行证与 4 阶段 `.ics` 日历提醒。
- **在线部署**：https://genrank-radar.onrender.com · **数据来源**：`출처: GenRank.com`
- **实测报告**：[移动端与桌面端视口审计 (`docs/device.md`)](docs/device.md) · [81 路由实时 SEO 与 OG-PNG 审计 (`docs/url-check.json`)](docs/url-check.json)

> **医疗安全提示**：请始终以预约医院的官方通知为准，切勿自行停用或更改处方药物。

---

## 快速本地运行与验证（零外部依赖）

仅需 **Python 3.10+** 标准库（无需 `pip install`）：

```bash
export GENRANK_API_KEY="your_genrank_api_v2_key"   # 可选：未配置时自动运行江南离线演示模式
python server.py                                    # 启动 SSR 服务：http://127.0.0.1:8787
python -m unittest discover -s tests -v             # 运行全部 27 项自动化回归与安全测试
```

---

## 调用的 GenRank.com API v2 接口（仅服务端调用）

所有上游请求均在服务端（`api/genrank_client.py`）通过 `Authorization: Bearer <GENRANK_API_KEY>` 执行，绝不暴露给浏览器或写入代码库：

| GenRank.com API v2 接口 | 调用位置 | 作用与缓存策略 |
|---|---|---|
| `GET /api/v2/runs?language=ko&weeks=4` | `api/genrank_client.py` | 单调追踪最新发布的周测量周期（`week_start`），校验结构后才刷新缓存；上游故障时保留上一份有效缓存。 |
| `GET /api/v2/questions/services-health-checkup--{region}/results?language=ko` | `api/genrank_client.py` | 拉取 16 个地区体检推荐回答（`response_text`、`status`）与医院列表，驱动床头停水处方单、警示印章与全国盲区实测。 |

---

## 分路由动态 SEO 与 Open Graph 实现

每个可索引路由均通过 [`api/last_sip_pages.py`](api/last_sip_pages.py) 的 **`build_route_seo_meta()`** 与 [`api/og_png.py`](api/og_png.py) 的 **`render_glass_og_png()`** 生成独立的 `<title>`、`<meta name="description">`、`<link rel="canonical">`、JSON-LD 与字节唯一的动态 PNG 分享图：

| 路由 | 功能 | SEO 与缓存策略 |
|---|---|---|
| `/` | 床头禁水时钟、夜间床头模式、饮水记录、可打印纸质处方单与 D-7→当天通行证 | 可索引 SSR · 独立标题/描述/OG PNG · `WebApplication` JSON-LD |
| `/nationwide` | 全国 16 地区实测盲区三大发现与分地区核查表 | 可索引 SSR · 独立标题/描述/OG PNG · `Dataset` JSON-LD |
| `/m/{model_slug}` | 单个 AI 回答来源的全国各地区实测档案 | 可索引 SSR · 独立标题/描述/OG PNG · `WebPage` JSON-LD |
| `/r/{region_slug}` | 全国 16 个地区的医院官方停水处方单与时间差对照 | 可索引 SSR · 独立标题/描述/OG PNG · `WebApplication` JSON-LD |
| `/e/{region_slug}/{center_slug}` | 单家医院官方停水时间、一手原文引用与用药安全页 | 可索引 SSR · 独立标题/描述/OG PNG · 未知路径返回 `404` |
| `/q/services-health-checkup--{region}` | 问题级回答判定表（每行附可点击 `GenRank.com` 原文链接） | 可索引 SSR · 独立标题/描述/OG PNG · `WebPage` JSON-LD |
| `/evidence/{region_slug}` | 透明分类规则、JSON 台账与医院官网一手来源列表 | 可索引 SSR · 独立标题/描述/OG PNG · `Dataset` JSON-LD |
| `/calendar/last-sip.ics` · `/card` | RFC 5545 UTC `Z` 4 阶段 `.ics`（`?stages=1`）与私密家庭分享卡 | `noindex, nofollow` · `private, no-store` · 失效医院返回 `404` |
| `/api/nationwide` · `/api/evidence/{region}` · `/api/health` | 机器可读 JSON 审计接口与健康检查 | 服务端代理（API 密钥不外泄） |

---

## 移动端与桌面端视觉工艺、排版规范与真机浏览器验证

彻底摒弃蓝紫渐变、毛玻璃卡片与装饰性数字格，采用**韩国大学医院体检前夜纸质禁食处方单**视觉语言，并配备防止凌晨迷糊喝水的**低刺激琥珀色夜间床头时钟模式**（`#141210` 墨底 + `#E5984B` 琥珀）：

| 移动端首屏 (`360×740`, 2x DPR) | 移动端水杯时钟与饮水记录 (`360×740`) | 移动端夜间床头时钟模式 (`360×740`) |
| :---: | :---: | :---: |
| ![移动端首屏 360x740](docs/screenshots/mobile-360x740-home.png) | ![移动端水杯时钟 360x740](docs/screenshots/mobile-360x740-glass.png) | ![移动端夜间床头时钟 360x740](docs/screenshots/mobile-360x740-bedside-night.png) |

![桌面端纸质处方单工作区 1440x900](docs/screenshots/desktop-1440x900-home.png)

| 视觉与响应式规格 | 实测结果（`static/styles.css` · Chrome CDP） |
|---|---|
| **排版与数字规范** | 正文 `16px`（`Pretendard` / `Noto Sans KR`），标题衬线（`Noto Serif KR` `clamp(1.24rem, 3.6vw, 1.92rem)`），`word-break: keep-all`，等宽数字 `tabular-nums lining-nums` 确保秒表倒计时零抖动。 |
| **色彩与 WCAG AAA 对比度** | 棉纸底 `#F6F2EA`、处方纸 `#FCFBF8`、印刷墨黑 `#181715`（对比度 `>15:1`）、平涂矿青 `#1F6F7E` 水面、朱红 `#B83820` 停水警戒线与印章、临床绿 `#1D684A` 核验徽章。 |
| **移动端布局与触控** | 无头 Chrome CDP 覆盖 `320×568`、`360×740`、`390×844`、`430×932`、`1440×900`：**全视口横向溢出 `0px`**、所有交互按钮与输入框 **触控高度 `>= 44px`**、控制台报错 `0`、`@media print` 单页冰箱贴打印、移动端原生 `<details>` 保留完整原文依据。 |

---

## 基于全国 16 地区（96 条有效回答）实时交叉分析的三大临床盲区发现

由 [`api/protocol_audit.py`](api/protocol_audit.py) 的 `audit_nationwide_regions()` 直接基于实时 `GenRank.com API v2` 周数据（`2026-12-27` / `2026-53周`）动态计算，每项发现旁均提供可点击的 `GenRank.com` 原始链接：

1. **“半截禁食”陷阱（`30 / 31` 条 · `96.8%`）**：即便在确实提到禁食或体检准备的 `31` 条回答中，仍有 **`30` 条（`96.8%`）漏掉了具体停水时间**（仅提禁食小时 `7` 条 + 笼统提及 `23` 条；具体停水时间仅 `1` 条）。
2. **早停水医院盲区（`24 / 25` 条 · `96.0%`）**：在**7 个地区（江南·永登浦·水原·釜山·大邱·光州·济州）**推荐官方要求前夜 20:00–21:00 停水医院（12–13 小时空腹，比午夜/凌晨 1 点早 4–5 小时）的 `25` 条回答中，**`24` 条（`96.0%`）未提醒具体停水时间**。
3. **首都圈反超遗漏现象（`+18.8%p`）**：**首都圈 9 个地区（`54` 条）**完全未提禁食/饮水的比例高达 **`75.9%`（`41/54`，盆唐高达 `100%`）**，反而比**非首都圈 7 个地区（`42` 条）的 `57.1%`（`24/42`）**高出 **`+18.8%p`**；全国唯一给出具体停水时间的 1 条回答出现在**光州**而非首尔。

---

## 核心功能与验证摘要

- **体检前夜床头工具箱**：每秒跳动停水倒计时、可拖拽水杯（`250mL`/10 口）、WebAudio 水滴提示音、陀螺仪倾斜液面、全屏低刺激**夜间床头时钟模式**、按医院与预约日持久化保存的 **`+150mL` 饮水记录器**（过点自动锁定警戒）。
- **家庭分享与 D-7→当天复访闭环**：一键导出**父母大字版药袋处方 PNG（`1080×1350`）**、单页 **`@media print` 冰箱贴打印**、**我的体检单保存通行证**（自动追踪 D-Day 阶段、饮水杯数、清单 `0/4–4/4`、提前 60/15 分钟通知与 GenRank 周数据变化），以及 RFC 5545 UTC `Z` 4 阶段 `.ics` 日历导出（`?stages=1`）。
- **医疗安全与稳定性**：精确到分院的一手医院规范库（绝不臆测下午场或肠镜时间，绝不建议自行停药）、前端零密钥、严格 CSP、**27/27 项自动化单元测试、故障注入、Python 3.10 AST 与 SEO 验证全部通过**。
