# 最後の一口 (`The Last Sip`) v6 — GenRank.com API v2 連動・健診前夜の枕元絶水タイマー＆紙の処方表

[English](README.md) · [한국어](README.ko.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md)

- **サービス概要**：**GenRank.com API v2** の韓国 16 地域リアルタイム健診データをもとに、**健診前夜の枕元絶水カウントダウン、ブルーライトを抑えた夜間枕元モード、印刷用「紙の絶食処方表」**を生成する Web アプリです。予約病院と健診時刻を選ぶだけで、1 秒単位の絶水タイマー、今夜の実際の水分摂取ログ（`+150mL`）、親・家族向けの大きな文字の薬袋風 PNG（`1080×1350`）、冷蔵庫貼付用の 1 枚印刷（`@media print`）、D-7→当日リターンパス、4 段階 `.ics` カレンダー通知まで完結します。
- **公開 URL**：https://genrank-radar.onrender.com · **出典**：`출처: GenRank.com`
- **検証レポート**：[モバイル・デスクトップ表示検証 (`docs/device.md`)](docs/device.md) · [81 ルート本番 SEO・OG-PNG 監査 (`docs/url-check.json`)](docs/url-check.json)

> **医療安全上の注意**：必ず予約病院から受け取った公式案内を最優先してください。服用中の処方薬を自己判断で中止・変更しないでください。

---

## ローカル起動・自動テスト（外部パッケージ不要）

**Python 3.10+** 標準ライブラリのみで起動します（`pip install` 不要）：

```bash
export GENRANK_API_KEY="your_genrank_api_v2_key"   # 任意：未設定時は江南オフラインデモで起動
python server.py                                    # http://127.0.0.1:8787 で SSR サーバー起動
python -m unittest discover -s tests -v             # 全 27 件の自動回帰・セキュリティテストを実行
```

---

## 利用している GenRank.com API v2 エンドポイント（サーバー専用）

すべての外部 API 通信はサーバー側（`api/genrank_client.py`）で `Authorization: Bearer <GENRANK_API_KEY>` を用いて実行し、ブラウザやリポジトリには一切露出しません：

| GenRank.com API v2 エンドポイント | 呼び出し元 | 役割とキャッシュ動作 |
|---|---|---|
| `GET /api/v2/runs?language=ko&weeks=4` | `api/genrank_client.py` | 最新の公開測定週（`week_start`）を単調増加で検知し、スキーマ検証後にキャッシュを更新（障害時は前回の正常キャッシュを保持）。 |
| `GET /api/v2/questions/services-health-checkup--{region}/results?language=ko` | `api/genrank_client.py` | 韓国 16 地域の健診おすすめ回答（`response_text`、`status`）と病院一覧を取得し、紙の処方表・注意スタンプ・全国盲点分析を生成。 |

---

## ルート別の動的 SEO・Open Graph 実装

すべてのインデックス対象ルートは [`api/last_sip_pages.py`](api/last_sip_pages.py) の **`build_route_seo_meta()`** と [`api/og_png.py`](api/og_png.py) の **`render_glass_og_png()`** により、固有の `<title>`、`<meta name="description">`、`<link rel="canonical">`、JSON-LD、バイト単位で固有の動的 PNG OG 画像を生成します：

| ルート | 機能 | SEO・キャッシュ方針 |
|---|---|---|
| `/` | 枕元絶水タイマー、夜間枕元モード、水分ログ、印刷用処方表、D-7→当日パス | インデックス可 SSR · 固有タイトル/説明/OG PNG · `WebApplication` JSON-LD |
| `/nationwide` | 全国 16 地域の臨床盲点 3 大発見と地域別検証表 | インデックス可 SSR · 固有タイトル/説明/OG PNG · `Dataset` JSON-LD |
| `/m/{model_slug}` | AI 回答ソースごとの全国地域実測ページ | インデックス可 SSR · 固有タイトル/説明/OG PNG · `WebPage` JSON-LD |
| `/r/{region_slug}` | 全国 16 地域の病院別公式絶水処方表と時刻差の対照 | インデックス可 SSR · 固有タイトル/説明/OG PNG · `WebApplication` JSON-LD |
| `/e/{region_slug}/{center_slug}` | 病院別の公式絶水時刻、一次出典引用、服薬安全ページ | インデックス可 SSR · 固有タイトル/説明/OG PNG · 未登録スラッグは `404` |
| `/q/services-health-checkup--{region}` | 質問別回答判定表（全行にクリック可能な `GenRank.com` リンク配置） | インデックス可 SSR · 固有タイトル/説明/OG PNG · `WebPage` JSON-LD |
| `/evidence/{region_slug}` | 判定基準、JSON 台帳、病院公式一次 URL 一覧 | インデックス可 SSR · 固有タイトル/説明/OG PNG · `Dataset` JSON-LD |
| `/calendar/last-sip.ics` · `/card` | RFC 5545 UTC `Z` 4 段階 `.ics`（`?stages=1`）および家族共有カード | `noindex, nofollow` · `private, no-store` · 期限切れ施設は `404` |
| `/api/nationwide` · `/api/evidence/{region}` · `/api/health` | 機械可読 JSON 監査フィードとヘルスチェック | サーバープロキシ（API キー非露出） |

---

## モバイル・デスクトップ UI 設計、タイポグラフィおよび実ブラウザ検証

ありきたりな青グラデーションやガラス風カード、装飾的な数字グリッドを排し、**韓国の大学病院で受け取る健診前夜の「紙の絶食処方表」**として設計しました。さらに深夜に寝ぼけて水を飲んでしまう事故を防ぐ、**低刺激アンバーの夜間枕元モード**（`#141210` 墨地 + `#E5984B` アンバー）を備えています：

| モバイル初期画面 (`360×740`, 2x DPR) | モバイル水グラス＆水分記録 (`360×740`) | モバイル夜間枕元モード (`360×740`) |
| :---: | :---: | :---: |
| ![モバイル初期画面 360x740](docs/screenshots/mobile-360x740-home.png) | ![モバイル水グラス 360x740](docs/screenshots/mobile-360x740-glass.png) | ![モバイル夜間枕元モード 360x740](docs/screenshots/mobile-360x740-bedside-night.png) |

![デスクトップ紙の処方表ワークスペース 1440x900](docs/screenshots/desktop-1440x900-home.png)

| 視覚・レスポンシブ仕様 | 実測結果（`static/styles.css` · Chrome CDP） |
|---|---|
| **書体・階層・数字設計** | 本文 `16px`（`Pretendard` / `Noto Sans KR`）、見出し明朝（`Noto Serif KR` `clamp(1.24rem, 3.6vw, 1.92rem)`）、`word-break: keep-all`、カウントダウンの揺れを防ぐ等幅数字 `tabular-nums lining-nums`。 |
| **配色・WCAG AAA コントラスト** | 綿紙 `#F6F2EA`、処方用紙 `#FCFBF8`、印刷墨 `#181715`（コントラスト比 `>15:1`）、フラットなミネラルティール `#1F6F7E` 水面、朱色 `#B83820` 締切線・注意スタンプ、臨床グリーン `#1D684A` 検証済みバッジ。 |
| **モバイル表示・タップ領域** | ヘッドレス Chrome CDP で `320×568`・`360×740`・`390×844`・`430×932`・`1440×900` を実測：**全幅で横はみ出し `0px`**、全ボタン・入力欄 **`>= 44px`**、コンソールエラー `0 件`、`@media print` 1 枚印刷、モバイル `<details>` で根拠原文を完全保持。 |

---

## 全国 16 地域（96 件）のリアルタイム交差分析で見つけた 3 つの盲点

[`api/protocol_audit.py`](api/protocol_audit.py) の `audit_nationwide_regions()` が本番の `GenRank.com API v2` 週次回答（`2026-12-27` / `2026-53週`）から毎週動的に算出し、各発見カードの横にクリック可能な `GenRank.com` 原文リンクを付しています：

1. **「片手落ち絶食」の罠（`30 / 31 件` · `96.8%`）**：絶食や健診準備に実際に触れた回答 `31` 件のうち、**`30` 件（`96.8%`）が肝心の「具体的な絶水時刻」を欠落**していました（絶食時間のみ `7` 件 + 一般言及 `23` 件、具体的絶水時刻は `1` 件のみ）。
2. **早期絶水病院の盲点（`24 / 25 件` · `96.0%`）**：公式案内で前夜 20:00〜21:00 絶水（12〜13 時間絶食、午前 0〜1 時締切より 4〜5 時間早い）を要する病院をおすすめした **7 地域（江南・永登浦・水原・釜山・大邱・光州・済州）`25` 件**のうち、**`24` 件（`96.0%`）が絶水時刻を警告していません**でした。
3. **首都圏の案内欠落逆転現象（`+18.8%p`）**：**首都圏 9 地域（`54` 件）**の完全未記載率は **`75.9%`（`41/54`、盆唐は `100%`）**となり、**非首都圏 7 地域（`42` 件）の `57.1%`（`24/42`）**を **`+18.8%p`** 上回りました。全国唯一の具体的な絶水時刻案内 1 件もソウルではなく**光州**で確認されました。

---

## 主な機能と検証サマリー

- **健診前夜の枕元ツール**：1 秒単位カウントダウン、ドラッグ可能な水グラス（`250mL`/10 口）、WebAudio 水滴音、傾きセンサー水面、全画面の**夜間枕元モード**、病院・予約日別に記録する **`+150mL` 水分摂取ログ**（締切後は自動ロック）。
- **家族共有と D-7→当日リターンループ**：ワンタップの**親・家族向け大文字薬袋 PNG（`1080×1350`）**、1 枚**冷蔵庫貼付印刷（`@media print`）**、**マイ健診表保存パス**（D-Day 段階・水分ログ・チェックリスト `0/4〜4/4`・60/15 分前通知・GenRank 週次変化監視）、RFC 5545 UTC `Z` 4 段階 `.ics`（`?stages=1`）。
- **医療安全と堅牢性**：分院単位の一次公式ガイド登録（午後・大腸内視鏡の推測禁止、服薬自己中止禁止）、API キー非露出、厳格な CSP、**自動回帰・障害注入・Python 3.10 AST・SEO テスト `27/27` 全件合格**。
