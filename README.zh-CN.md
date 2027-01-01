# 最后一口水 (`마지막 한 모금`) v7 — “一口水，两种结果”双杯同步倾斜演示与体检前夜禁水处方单 (GenRank.com API v2)

[English](README.md) · [한국어](README.ko.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md)

- **核心功能**：打开页面轻倾一次——**“一口水，两种结果” (`한 모금, 두 개의 결과`)** 将 250mL 水杯在**同一上午 `09:00` 体检、同一晚上 `22:00` 时刻**拆分为两只同步倾斜的医院水杯：较早禁水的医院（`강남세브란스병원 헬스체크업`，官方明确 `21:00` 起含水禁食）立刻盖上朱红色 **`물 금지 봉인 (0mL)`** 封条并响起闷敲声，较晚禁水的医院（`서울대학교병원 헬스케어시스템 강남센터`，官方明确 8 小时禁水 → `01:00`）则顺畅倒出 **`-25mL`** 并伴随清脆水声，10 秒直观呈现实时 **GenRank.com API v2** AI 回答普遍遗漏的**同城 4 小时禁水时差**。点击 `내 병원 물 시계` 或任一医院即可切换为个人 1 秒床头倒计时、`+150mL` 饮水记录、父母大字药袋 PNG (`1080×1350`)、单页冰箱打印处方单 (`static/print.css`)、D-7→D-0 复访通行证及 RFC 5545 `.ics` 日历提醒。
- **在线服务**：https://genrank-radar.onrender.com · **来源标注**：`출처: GenRank.com`
- **验证报告**：[真实 Chrome 六视口与双杯验证 (`docs/device.md`)](docs/device.md) · [Chrome 自动检测 JSON (`docs/phone-audit.json`)](docs/phone-audit.json) · [81 路由实时 SEO 与 OG PNG 审计 (`docs/url-check.json`)](docs/url-check.json)

> **医疗安全提示**：双杯同步倾斜仅为交互演示 (`체험용 비교`)，绝不修改用户已保存的预约、饮水记录或日历。实际禁食禁水请务必以预约医院官方通知为准，切勿自行停用或更改处方药物。

---

## 快速启动与本地验证（零第三方依赖）

仅需 **Python 3.10+** 标准库（无需 `pip install`）：

```bash
export GENRANK_API_KEY="your_genrank_api_v2_key"   # 可选：未设置时自动运行江南离线演示（4条回答）
python server.py                                    # 在 http://127.0.0.1:8787 启动 SSR 服务
python -m unittest discover -s tests -v             # 运行全部 30 项单元、安全、正则、SEO 与故障注入测试
python tests/phone_audit.py                         # 使用真实无头 Chrome 验证 320/360/375/390/430/1440px
```

---

## GenRank.com API v2 接口与逐条可点击来源链接

所有上游请求仅在服务端 (`api/genrank_client.py`) 使用 `Authorization: Bearer <GENRANK_API_KEY>` 发起（绝不暴露给浏览器 JS 或硬编码在源码中）。首屏初始 SSR HTML 中的每家医院、每项区域发现与每个 AI 模型行均直接链接至对应的公开 `GenRank.com` 页面：

| GenRank.com API v2 接口 / 公开链接 | 调用/展示位置 | 用途及缓存与链接规范 |
|---|---|---|
| `GET /api/v2/runs?language=ko&weeks=4` | `api/genrank_client.py` | 单调追踪最新发布的周测量批次 (`week_start`)，防止并发乱序回退。 |
| `GET /api/v2/questions/services-health-checkup--{region}/results?language=ko` | `api/genrank_client.py` | 拉取韩国 16 个地区实时体检推荐与回答；先校验数据结构再更新缓存，上游异常时保留已有有效缓存。 |
| `https://www.genrank.com/ko-kr/e/{entity_slug}` | `api/last_sip_pages.py` | 在首页前 6KB 内、双杯下方、处方表头与医院对比列表中直接放置具名医院链接 (`강남세브란스병원 헬스체크업 · GenRank ↗`、`서울대병원 강남센터 · GenRank ↗`)。 |
| `https://www.genrank.com/ko-kr/q/services-health-checkup--{region}` | `api/last_sip_pages.py` | 每张实测发现卡片、AI 模型行与原文审计行旁均直链对应地区问题页。 |
| `https://www.genrank.com/ko-kr/c/services-health-checkup/r/{region}` | `api/last_sip_pages.py` | 顶部来源徽章、首屏元信息与地区医院列表直链地区排名页。 |

---

## 拆分外部 CSS 架构与真实浏览器实测

彻底移除 `<head>` 内大体积内联 `<style>`，改由 4 份职责清晰的外部样式表加载，使 `<body>` 在约 `2,500` 字符处即刻开始，移动端响应式代码一目了然：

- [`static/base.css`](static/base.css) — Editorial Monolith 纸质处方单配色（`#F6F2EA` 纸面、`#FCFBF8` 处方卡、`#181715` 墨色文字对比度 `16.04:1`–`17.31:1` WCAG AAA、`#1F6F7E` 矿物蓝水体、`#B83820` 朱红封条、`#1D684A` 官方核验标）、双杯同步倾斜舞台及低亮度琥珀床头屏（`#141210` / `#E5984B`）。
- [`static/phone.css`](static/phone.css) (`media="(max-width: 760px)"`) — 移动端专享（`320px`/`360px`/`375px`/`390px`/`430px`）：42px 紧凑顶栏、零冗余说明的首屏（双杯与倾斜按钮完整落在 `360×740` 首屏内）、4 列换行时段网格、`>= 44px` 触控高度及 `<details class="mobile-excerpt">` 移动端证据保留。
- [`static/wide.css`](static/wide.css) (`media="(min-width: 761px)"`) — 桌面双栏工作区（`348px` 交互水杯 + 处方详情）与三列实测发现网格。
- [`static/print.css`](static/print.css) (`media="print"`) — 单页冰箱/床头纸质处方打印样式。

| 移动端首屏双杯 (`360×740`, 2×) | 移动端同步倾斜对比 (`360×740`, 2×) | 移动端个人床头水杯 (`360×740`, 2×) |
| :---: | :---: | :---: |
| ![移动端首屏双杯 360x740](docs/screenshots/mobile-360x740-home.png) | ![移动端同步倾斜 360x740](docs/screenshots/mobile-360x740-split-2200.png) | ![移动端个人水杯 360x740](docs/screenshots/mobile-360x740-glass.png) |

![桌面端双杯同步倾斜工作区 1440x900](docs/screenshots/desktop-1440x900-split-2200.png)

---

## 全国实测交叉发现 (`api/protocol_audit.py`)

`audit_nationwide_regions()` 基于同一测量周的实时 `GenRank.com API v2` 回答与经分院核验的韩国医院一手指南 (`data/hospital_protocols.json`) 动态计算：
- **数据范围说明**：本地未配置 `GENRANK_API_KEY` 时运行江南离线演示（**4 条回答**，`seoul-gangnam`，`week_start: 2026-12-27`）；线上生产环境聚合 **16 个韩国地区**（`week_start: 2026-12-27`、6 个 AI 模型、**96 条有效回答**），输出三项核心发现：
  1. **晚 10 点首选推荐盲区 (`밤 10시 1순위 추천 사각지대`)**：统计 AI 首位推荐已于 `20:00`–`21:00` 禁水却未提示具体禁水时间的回答数量，并直链具体 `/ko-kr/q/...` 与 `/ko-kr/e/...` 页面。
  2. **“半截禁食”陷阱（线上 16 地区快照 `30 / 31` · `96.8%`）**：即便提到禁食准备的 AI 回答，绝大多数仍遗漏停水时间。
  3. **首都圈倒挂现象（线上 16 地区快照 `+18.8%p`）**：首尔/京畿/仁川 9 个地区完全漏提比例 (`75.9%`) 高于非首都圈 7 个地区 (`57.1%`)。

---

## 分路由动态 SEO、安全与自动化验证

- **可索引 SSR 路由**：`/`、`/nationwide`、`/m/{model_slug}`、`/r/{region_slug}`、`/e/{region_slug}/{center_slug}`、`/q/services-health-checkup--{region}`、`/evidence/{region_slug}`，均动态生成独立 `<title>`、`<meta description>`、`canonical`、JSON-LD 及唯一 PNG Open Graph 图 (`/og/glass.png`)。
- **个人实用路由**：`/calendar/last-sip.ics`（`?stages=1` 生成 D-7/D-3/D-1/D-0 UTC `Z` 75 字节折行日程）与 `/card`（`noindex, nofollow`、`private, no-store`，失效中心返回 HTTP `404`）。
- **自动化验证**：**`30 / 30`** 单元/安全/正则（防止 `"건물 개방"`、`"음식물"`、`"약물"` 误判）/Python 3.10 AST 测试 (`tests/test_last_sip.py`) + **`tests/phone_audit.py`** 真实 Chrome 六视口端到端验证（`0px` 横向溢出、`0` 控制台错误、双杯演示严格隔离 `localStorage`、传感器拒权降级、`prefers-reduced-motion`）。
