# 最后一口水 (`마지막 한 모금` / The Last Sip) v5 — 基于 GenRank.com API v2 的体检断水处方时钟

[English](README.md) · [한국어](README.ko.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md)

- **项目简介**：将 **GenRank.com API v2** 韩国 16 个地区体检 AI 推荐结果转化为**体检前夜纸质禁水处方单**，直观呈现不同 AI 模型间 4 小时断水时间差与缺失的禁食/用药提示，支持一键固定 D-7 至当日复访通行证、导出家人分享 PNG 处方图与 `.ics` 日历提醒。
- **在线部署**：https://genrank-radar.onrender.com · **数据来源**：`출처: GenRank.com`
- **验证证据**：[移动端与桌面端视口审计 (`docs/device.md`)](docs/device.md) · [路由与 SEO 完整性报告 (`docs/url-check.json`)](docs/url-check.json)

> **医疗安全提示**：请始终优先遵循预约医院的官方须知，切勿自行停用或调整处方药物。

---

## 快速启动与自动测试（零第三方依赖）

仅需 **Python 3.10+** 标准库（无需 `pip install`）：

```bash
export GENRANK_API_KEY="your_genrank_api_v2_key"   # 可选：未设置时自动运行江南离线演示模式
python server.py                                    # 在 http://127.0.0.1:8787 启动 SSR 服务
python -m unittest discover -s tests -v             # 运行全部 26 项自动化回归与安全测试
```

---

## 调用的 GenRank.com API v2 接口列表（仅服务端调用）

所有上游请求均严格在服务端（`api/genrank_client.py`）通过 `Authorization: Bearer <GENRANK_API_KEY>` 发起，绝不暴露至浏览器或硬编码于源码：

| GenRank.com API v2 路径 | 调用位置 | 用途与缓存策略 |
|---|---|---|
| `GET /api/v2/runs?language=ko&weeks=4` | `api/genrank_client.py` | 单调检测最新周度测量周期（`week_start`），仅在结构校验通过后刷新缓存；上游异常时保留先前有效缓存。 |
| `GET /api/v2/questions/services-health-checkup--{region}/results?language=ko` | `api/genrank_client.py` | 获取韩国 16 个地区实时 AI 回复（`response_text`、`status`）与推荐体检中心，驱动断水时钟、AI 红笔核查与全国遗漏榜单。 |

---

## 分路由动态 SEO 与 Open Graph 实现

所有可索引路由均通过 [`api/last_sip_pages.py`](api/last_sip_pages.py) 中的集中函数 **`build_route_seo_meta()`** 与 [`api/og_png.py`](api/og_png.py) 中的 **`render_glass_og_png()`** 为每个页面独立生成 `<title>`、`<meta name="description">`、`<link rel="canonical">`、JSON-LD 与唯一 PNG 分享图：

| 路由 | 用途 | SEO / 缓存策略 |
|---|---|---|
| `/` | 体检前夜处方单、固定复访通行证、水杯时钟与 AI 红笔核查 | 可索引 SSR · 独立 `<title>`/`meta`/OG PNG · `WebApplication` JSON-LD |
| `/nationwide` | 16 地区 × 6 AI 模型准备信息遗漏榜单与地区核查表 | 可索引 SSR · 独立 `<title>`/`meta`/OG PNG · `Dataset` JSON-LD |
| `/m/{model_slug}` | 单个 AI 模型在各地区的实测记录专页 | 可索引 SSR · 独立 `<title>`/`meta`/OG PNG · `WebPage` JSON-LD |
| `/r/{region_slug}` | 韩国 16 个地区体检断水时钟与医院差异对比 | 可索引 SSR · 独立 `<title>`/`meta`/OG PNG · `WebApplication` JSON-LD |
| `/e/{region_slug}/{center_slug}` | 单家医院官方断水时间、一手原文与用药安全页 | 可索引 SSR · 独立 `<title>`/`meta`/OG PNG · 未知路径返回 `404` |
| `/q/services-health-checkup--{region}` | 问题级 AI 回答逐条判定账本（每行附可点击 `GenRank.com` 原文链接） | 可索引 SSR · 独立 `<title>`/`meta`/OG PNG · `WebPage` JSON-LD |
| `/evidence/{region_slug}` | 透明分类规则、JSON 账本与医院官方一手网址 | 可索引 SSR · 独立 `<title>`/`meta`/OG PNG · `Dataset` JSON-LD |
| `/calendar/last-sip.ics` · `/card` | RFC 5545 UTC `Z` 四阶段 `.ics`（`?stages=1`）与家人链接分享卡 | `noindex, nofollow` · `private, no-store` · 失效中心返回 `404` |
| `/api/nationwide` · `/api/evidence/{region}` · `/api/health` | 机器可读 JSON 审计接口与健康检查 | 服务端代理（绝不暴露密钥） |
| `/sitemap.xml` · `/robots.txt` · `/og/glass.png` | 周度动态站点地图与纯标准库 PNG OG 生成器 | `lastmod` 同步自实时 `week_start` |

---

## 编辑部纸质处方设计与移动端（`320×568`–`1440×900`）实测

彻底去除蓝色水渐变、玻璃拟态卡片与数字方块网格，采用**医院体检前夜纸质处方单**视觉体系（`static/styles.css`：暖棉纸 `#F6F2EA`、印刷墨黑 `#181715`、纯色矿青 `#1F6F7E`、朱红警戒线 `#B83820`、`2px` 锐利边框）。经真实无头 Google Chrome CDP（`Emulation.setDeviceMetricsOverride`）在 `320×568`、`360×740`、`390×844`、`430×932`、`1440×900` 全分辨率实测：**水平溢出 `0 px`、交互触控目标 `38/38`（`>= 44 px`）、控制台报错 `0` 条**（详见 [`docs/device.md`](docs/device.md)）：

| 移动端首屏 (`360×740`) | 移动端水墨水杯 (`360×740`) | 移动端处方单与操作 (`360×740`) |
| :---: | :---: | :---: |
| ![Mobile Home 360x740](docs/screenshots/mobile-360x740-home.png) | ![Mobile Glass 360x740](docs/screenshots/mobile-360x740-glass.png) | ![Mobile Return Pass 360x740](docs/screenshots/mobile-360x740-return-pass.png) |

| 桌面端处方工作台 (`1440×900`) | 桌面端全国审计 (`1440×900`) |
| :---: | :---: |
| ![Desktop Home 1440x900](docs/screenshots/desktop-1440x900-home.png) | ![Desktop Nationwide 1440x900](docs/screenshots/desktop-1440x900-nationwide.png) |

---

## GenRank.com API v2 全国 16 地区实测发现

对 **GenRank.com API v2** 韩国 16 个地区 × 6 个 AI 模型（**`96` 条有效回复**，`2026-12-27` 周）与医院官方一手须知逐条核验结果：

| 实时指标（`2026-12-27`，`16` 个地区 · `96` 条有效 AI 回复） | 数量 | 占比 |
|---|---:|---:|
| 给出**明确断水时间**的回复（`water_specific`） | **`1 / 96`** | **`1.0%`** |
| 提及**处方药注意**（降压药/降糖药/抗血栓药）的回复 | **`1 / 96`** | **`1.0%`** |
| **完全未提及**禁食或饮水要求的回复（`none`） | **`65 / 96`** | **`67.7%`** |
| **不同 AI 排名第一医院断水时间差**（江南上午 `9:00` 体检） | **`4.0 小时`** | `21:00` ↔ `01:00` |
| **同区全部已核实医院断水时间差**（江南上午 `9:00` 体检） | **`5.0 小时`** | `20:00` ↔ `01:00` |

- **严格医疗诚实原则（`identity_verified` vs `has_numeric_cutoff`）**：严格按院区与地区限定匹配，防止跨院区误配；条件型须知、肠镜检查（`prep=colon`）与未核实机构绝不杜撰数字断水时间。

---

## v5 核心功能

1. **首屏即用处方单与固定复访通行证（`#saved-pass-bar`）**：打开即选医院、时间与日期读取断水时刻，一键保存为**我的体检处方**（本地按预约隔离持久化，复访自动恢复、显示 D-Day 倒计时、清单进度 `0/4`–`4/4`、GenRank 周数据变更监测与截止前 60/15 分钟浏览器提醒）。
2. **一键生成家人分享处方图 PNG（`#download-card-png-btn`）与四阶段 `.ics`**：纯前端 Canvas 本地生成 `1080×1350` 纸质处方图（零外部上传），一键发给父母家人；同步提供 D-7/D-3/D-1/当日四阶段 RFC 5545 UTC `Z` `.ics` 日历提醒与 `/card` 分享链接。
3. **AI 回答红笔核查（`#ai-redline-section`）**：点击任意 AI 模型即可将水杯切换至该 AI 首推医院的断水时刻，展示清理 Markdown 符号后的可读引文、红笔遗漏标签，并在每条数据旁提供可点击的 `GenRank.com` 原文链接。
4. **交互水杯与医院即时检索（`#hospital-search-input`）**：支持拖拽/倾斜水位、`试喝一口 (-25mL)`（默认静音、遵循 `prefers-reduced-motion`）以及在地区对比列表中按医院名即时筛选。
5. **韧性与全量自动化验证（`26` 项测试）**：覆盖院区误配拦截、下午 `13:30` 与肠镜安全、HTTP `200`/`400`/`404`/`503`、`429`/`500`/`404`/超时/空响应/坏 JSON/`IncompleteRead` 故障注入、并发单调周缓存、CSP 安全头、分路由唯一 SEO/OG PNG 字节校验及 Python 3.10 AST 语法与密钥检查。

## 许可与数据署名

- 数据来源：**출처: GenRank.com** (https://www.genrank.com/ko-kr/c/services-health-checkup) · MIT License。
