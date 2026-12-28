# 最後の一口 (`마지막 한 모금` / The Last Sip) — GenRank.com API v2 連動 AIモデル別・健康診断の断水時計

[English](README.md) · [한국어](README.ko.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md)

- **本番デプロイ**: https://genrank-radar.onrender.com
- **データ出典**: `출처: GenRank.com`（公式・毎週ライブ API v2）
- **検証ドキュメント**: [モバイル・デスクトップ実機ビューポート検証 (`docs/device.md`)](docs/device.md) · [全ルート・SEO整合性レポート (`docs/url-check.json`)](docs/url-check.json)

> **医療安全上の注意**：必ず予約された病院の公式案内を最優先してください。処方薬の自己判断による中止・変更は絶対に行わないでください。

---

## モバイル（`360×740`）・デスクトップ（`1440×900`）実機キャプチャ

本番デプロイ環境（`https://genrank-radar.onrender.com`、韓国 `16` 地域・有効 AI 回答 `96` 件・固有病院ページ `192` 件・サイトマップ `248` URL）に対し、実機ヘッドレス Google Chrome で `320×568`〜`1440×900` 全ビューポートを計測済み（横はみ出し `0 px`、全操作ボタン `54/54` が `>= 44 px`、コンソールエラー `0` 件、本番 `83/83` ルートが HTTP `200` かつ `<title>`・`<meta description>`・JSON-LD・実 OG PNG SHA-256 バイトすべて一意 — 詳細は [`docs/device.md`](docs/device.md) および [`docs/url-check.json`](docs/url-check.json)）：

| モバイル初期画面 (`360×740`・本番) | モバイル水コップ時計 (`360×740`・本番) | モバイル 4段階パス (`360×740`・本番) |
| :---: | :---: | :---: |
| ![モバイル初期画面 360x740](docs/screenshots/mobile-360x740-home.png) | ![モバイル水コップ 360x740](docs/screenshots/mobile-360x740-glass.png) | ![モバイル 4段階パス 360x740](docs/screenshots/mobile-360x740-return-pass.png) |

| デスクトップ夜間ワークスペース (`1440×900`・本番) | デスクトップ全国16地域実測レポート (`1440×900`・本番) |
| :---: | :---: |
| ![デスクトップ初期画面 1440x900](docs/screenshots/desktop-1440x900-home.png) | ![デスクトップ全国レポート 1440x900](docs/screenshots/desktop-1440x900-nationwide.png) |

---

## 背景と実証結果 — GenRank.com API v2 韓国全国16地域ライブ全数監査

**最後の一口（`마지막 한 모금`）** は、きわめて具体的で不安な一瞬のために設計されました。**健康診断前日の夜 20:00**、受診者本人（または両親の健診準備を手伝う家族）が *「明日の健診、今夜は何時までなら水を一口飲めるのか？」* と確認する瞬間です。

**GenRank.com API v2** の **韓国全国 16 地域 × 6 AI モデル（`2026-12-27` 計測週、有効回答 `96` 件）** の健診施設推薦データ（`services-health-checkup--{region}`）を全数取得し、推薦病院の **一次公式注意事項ページ**（`.or.kr`・`.ac.kr`・`.healthcare`・`.org`・`.com`）と照合したところ、実際の受診準備を左右する 2 つの明確なギャップが判明しました。

| ライブ実測指標（`2026-12-27`、韓国 `16` 地域・有効 AI 回答 `96` 件） | 件数 | 割合 |
|---|---:|---:|
| **具体的な断水時刻**を明記した回答（`water_specific`） | **`1 / 96`** | **`1.0%`** |
| **服用薬の注意**（血圧薬・糖尿病薬・抗血栓薬）に触れた回答 | **`1 / 96`** | **`1.0%`** |
| **絶食・飲水ルールを一切記述していない**回答（`none`） | **`65 / 96`** | **`67.7%`** |
| **AI モデル別 1 位病院の断水時刻差**（江南 `09:00` 健診・AI 切替のみ） | **`4.0 時間`** | `21:00` ↔ `01:00` |
| **江南推薦健診センター全体の断水時刻差**（江南 `09:00` 公式確認施設全体） | **`5.0 時間`** | `20:00` ↔ `01:00` |

- **昨日どの AI に相談したかだけで、今夜の断水時刻が 4 時間（地域推薦病院全体では 5 時間）変わる**：`2026-12-27` 江南ライブデータで同じ `09:00` 健診でも、`GPT-6 Luna` と `Google AI Overviews` の 1 位は **ソウル大学病院江南センター（当日 `01:00`、8時間前）**、`Naver AI Briefing` の 1 位は **サムスンソウル病院（前夜 `23:00`、`min(24:00, 健診-10h)`）**、`Claude Haiku 5.5` の 1 位は **江南セブランス病院（前夜 `21:00`）** と、AI の 1 位推薦だけで **4.0 時間**の差が生じます（`Gemini 3.5 Flash-Lite`・`Naver AI Tab` の 1 位未検証施設は 2 位へすり替えず公式確認を表示。`KMI 20:00` を含む江南推薦病院全体では **5.0 時間**の差）。
- **AI モデル別の絶食・飲水完全未言及件数（`2026-12-27`、16 地域）**：`GPT-6 Luna` `14/16`、`Claude Haiku 5.5` `13/16`、`Gemini 3.5 Flash-Lite` `13/16`、`Naver AI Briefing` `9/16`、`Naver AI Tab` `9/16`、`Google AI Overviews` `7/16`。
- **厳格な医療誠実性（`identity_verified` vs. `has_numeric_cutoff`）**：分院・地域スコープ照合（`allowed_regions` + `exclude_keywords`）により別分院の誤紐付け（例：盆唐ソウル大病院を江南センターに誤照合しない）を防止します。条件付き案内（*「就寝前まで」* や公式午後規定のない午後健診）および未検証施設では **推測時刻を一切表示せず**、病院公式案内へ直接リンクします。

---

## 主な機能

1. **AI モデル別コップ水位比較 & ライブ回答 X-Ray（`/` · `/r/{region}` · `/m/{model_slug}`）**：昨日質問した AI（`GPT-6 Luna`、`Claude Haiku 5.5`、`Gemini 3.5 Flash-Lite`、`Google AI Overviews`、`Naver AI Briefing`、`Naver AI Tab`）をタップすると、その AI の 1 位病院の断水時刻に合わせてコップ内の水位が即座に上下し、**回答 X-Ray** が欠落フラグ（`断水時刻の未明記`、`服薬注意の未言及`）を GenRank 原文抜粋と並べて提示します。
2. **触覚的な夜間水コップ時計（傾き・一口体験・ドラッグ・任意の水音）**：
   - **自然重力に基づく液面物理**：`18:00`〜健診時刻の単一下端基準時間軸上でコップの底から水が溜まり、揺らめく SVG 曲線メニスカス（`#glass-wave-path`）とドラッグ座標に 1:1 一致するアンバーの断水境界線で直感的に残余時間を示します。
   - **`25 mL` 一口体験シミュレーター**：`한 모금 마셔보기 (-25mL)` を押すと残りの飲水許容量が一口ずつ実際に減り、波紋と任意オンの Web Audio API 水滴音（初期ミュート）が応答します。
   - **スマホ傾き & ドラッグ連動**：ユーザーが有効化した場合のみ `DeviceOrientationEvent`（スマホ）や横ドラッグ（PC）で水面が揺れ、縦ドラッグ／キーボードスライダーで `18:00` から健診時刻まで探索でき、断水境界通過時に短い触覚フィードバック（`navigator.vibrate`）を返します。`prefers-reduced-motion` に完全準拠。
3. **全国 16 地域 × 6 AI モデル実測 & Tufte ヘアライン行列（`/nationwide` · `/api/nationwide` · `/m/{model_slug}` · `/q/{slug}` · `/evidence/{region}`）**：ライブ GenRank API v2 から全 16 地域を並列集計し、`status == "ok"` かつ非空テキストのみを有効分母として 4 区分（`water_specific`、`fasting_specific`、`generic`、`none`）で分類。PC・モバイル双方で根拠文を `<details class="mobile-excerpt">` により隠さず公開し、`GenRank.com` 原文へ直結します。
4. **D-7 → D-3 → D-1 → D-Day 4 段階リターンパス & 一括 `.ics`（`/calendar/last-sip.ics?stages=1` · `/card`）**：健診 1 週間前から当日早朝まで再訪する明確な理由を提供 — **D-7** 抗血栓薬の主治医確認、**D-3** 大腸内視鏡の低残渣食切替、**D-1** 断水カウントダウン、**D-Day** 当日朝の血圧薬・糖尿病薬チェック — GenRank 週次データ更新検知（`savedWeekStart`）、予約単位のローカルチェックリスト、RFC 5545 UTC `Z` `<=75` オクテット UTF-8 折り返し `.ics` カレンダー、`noindex` / `private, no-store` の家族共有カード（存在しない病院リンクは別病院へすり替えず `404` を返却）を備えています。
5. **耐障害性・セキュリティ・完全な SEO 設計**：単調増加週次キャッシュ、キャッシュ置換前のスキーマ検証、原子的テンポラリ書込、厳格な CSP ヘッダ、明確な障害バナーと正確な HTTP ステータス（`200`・`400`・`404`・`503`）、およびアクティブな全インデックス対象ルートにおける `<title>`・`<meta name="description">`・canonical・JSON-LD・実 `/og/glass.png` PNG バイトの 100% 一意性を自動検証済み（[`docs/url-check.json`](docs/url-check.json)）。

---

## ルート・API 構成

| パス | 役割 | SEO / キャッシュ方針 |
|---|---|---|
| `/` | 夜間水コップ時計、AI モデル別水位比較、X-Ray、全国サマリー、4 段階パス | インデックス可 SSR · 固有 OG PNG · JSON-LD `WebApplication` |
| `/nationwide` | 全国 16 地域 × 6 AI モデル欠落スコアボードと地域別監査表 | インデックス可 SSR · 固有 OG PNG · JSON-LD `Dataset` |
| `/m/{model_slug}` | 個別 AI モデルの全国地域別・健診準備案内実測ページ | インデックス可 SSR · 固有 OG PNG · JSON-LD `WebPage` |
| `/r/{region_slug}` | 韓国 16 地域別の断水時計と病院間格差比較 | インデックス可 SSR · 固有 OG PNG · JSON-LD `WebApplication` |
| `/e/{region_slug}/{center_slug}` | 病院別の公式断水時刻、一次引用文、服薬安全案内 | インデックス可 SSR · 固有 OG PNG · 不明時は `404` |
| `/q/services-health-checkup--{region}` | 地域質問ごとの AI 回答判定台帳（GenRank.com 直結） | インデックス可 SSR · 固有 OG PNG · JSON-LD `Dataset` |
| `/evidence/{region_slug}` | 透明な分類基準、JSON 台帳、一次病院公式 URL 一覧 | インデックス可 SSR · 再現可能な検証根拠 |
| `/calendar/last-sip.ics` | RFC 5545 UTC `Z` カレンダー（`?stages=1` で D-7・D-3 通知追加） | `private, no-store` · 該当なしは `404` |
| `/card` | 両親・家族へリンク共有する個人タイムテーブルカード | `noindex, nofollow` · `private, no-store` · 期限切れは `404` |
| `/api/nationwide` · `/api/evidence/{region}` · `/api/health` | 機械可読 JSON 監査フィードおよびヘルスチェック | サーバー側のみで GenRank API v2 呼出（キー非公開） |
| `/sitemap.xml` · `/robots.txt` · `/og/glass.png` | 地域・モデル・質問・根拠・病院を含む動的サイトマップ & PNG OG 生成 | ライブ `week_start` による `lastmod` |

---

## 使用している GenRank.com API v2 エンドポイント

すべての外部呼び出しはサーバー側のみで `Authorization: Bearer <GENRANK_API_KEY>` を付与して実行し、ブラウザやソースコードには一切露出しません。

- `GET /api/v2/runs?language=ko&weeks=4` — 毎週の新規計測（`week_start`）を単調増加で検知し、レスポンス構造の検証後にのみキャッシュを更新します（障害時は前回の有効データを保持）。
- `GET /api/v2/questions/services-health-checkup--{region}/results?language=ko` — 韓国 16 地域のライブ AI 回答（`response_text`、`status`）と推薦健診センター一覧を取得します。

---

## ローカル実行と自動検証テスト

外部 Python パッケージ依存なし（**Python 3.10+** 標準ライブラリのみ）：

```bash
export GENRANK_API_KEY="your_genrank_api_v2_key"
python server.py
# http://127.0.0.1:8787 を開く
```

自動回帰テスト一式を実行（全 `25` テスト — 分院誤照合防止、`13:30` 午後健診・大腸内視鏡安全制御、失効センターの無断代替禁止 `404`、KST 深夜・年越し境界、誠実な分母と捏造ゼロ、`429`/`500`/`404`/タイムアウト/空応答/不正 JSON/`IncompleteRead` 障害注入、並行単調週次キャッシュ、1 位病院保持 AI モデル別 5 時間格差、同一週次全国集計、多段階 RFC 5545 安定 UID UTF-8 ICS 折り返し、アクティブ全ルート固有 SEO・OG PNG バイト、CSP、Python 3.10 AST 構文・秘密値スキャン）：

```bash
python -m unittest discover -s tests -v
```

## ライセンス・出典

- データ出典：**출처: GenRank.com** (https://www.genrank.com/ko-kr/c/services-health-checkup)
- MIT License.
