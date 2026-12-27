# GenRank Radar — 跨 AI 品牌推荐差异 · 置信区间 · 引用来源追踪器

**语言**: [English](README.md) | [한국어](README.ko.md) | **简体中文** | [日本語](README.ja.md)

**GenRank Radar** 是专为 **GenRank.com 2027 开发大赛** 构建的零依赖（Zero-dependency）遥测 Web 应用。所有核心分析模块均严格依托 GenRank.com 独有的每周多 AI 测量结构（`ChatGPT`、`Claude`、`Gemini`、`Naver AI Briefing` 可见度评分、95% 置信区间、周环比排名序列与引用来源归因），确保应用分析能力直接建立在 GenRank.com 数据之上。

---

## 已实现的核心功能

1. **01 // 跨 AI 可见度差异矩阵（Cross-LLM Divergence Matrix）**
   - 使用 Tufte 内联 SVG 误差棒图展示 4 个 AI 平台的品牌可见度分数与精确 **95% 置信区间（CI）**。
   - 自动检测最高分与最低分平台之间 **95% 置信区间互不重叠的统计显著差异**（$\text{CI}_{\text{low}}(\max) > \text{CI}_{\text{high}}(\min)$）。
2. **02 // 每周排名冲击与动量检测器（Weekly Rank Shock & SNR）**
   - 将周环比分数变化（$\Delta s$）与联合 95% CI 噪声下限（$\sqrt{\text{hw}_t^2 + \text{hw}_{t-1}^2}$）对比。
   - 区分统计显著的 **`BREAKOUT`（突破上升）**、**`SHOCK_DROP`（显著下跌）**与处于采样波动范围内的 **`WITHIN_CI_NOISE`**，并绘制 6 周趋势与 95% CI 区间带图表。
3. **03 // 引用来源依赖图（Citation Source Dependency Graph）**
   - 绘制从 Web 域名流向各 AI 平台的二分（Bipartite）SVG 归因流向图，并计算品类与品牌的 **赫芬达尔-赫希曼指数（`HHI`）** 以识别单一来源集中风险（`LOW` / `ELEVATED` / `CRITICAL`）。
4. **04 // 品牌对比品类基准卡片导出 & `⌘K` 命令面板**
   - 按 4 个 AI 平台将品牌表现与品类中位数、P75、榜首对比，支持一键**复制 Markdown**、**下载 `.md`** 和带 UTF-8 BOM 的 **`.csv` 下载**。
   - 内置 `⌘K`（`Ctrl+K`）全局命令面板、明暗双极性界面（`ATELIER SILICON`）、完整运行态（`LIVE/DEMO`、`LOADING`、`EMPTY`、`ERROR`）以及实时 **API Connection & Schema Inspector** 抽屉。

---

## 快速启动（零外部依赖）

仅需 **Python 3.10+** 标准库（无需 `pip install`）。

```bash
cd contests/genrank2027/app
python server.py
```

随后在浏览器中打开 `http://127.0.0.1:8787`。

### 连接实时 `GENRANK_API_KEY`（官方 GenRank API v2）

1. 在 `https://www.genrank.com/ko-kr/contest` 完成注册（`30次/分 · 1,000次/日 · 10,000次/月`，至 `2027-01-19`）并在 `https://www.genrank.com/api-key` 签发 `grk_...` 密钥。
2. 通过环境变量注入密钥（严禁硬编码到源码中）：
   ```powershell
   $env:GENRANK_API_KEY = "grk_your_live_key"
   python server.py
   ```
3. 配置 `GENRANK_API_KEY` 后，后端自动通过 `Authorization: Bearer`、`language=ko`、`ETag`（`If-None-Match`）与 `600秒` 服务端 TTL 缓存对接官方 GenRank API v2（`GET /categories`、`/categories/{key}/rankings`、`/categories/{key}/matrix` 精确 Wilson 95% 置信区间、`/categories/{key}/history` 与 `/categories/{key}/citations`），并在界面标注 **`출처: GenRank.com`**。
4. 内置 `Dockerfile` 与 `render.yaml`（自动适配 `PORT` 与 `GENRANK_API_KEY` 密钥环境变量），并通过 `14/14` 单元、v2 模拟适配与 HTTP 端到端测试。

> **数据透明声明**：未配置 `GENRANK_API_KEY` 时，顶部栏、横幅与所有导出报告均会明确标注 **`DEMO SNAPSHOT — LIVE API KEY 미연결`**，确保离线预览快照不会被误认为实时 API 输出。

---

## 静态托管支持

`static/` 目录可直接部署到 Cloudflare Pages、Vercel 或 GitHub Pages。未检测到 Python 代理后端时，前端会自动切换为离线快照预览并支持浏览器端 Markdown/CSV 导出。

---

## 自动化测试与验证

```bash
cd contests/genrank2027/app
python -m unittest discover -s tests -v
```

测试套件完整覆盖 95% CI 非重叠判定、周度 SNR 冲击检测、HHI 引用集中度、Markdown/CSV 导出、主机白名单（仅允许 `genrank.com`）、本地 HTTP E2E 接口以及安全合规检查。
