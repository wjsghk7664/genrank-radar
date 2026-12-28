# 最后一口水 (`마지막 한 모금` / The Last Sip) — 基于 GenRank.com API v2 的 AI 分模型体检断水时钟

[English](README.md) · [한국어](README.ko.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md)

- **在线部署**: https://genrank-radar.onrender.com
- **数据来源**: `출처: GenRank.com`（官方每周实时 API v2）
- **验证证明文档**: [移动端与桌面端实机视口审计 (`docs/device.md`)](docs/device.md) · [全路由与 SEO 完整性报告 (`docs/url-check.json`)](docs/url-check.json)

> **医疗安全提示**：请始终以预约医院的官方注意事项为最高依据，切勿自行停用或更改处方药物。

---

## 移动端（`360×740`）与桌面端（`1440×900`）实机截图

直接针对在线生产环境（`https://genrank-radar.onrender.com`，韩国 `16` 区域 · `96` 条有效 AI 回答 · `192` 个唯一医院页 · `248` 条站点地图 URL）使用真实无头 Google Chrome 在 `320×568`–`1440×900` 全尺寸实测（横向溢出 `0 px`，`54/54` 交互触控目标均 `>= 44 px`，控制台错误 `0` 条，`83/83` 线上路由均返回 HTTP `200` 且 `<title>`、`<meta description>`、JSON-LD 与实际 OG PNG SHA-256 字节全部唯一 — 详见 [`docs/device.md`](docs/device.md) 与 [`docs/url-check.json`](docs/url-check.json)）：

| 移动端首屏 (`360×740`, 线上实测) | 移动端触感水杯模拟器 (`360×740`, 线上实测) | 移动端 4 阶段回访清单 (`360×740`, 线上实测) |
| :---: | :---: | :---: |
| ![移动端首屏 360x740](docs/screenshots/mobile-360x740-home.png) | ![移动端水杯 360x740](docs/screenshots/mobile-360x740-glass.png) | ![移动端 4 阶段清单 360x740](docs/screenshots/mobile-360x740-return-pass.png) |

| 桌面端夜间工作台 (`1440×900`, 线上实测) | 桌面端全国 16 区域实测报告 (`1440×900`, 线上实测) |
| :---: | :---: |
| ![桌面端首屏 1440x900](docs/screenshots/desktop-1440x900-home.png) | ![桌面端全国报告 1440x900](docs/screenshots/desktop-1440x900-nationwide.png) |

---

## 问题发现 — 基于 GenRank.com API v2 的韩国全国 16 区域实时实测

**最后一口水（`마지막 한 모금`）** 聚焦于一个具体而焦虑的时刻：**体检前一晚 20:00**，体检者（或帮父母核对事项的子女）反复确认*“明天体检，今晚到底几点前还能喝一口水？”*

我们对 **GenRank.com API v2** 的 **韩国全国 16 个地区 × 6 个 AI 模型（`2026-12-27` 测量周，`96` 条实时有效回答）** 健康体检推荐数据（`services-health-checkup--{region}`）进行全量抓取，并与推荐医院的**一手官方注意事项页面**（`.or.kr`、`.ac.kr`、`.healthcare`、`.org`、`.com`）逐一核对，发现了两项直接影响体检准备行为的关键缺口：

| 实时实测指标（`2026-12-27`，韩国 `16` 区域 · `96` 条有效 AI 回答） | 条数 | 占比 |
|---|---:|---:|
| 明确给出**具体断水时间**的回答（`water_specific`） | **`1 / 96`** | **`1.0%`** |
| 提及**处方药注意**（降压药/降糖药/抗血栓药）的回答 | **`1 / 96`** | **`1.0%`** |
| **完全未提及禁食或饮水**规则的回答（`none`） | **`65 / 96`** | **`67.7%`** |
| **不同 AI 模型第 1 顺位断水时间差**（江南区 `09:00` 体检，仅切换 AI） | **`4.0 小时`** | `21:00` ↔ `01:00` |
| **江南区推荐体检中心整体断水时间差**（江南区 `09:00` 全部核验医院） | **`5.0 小时`** | `20:00` ↔ `01:00` |

- **仅仅更换昨天提问的 AI，今晚的断水时间就相差 4 小时（同区推荐医院整体相差 5 小时）**：在 `2026-12-27` 江南区实时数据中，同样是 `09:00` 上午体检，`GPT-6 Luna` 与 `Google AI Overviews` 首推 **首尔大学医院江南中心（当日 `01:00`，检前 8 小时）**，`Naver AI Briefing` 首推 **三星首尔医院（前晚 `23:00`，`min(24:00, 体检-10h)`）**，`Claude Haiku 5.5` 首推 **江南世福兰斯医院（前晚 `21:00`）** —— 仅因使用的 AI 首推不同就产生 **4.0 小时**的断水差异（`Gemini 3.5 Flash-Lite` 与 `Naver AI Tab` 首推的未核验诊所不以第 2 名替代，诚实提示查验官方原文；全区推荐医院范围涵盖 `KMI 20:00` ↔ `首尔大 01:00`，相差 **5.0 小时**）。
- **各 AI 模型完全遗漏禁食/饮水统计（`2026-12-27`，16 区域）**：`GPT-6 Luna` `14/16`、`Claude Haiku 5.5` `13/16`、`Gemini 3.5 Flash-Lite` `13/16`、`Naver AI Briefing` `9/16`、`Naver AI Tab` `9/16`、`Google AI Overviews` `7/16`。
- **严格医疗诚实原则（`identity_verified` vs. `has_numeric_cutoff`）**：通过分院与区域白名单/排除词校验（`allowed_regions` + `exclude_keywords`），杜绝跨分院误匹配（例如盆唐首尔大医院绝不匹配至首尔大江南中心）。对于条件型说明（如*“睡前为止”*，或未公布官方下午标准的下午体检）及未核验机构，**绝不臆测具体数字时间**，直接链接至医院官方说明页。

---

## 核心功能

1. **AI 分模型水杯水位对比与实时回答 X-Ray（`/` · `/r/{region}` · `/m/{model_slug}`）**：点击你昨天问过的 AI（`GPT-6 Luna`、`Claude Haiku 5.5`、`Gemini 3.5 Flash-Lite`、`Google AI Overviews`、`Naver AI Briefing`、`Naver AI Tab`），床头水杯水位会随该 AI 首推医院的官方断水线实时升降，同时 **回答 X-Ray** 将缺失标记（`未明示断水时间`、`未提及用药注意`）与 GenRank 原文摘录并列呈现。
2. **触感夜间水杯时钟（倾斜晃动、轻啜模拟、拖拽与可选水声）**：
   - **自然重力液面物理**：基于 `18:00` 至体检时刻的统一底部时间轴，水体自然沉于杯底，配合动态 SVG 弯月液面（`#glass-wave-path`）及与拖拽坐标 1:1 对齐的琥珀色断水警戒线。
   - **`25 mL` 轻啜模拟器**：点击 `한 모금 마셔보기 (-25mL)` 可逐口模拟饮尽剩余水分，触发液面波动与可选无素材 Web Audio API 水滴音效（默认静音）。
   - **手机倾斜与桌面拖拽晃动**：开启后支持手机 `DeviceOrientationEvent` 倾斜感知或桌面横向拖拽晃动液面；上下拖拽或键盘滑块可从 `18:00` 浏览至体检时刻，并在跨过断水线瞬间提供微弱触觉震动（`navigator.vibrate`），完整尊重 `prefers-reduced-motion`。
3. **全国 16 区域 × 6 模型实测与 Tufte 极细条形矩阵（`/nationwide` · `/api/nationwide` · `/m/{model_slug}` · `/q/{slug}` · `/evidence/{region}`）**：并发聚合实时 GenRank API v2 全部 16 个区域数据，仅将 `status == "ok"` 且非空文本计入有效分母并细分为 4 类（`water_specific`、`fasting_specific`、`generic`、`none`），在桌面与移动端（`<details class="mobile-excerpt">`）均完整展示判定依据原句并直链 `GenRank.com`。
4. **D-7 → D-3 → D-1 → D-Day 四阶段回访通行证与多阶段 `.ics`（`/calendar/last-sip.ics?stages=1` · `/card`）**：为体检前整周提供清晰的回访价值 —— **D-7** 抗血栓药物主治医确认、**D-3** 肠镜低渣饮食切换、**D-1** 断水倒计时、**D-Day** 清晨降压/降糖药安全边界 —— 支持 GenRank 每周数据变动提醒（`savedWeekStart`）、按预约隔离的本地检查清单、RFC 5545 UTC `Z` 且 `<=75` 字节 UTF-8 折行的 `.ics` 日历，以及 `noindex` / `private, no-store` 家属分享卡（分享医院失效时严格返回 `404`，绝不静默替换为其他医院）。
5. **容错、安全与完整 SEO 架构**：单调递增周次序列化缓存、替换前 Schema 校验、唯一临时文件原子写入、严格 CSP 响应头、清晰状态横幅与准确 HTTP 状态码（`200`、`400`、`404`、`503`），所有活动可索引页面均具备 100% 唯一的 `<title>`、`<meta name="description">`、canonical、JSON-LD 与实际 `/og/glass.png` PNG 字节（详见 [`docs/url-check.json`](docs/url-check.json)）。

---

## 路由与 API 地图

| 路由 | 功能说明 | SEO / 缓存策略 |
|---|---|---|
| `/` | 夜间水杯时钟、AI 分模型水位对比、X-Ray、全国摘要与 4 阶段通行证 | 可索引 SSR · 唯一 OG PNG · JSON-LD `WebApplication` |
| `/nationwide` | 韩国 16 区域 × 6 模型遗漏榜单与分区域审计表 | 可索引 SSR · 唯一 OG PNG · JSON-LD `Dataset` |
| `/m/{model_slug}` | 单个 AI 模型在韩国全国各区域的体检准备提示实测页 | 可索引 SSR · 唯一 OG PNG · JSON-LD `WebPage` |
| `/r/{region_slug}` | 16 个区域各自的断水时钟与医院官方标准对比 | 可索引 SSR · 唯一 OG PNG · JSON-LD `WebApplication` |
| `/e/{region_slug}/{center_slug}` | 单家医院官方断水时间、一手原话引用与用药安全页 | 可索引 SSR · 唯一 OG PNG · 无效 Slug 返回 `404` |
| `/q/services-health-checkup--{region}` | 区域提问级 AI 回答审计台账（直链 GenRank.com） | 可索引 SSR · 唯一 OG PNG · JSON-LD `Dataset` |
| `/evidence/{region_slug}` | 透明分类规则、JSON 原文与一手医院来源列表 | 可索引 SSR · 可复现审计依据 |
| `/calendar/last-sip.ics` | RFC 5545 UTC `Z` 日历（`?stages=1` 附加 D-7 与 D-3 阶段提醒） | `private, no-store` · 医院不存在返回 `404` |
| `/card` | 供父母与家属通过链接查看的个人时间表卡片 | `noindex, nofollow` · `private, no-store` · 失效返回 `404` |
| `/api/nationwide` · `/api/evidence/{region}` · `/api/health` | 机器可读 JSON 审计数据与健康检查接口 | 仅服务器端调用 GenRank API v2（绝不暴露密钥） |
| `/sitemap.xml` · `/robots.txt` · `/og/glass.png` | 覆盖区域/模型/提问/依据/医院的动态站点地图与 PNG OG 渲染器 | 基于实时 `week_start` 生成 `lastmod` |

---

## 使用的 GenRank.com API v2 接口

所有上游请求均严格在服务器端携带 `Authorization: Bearer <GENRANK_API_KEY>` 发起（绝不暴露至浏览器或源码）：

- `GET /api/v2/runs?language=ko&weeks=4` — 以单调递增方式检测每周新发布测量（`week_start`），仅在校验返回结构有效后刷新缓存，上游故障时保留先前有效快照作为陈旧回退。
- `GET /api/v2/questions/services-health-checkup--{region}/results?language=ko` — 获取韩国 16 个区域的实时 AI 回答（`response_text`、`status`）及推荐体检中心列表。

---

## 本地运行与自动化验证

零外部 Python 依赖（仅需 **Python 3.10+** 标准库）：

```bash
export GENRANK_API_KEY="your_genrank_api_v2_key"
python server.py
# 访问 http://127.0.0.1:8787
```

运行完整自动化回归测试套件（共 `25` 项测试，涵盖分院防误匹配、`13:30` 下午体检与肠镜安全、失效中心严禁静默替换、KST 午夜与跨年边界、诚实分母与零伪造提及数、`429`/`500`/`404`/超时/空响应/损坏 JSON/`IncompleteRead` 故障注入、并发单调周次缓存、保留第 1 名医院的 AI 分模型 5 小时断水差、同周次全国汇总、多阶段 RFC 5545 稳定 UID UTF-8 ICS 折行、活动路由唯一 SEO 标签与 OG PNG 字节、CSP 与 Python 3.10 AST 语法及密钥扫描）：

```bash
python -m unittest discover -s tests -v
```

## 许可证与归属

- 数据来源：**출처: GenRank.com** (https://www.genrank.com/ko-kr/c/services-health-checkup)
- MIT License.
