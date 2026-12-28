# 买不买（Salkka-Malkka）— 基于 GenRank.com API v2 的付款前盲测判读器

[English](README.md) · [한국어](README.ko.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md)

**在线部署**：https://genrank-radar.onrender.com  
**数据来源**：`출처: GenRank.com`（官方每周实时 API v2）

## 项目简介

**《买不买（살까 말까）》** 面向一个具体的真实使用时刻：**今晚在网店点击付款按钮前一分钟**，当消费者担心好评是否由推广内容堆砌、想用客观数据快速核验时打开的工具。

它不是传统的品牌排名看板，而是将 **GenRank.com API v2** 实时每周数据转化为三套直接可执行的消费决策流程：

1. **隐藏品牌名的盲测二选一对决（`/`、`/c/{category_key}`）**：隐藏两个真实产品的品牌名，仅展示 6 个 AI 模型的推荐率与 95% Wilson 置信区间差距、近 11 周趋势变化，以及引用来源构成（博客社区 / 视频评测 / 电商平台）。点击选择后立即揭晓真实品牌与隐藏的平台偏差。
2. **结合预算与日均成本的 1 分钟付款判定 & 7 天冷静期流程（`/vs/{category_key}/{slug_a}/{slug_b}`、`/calendar/cooling-off.ics`）**：将实时 GenRank 数据与用户输入的价格、预计使用月数（日均成本）和购买目的（自用性价比 / 送礼 / 长期使用）结合，并在当前页面直接衔接下一步行动：
   - 一键下载标准 RFC 5545 **7 天冷静期日历提醒（`.ics`）**，自动对齐下周一 GenRank 新一周数据发布日。
   - 存入浏览器 **7 天暂缓清单**，下周再次打开时自动对比保存周与最新周的排名与推荐率变化。
   - 生成专属二选一投票链接，通过 Web Share API（`navigator.share`）或剪贴板发给家人朋友一起决定。
   - 一键跳转 Naver 购物比价与 YouTube 真实自费缺点评测。
3. **100% 服务端渲染（SSR）的分类、品牌与问题独立页面（`/c/{key}`、`/e/{key}/{slug}`、`/q/{key}/{question_slug}`）**：首屏 HTML 完整呈现实时数据、页面级 `<title>`、`<meta name="description">`、纯标准库生成的 `1200×630` PNG `og:image`（`/og/card.png`）、JSON-LD、`/robots.txt`、`/sitemap.xml`、测量周次标注，以及直达 `GenRank.com` 对应分类（`/ko-kr/c/...`、`/ko-kr/w/.../c/...`）、品牌（`/ko-kr/e/...`）、问题（`/ko-kr/q/...`）和来源（`/ko-kr/sources`）页面的深链。

## 调用的 GenRank.com API v2 路径

所有请求仅在服务端通过环境变量 `Authorization: Bearer <GENRANK_API_KEY>` 发出，绝不向前端或代码库暴露密钥：

- `GET /api/v2/runs?language=ko&weeks=4` — 检测最新完成的测量周次（`week_start`），新一周发布时自动清空旧周缓存并刷新。
- `GET /api/v2/categories?language=ko&limit=200` — 获取实时韩语消费分类列表。
- `GET /api/v2/categories/{key}/rankings?language=ko&limit=25` — 获取当前与上周品牌排名。
- `GET /api/v2/categories/{key}/matrix?language=ko&limit=20` — 获取各 AI 模型试验与提及次数，计算精确 Wilson 95% 置信区间。
- `GET /api/v2/categories/{key}/history?language=ko&weeks=12&top=20` — 获取周度综合分数趋势并计算相对噪声底线的信噪比（SNR）。
- `GET /api/v2/categories/{key}/citations?language=ko&limit=25&urls=3` — 获取引用域名占比与渠道生态分类。
- `GET /api/v2/categories/{key}/questions?language=ko&limit=15` — 获取真实消费提问列表。
- `GET /api/v2/questions/{slug}/results?language=ko` — 获取独立问题页（`/q/{key}/{slug}`）对应的品牌推荐结果。

## 本地运行与自动化测试

零第三方依赖，仅需 Python 3.10+ 标准库：

```bash
export GENRANK_API_KEY="你的_GenRank_API_v2_密钥"
python server.py
# 打开 http://127.0.0.1:8787
```

运行全量自动化测试（统计逻辑、盲测对决、`.ics` 日历、PNG OG 卡片、新周缓存失效、SSR/SEO 路由与密钥安全检查）：

```bash
python -m unittest discover -s tests -v
```

## 来源与许可证

- 数据来源：**출처: GenRank.com**（https://www.genrank.com）
- MIT License。
