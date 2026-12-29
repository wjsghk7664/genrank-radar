# 最後の一口 (`마지막 한 모금` / The Last Sip) v5 — GenRank.com API v2 連動・健康診断 飲水締切処方時計

[English](README.md) · [한국어](README.ko.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md)

- **概要**: **GenRank.com API v2** の韓国16地域・健康診断AI推薦回答を**健診前夜の紙の絶飲食処方票**へと変換し、質問したAIによる4時間の飲水締切差と欠落した絶食・服薬注意を赤ペン対照で可視化。D-7〜当日の再訪パス、家族共有用PNG処方票、`.ics`カレンダー通知まで一括提供します。
- **公開URL**: https://genrank-radar.onrender.com · **出典**: `출처: GenRank.com`
- **検証証跡**: [モバイル・デスクトップ検証 (`docs/device.md`)](docs/device.md) · [ルート・SEO整合性レポート (`docs/url-check.json`)](docs/url-check.json)

> **医療安全に関する注意**: 常に予約病院の公式案内書を最優先してください。処方薬の自己判断による中止・変更は絶対にしないでください。

---

## クイックスタート・ローカル実行と検証（外部依存 0）

**Python 3.10+** 標準ライブラリのみで起動します（`pip install` 不要）：

```bash
export GENRANK_API_KEY="your_genrank_api_v2_key"   # 任意：未設定時は江南オフラインデモで起動
python server.py                                    # http://127.0.0.1:8787 で SSR サーバーを起動
python -m unittest discover -s tests -v             # 自動回帰・セキュリティ・SEOテスト全26件を実行
```

---

## 呼び出す GenRank.com API v2 エンドポイント一覧（サーバー側限定）

すべての外部 API リクエストはサーバー（`api/genrank_client.py`）からのみ `Authorization: Bearer <GENRANK_API_KEY>` で送信し、ブラウザ露出やコード内記載を一切行いません：

| GenRank.com API v2 パス | 呼び出し元 | 役割・キャッシュ挙動 |
|---|---|---|
| `GET /api/v2/runs?language=ko&weeks=4` | `api/genrank_client.py` | 最新の週次計測（`week_start`）を単調増加で検知し、スキーマ検証通過後のみキャッシュを更新。障害時は直前の有効キャッシュを保持。 |
| `GET /api/v2/questions/services-health-checkup--{region}/results?language=ko` | `api/genrank_client.py` | 韓国16地域の最新 AI 回答（`response_text`・`status`）と推薦健診センターを取得し、飲水締切時計・AI赤ペン検収・全国欠落集計を生成。 |

---

## ルート別 動的 SEO・Open Graph 生成構成

すべてのインデックス対象ルートは [`api/last_sip_pages.py`](api/last_sip_pages.py) の集中関数 **`build_route_seo_meta()`** と [`api/og_png.py`](api/og_png.py) の **`render_glass_og_png()`** により、ルート固有の `<title>`・`<meta name="description">`・`<link rel="canonical">`・JSON-LD・一意の PNG OGP 画像を生成します：

| ルート | 用途 | SEO・キャッシュ方針 |
|---|---|---|
| `/` | 健診前夜処方票、保存済み再訪パス、コップ時計、AI赤ペン検収 | インデックス可 SSR · 固有 `<title>`/`meta`/OG PNG · `WebApplication` JSON-LD |
| `/nationwide` | 全国16地域 × 6 AIモデルの準備情報欠落集計・地域別表 | インデックス可 SSR · 固有 `<title>`/`meta`/OG PNG · `Dataset` JSON-LD |
| `/m/{model_slug}` | AIモデル単体ごとの全国実測アーカイブ | インデックス可 SSR · 固有 `<title>`/`meta`/OG PNG · `WebPage` JSON-LD |
| `/r/{region_slug}` | 韓国16地域別の飲水締切時計・病院比較 | インデックス可 SSR · 固有 `<title>`/`meta`/OG PNG · `WebApplication` JSON-LD |
| `/e/{region_slug}/{center_slug}` | 病院別の公式飲水締切・一次引用・服薬安全ページ | インデックス可 SSR · 固有 `<title>`/`meta`/OG PNG · 未知スラッグ `404` |
| `/q/services-health-checkup--{region}` | 質問別の全 AI 回答判定台帳（全行にクリック可能な `GenRank.com` リンク配置） | インデックス可 SSR · 固有 `<title>`/`meta`/OG PNG · `WebPage` JSON-LD |
| `/evidence/{region_slug}` | 透明な分類基準、JSON台帳、一次病院公式URL一覧 | インデックス可 SSR · 固有 `<title>`/`meta`/OG PNG · `Dataset` JSON-LD |
| `/calendar/last-sip.ics` · `/card` | RFC 5545 UTC `Z` 4段階 `.ics`（`?stages=1`）および家族共有カード | `noindex, nofollow` · `private, no-store` · 期限切れセンター `404` |
| `/api/nationwide` · `/api/evidence/{region}` · `/api/health` | 機械可読 JSON 監査フィード・ヘルスチェック | サーバー側プロキシ（APIキー非公開） |
| `/sitemap.xml` · `/robots.txt` · `/og/glass.png` | 週次動的サイトマップおよび標準ライブラリ PNG OGP 生成 | `week_start` と同期した `lastmod` |

---

## エディトリアル処方票デザインとモバイル（`320×568`〜`1440×900`）実測検証

青い水グラデーション・ガラスカード・均一な数字ボックスを全廃し、**病院の健診前夜 紙の処方票**デザイン（`static/styles.css`：コットン紙 `#F6F2EA`、印刷インク `#181715`、単色ミネラルティール `#1F6F7E`、朱色の締切線 `#B83820`、`2px` 印刷罫線）を採用。実ヘッドレス Google Chrome CDP（`Emulation.setDeviceMetricsOverride`）にて `320×568`・`360×740`・`390×844`・`430×932`・`1440×900` を実測し、**横はみ出し `0 px`・タップ領域 `38/38`（`>= 44 px`）・コンソールエラー `0` 件**を確認済みです（詳細：[`docs/device.md`](docs/device.md)）：

| モバイル初回画面 (`360×740`) | モバイル インクコップ (`360×740`) | モバイル処方票・アクション (`360×740`) |
| :---: | :---: | :---: |
| ![Mobile Home 360x740](docs/screenshots/mobile-360x740-home.png) | ![Mobile Glass 360x740](docs/screenshots/mobile-360x740-glass.png) | ![Mobile Return Pass 360x740](docs/screenshots/mobile-360x740-return-pass.png) |

| デスクトップ処方票 (`1440×900`) | デスクトップ全国監査 (`1440×900`) |
| :---: | :---: |
| ![Desktop Home 1440x900](docs/screenshots/desktop-1440x900-home.png) | ![Desktop Nationwide 1440x900](docs/screenshots/desktop-1440x900-nationwide.png) |

---

## GenRank.com API v2 全国16地域 実測発見

**GenRank.com API v2** の全国16地域 × 6 AIモデル（**有効回答 `96`件**、`2026-12-27`週）と病院公式注意事項の一次ページを照合した実測結果です：

| 実測指標（`2026-12-27`、`16`地域 · 有効AI回答 `96`件） | 件数 | 割合 |
|---|---:|---:|
| 具体的な**飲水締切時刻**を記載した回答（`water_specific`） | **`1 / 96`** | **`1.0%`** |
| **処方薬の注意**（血圧・糖尿病・抗血栓薬）を記載した回答 | **`1 / 96`** | **`1.0%`** |
| 絶食・飲水案内が**一切ない**回答（`none`） | **`65 / 96`** | **`67.7%`** |
| **AIモデル別 1位病院の飲水締切差**（江南 午前`9:00`健診基準） | **`4.0時間`** | `21:00` ↔ `01:00` |
| **同地域 確認済み全病院の飲水締切差**（江南 午前`9:00`基準） | **`5.0時間`** | `20:00` ↔ `01:00` |

- **厳格な医療誠実性（`identity_verified` vs `has_numeric_cutoff`）**: 分院・地域スコープ照合で誤紐付けを防止し、条件型案内・大腸内視鏡（`prep=colon`）・未検証機関では推測時刻を一切表示しません。

---

## v5 主な機能

1. **初回画面即利用・保存済み再訪パス（`#saved-pass-bar`）**: 病院・時刻・日付を選んで即座に飲水締切を確認し、ワンタップで**マイ健診処方票として保存**（予約単位のローカル保存、再訪時自動復元、D-Day カウントダウン、チェックリスト進捗 `0/4`〜`4/4`、GenRank 週次更新検知、締切 60・15分前ブラウザ通知予約）。
2. **家族共有用 PNG 処方票（`#download-card-png-btn`）＆ 4段階 `.ics` カレンダー**: 外部送信なしでブラウザ内 Canvas から `1080×1350` 紙処方票 PNG を生成し家族へ即共有。D-7/D-3/D-1/当日の RFC 5545 UTC `Z` `.ics` 通知と `/card` 共有リンクにも対応。
3. **AI回答 赤ペン検収（`#ai-redline-section`）**: 各AIモデルをタップすると1位推薦病院の締切時刻へコップ水位が連動し、Markdown記号を整形した抜粋・欠落スタンプ・全データ行横のクリック可能な `GenRank.com` 原文リンクを表示。
4. **インタラクティブコップ＆病院名即時検索（`#hospital-search-input`）**: 単色ミネラルティール水面のドラッグ・傾き・`一口飲む (-25mL)`体験（音声デフォルトOFF、`prefers-reduced-motion`準拠）と地域比較リストの即時検索を搭載。
5. **障害耐性と自動テスト（`26`件）**: 分院誤照合防止、午後`13:30`・大腸内視鏡安全、HTTP `200`/`400`/`404`/`503`、`429`/`500`/`404`/タイムアウト/空応答/不正JSON/`IncompleteRead` 障害注入、並行単調週キャッシュ、CSPヘッダー、ルート固有SEO・OG PNGバイト検証、Python 3.10 AST構文・シークレット検査を全件通過。

## ライセンスおよび出典

- データ出典: **출처: GenRank.com** (https://www.genrank.com/ko-kr/c/services-health-checkup) · MIT License.
