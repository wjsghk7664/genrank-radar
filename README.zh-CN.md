# 最后一口水（The Last Sip / 마지막 한 모금）— 基于 GenRank.com API v2 的体检禁水倒计时水杯

[English](README.md) · [한국어](README.ko.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md)

**在线部署**：https://genrank-radar.onrender.com  
**数据来源**：`출처: GenRank.com`（官方每周实时 API v2）

> **医疗安全提示**：请始终以预约医院发放的官方须知为准，切勿自行停用或更改处方药物。

## 项目简介

**《最后一口水（마지막 한 모금）》** 面向一个真实而紧迫的场景：**明天早上体检、今晚 8 点**，体检本人或帮父母准备体检的子女在睡前确认“到底几点之后连水也不能喝”的时刻。

将 **GenRank.com API v2** 各地区体检中心 AI 推荐原文（`services-health-checkup--{region}`）与**韩国主要医院及体检中心的一手官网须知**（`.or.kr`、`.ac.kr`、`.healthcare`、`.org`、`.com`）逐条对照后，我们发现了直接影响准备行动的真实差异：
- 即使在**同一地区（江南）**预约**同一时间（上午 09:00）**体检，明确公布具体禁水时刻的 AI 推荐医院之间最多相差 **5 小时**（`KMI 20:00` → `江南世福兰斯 / 江北三星 21:00` → `三星首尔医院 23:00` 按午夜与检前 10 小时取早值 → `首尔大学医院江南中心 01:00`，检前 8 小时）。
- 而在实时 AI 推荐原文中，医院间具体禁水时刻与用药确认提示几乎未被提及。
- **严格的医疗诚实原则（区分 `identity_verified` 与 `has_numeric_cutoff`）**：通过地区、院区与排除关键词校验（`allowed_regions` + `exclude_keywords`）杜绝跨院区误匹配（例如盆唐首尔大学医院绝不会匹配到首尔大学医院江南中心）。对于“睡前为止”等条件型说明、未公布下午官方标准的医院以及未核验机构，**绝不臆测具体数字时刻**，仅提供官方须知入口。

## 核心功能

1. **可拖拽液面的“最后一口水”水杯（`/` · `/r/{region}`）**：通过触摸、鼠标或支持 `aria-valuetext` 的键盘滑块上下拖动水面，预览从前晚 18:00 到晚餐截止、禁水界限（在精确截止像素位置触发短震动 `navigator.vibrate`）及所选预约日期与时间（`08:00`、`09:00`、`10:00`、`13:30`）的时间轴；切换不同 AI 推荐医院时截止线即时变化。
2. **100% 服务端渲染（SSR）原文验证与可复现依据页（`/q/{slug}` · `/evidence/{region}` · `/api/evidence/{region}`）**：仅将明确为 `status == "ok"` 且非空字符串的回复计入有效分母，细分为具体禁水时刻、仅提禁食时长、一般提及与未提及 4 类，并在桌面与移动端均展示判定依据原句；绝不虚构推荐次数或缺失的测量周次，且每处均附 `GenRank.com` 原始深链。
3. **可直接衔接的准备工具（`/calendar/last-sip.ics` · `/card`）**：下载符合 RFC 5545 标准的 `.ics` 日历（UTC `Z` 时间、UTF-8 75 字节折行，视是否存在已核验且不重复的晚餐/禁水时刻生成 1~3 个日程并附提前 15 分钟 `VALARM`）；按医院与预约日期隔离本地检查清单；生成禁止搜索引擎收录（`noindex`、`private, no-store`）的**持链接可访问亲友分享卡片**（若分享的医院已不在本周地区列表中，严格返回 HTTP `404` 而绝不静默替换为其他医院）。
4. **容错与单调按周缓存更新**：串行化周次探测、先验证响应结构再替换有效缓存、使用唯一临时文件原子写入；在接口故障（`429`、`500`、超时、损坏 JSON）时返回真实 HTTP `503` 与状态横幅；未配置 `GENRANK_API_KEY` 时明确展示江南离线演示横幅并禁用其他地区查询。

## 调用的 GenRank.com API v2 路径

所有请求仅在服务端通过环境变量 `Authorization: Bearer <GENRANK_API_KEY>` 发送，绝不暴露给浏览器或源码：

- `GET /api/v2/runs?language=ko&weeks=4` — 单调检测最新测量周次（`week_start`），验证通过后才替换缓存，失败时保留旧周可用数据。
- `GET /api/v2/questions/services-health-checkup--{region}/results?language=ko` — 获取韩国各地区体检中心 AI 推荐原文（`response_text`、`status`）与推荐机构列表。

## 本地运行与自动化回归测试

零第三方依赖（仅需 **Python 3.10+** 标准库）：

```bash
export GENRANK_API_KEY="你的_GenRank_API_v2_密钥"
python server.py
# 打开 http://127.0.0.1:8787
```

运行自动化回归测试（院区精确匹配、上午/下午及 `13:30` 一致性、失效分享链接绝不替换他院、KST 午夜/跨年边界、有效分母与零虚构次数、`429`/`500`/超时/空响应/损坏 JSON 故障注入、并发周次不回退、RFC 5545 UTF-8 折行、PNG OG、Python 3.10 语法检查与 SSR/SEO 验证）：

```bash
python -m unittest discover -s tests -v
```

## 来源与许可证

- 数据来源：**출처: GenRank.com**（https://www.genrank.com/ko-kr/c/services-health-checkup）
- MIT License。
