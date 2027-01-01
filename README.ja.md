# 最後の一口 (`마지막 한 모금`) v7 —「一口、二つの結果」同時チルト比較グラス＆健診前夜・紙の絶飲処方箋 (GenRank.com API v2)

[English](README.md) · [한국어](README.ko.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md)

- **主な機能**：ページを開いて一度傾けるだけで、**「一口、二つの結果」 (`한 모금, 두 개의 결과`)** が**同じ午前 `09:00` 健診・同じ夜 `22:00`**における 2 つの病院グラスを同時に傾けます。早期締切の病院（`강남세브란스병원 헬스체크업`、公式 `21:00` 以降水を含む絶食）は朱色の **`물 금지 봉인 (0mL)`** スタンプと低いノック音で遮断され、余裕のある病院（`서울대학교병원 헬스케어시스템 강남센터`、公式 8 時間絶飲 → `01:00`）は **`-25mL`** の水がそのまま注がれることで、**GenRank.com API v2** のライブ AI 回答が見落としがちな**同一地域内 4 時間の絶飲時刻差**を 10 秒で体感できます。`내 병원 물 시계` または病院名を選ぶと、個人用 1 秒カウントダウン、`+150mL` 飲水ログ、家族向け大文字薬袋 PNG (`1080×1350`)、1 ページ冷蔵庫印刷用処方箋 (`static/print.css`)、D-7→D-0 リターンパス、RFC 5545 `.ics` カレンダー通知へ即座に切り替わります。
- **本番サイト**：https://genrank-radar.onrender.com · **出典表記**：`출처: GenRank.com`
- **検証資料**：[実 Chrome 6 ビューポート＆同時チルト検証 (`docs/device.md`)](docs/device.md) · [Chrome 自動検証 JSON (`docs/phone-audit.json`)](docs/phone-audit.json) · [81 ルート SEO・OG PNG 監査 (`docs/url-check.json`)](docs/url-check.json)

> **医療安全上の注意**：2 グラス同時チルト比較は体験デモ (`체험용 비교`) であり、保存済みの予約・飲水ログ・カレンダーを変更しません。実際の絶食・絶飲は必ず予約病院の公式案内を優先し、服用中の薬を自己判断で中止・変更しないでください。

---

## クイックスタート＆ローカル検証（外部依存ゼロ）

**Python 3.10+** 標準ライブラリのみで動作します（`pip install` 不要）：

```bash
export GENRANK_API_KEY="your_genrank_api_v2_key"   # 任意：未設定時は江南オフラインデモ（4回答）で起動
python server.py                                    # http://127.0.0.1:8787 で SSR サーバーを起動
python -m unittest discover -s tests -v             # 全 30 件の単体・安全・正規表現・SEO・障害注入テストを実行
python tests/phone_audit.py                         # 実ヘッドレス Chrome で 320/360/375/390/430/1440px を検証
```

---

## GenRank.com API v2 エンドポイントとデータ別直接リンク

すべての上流 API リクエストはサーバー側 (`api/genrank_client.py`) のみで `Authorization: Bearer <GENRANK_API_KEY>` を用いて実行します（ブラウザ JS 非露出・ソース未記載）。初期 SSR HTML 内の各病院・地域発見・AI モデル行には、検証済みの個別 `GenRank.com` 公開ページへの直接リンクを配置しています：

| GenRank.com API v2 / 公開リンク | 呼び出し・表示箇所 | 用途およびキャッシュ・リンク方針 |
|---|---|---|
| `GET /api/v2/runs?language=ko&weeks=4` | `api/genrank_client.py` | 公開済み最新測定週 (`week_start`) を単調増加で追跡し、並行更新時の巻き戻りを防止します。 |
| `GET /api/v2/questions/services-health-checkup--{region}/results?language=ko` | `api/genrank_client.py` | 韓国 16 地域の健診センター推薦と回答を取得し、スキーマ検証後のみキャッシュを更新。障害時は直前の正常キャッシュを保持します。 |
| `https://www.genrank.com/ko-kr/e/{entity_slug}` | `api/last_sip_pages.py` | 初期 HTML 先頭 6KB 内、同時チルト 2 グラス直下、処方箋ヘッダー、病院一覧に病院名付きリンク (`강남세브란스병원 헬스체크업 · GenRank ↗`、`서울대병원 강남센터 · GenRank ↗`) を直結します。 |
| `https://www.genrank.com/ko-kr/q/services-health-checkup--{region}` | `api/last_sip_pages.py` | 各実測発見カード、AI モデル行、原文判定行のすぐ隣に対象地域の質問ページをリンクします。 |
| `https://www.genrank.com/ko-kr/c/services-health-checkup/r/{region}` | `api/last_sip_pages.py` | 上部出典チップ、ヒーロー部、地域病院一覧から地域ランキングページへ直結します。 |

---

## 外部 CSS 分割設計と実ブラウザ検証

`<head>` への巨大なインライン `<style>` を廃止し、役割別の 4 つの外部 CSS を直接読み込むことで `<body>` を約 `2,500` 文字目から開始し、モバイル対応コードを明確に検証可能にしています：

- [`static/base.css`](static/base.css) — Editorial Monolith 紙処方箋トークン（`#F6F2EA` 紙地、`#FCFBF8` 処方紙、`#181715` 墨インク コントラスト比 `16.04:1`–`17.31:1` WCAG AAA、`#1F6F7E` 水色、`#B83820` 封印朱色、`#1D684A` 確認バッジ）、2 グラス同時チルト比較 UI、低輝度アンバー夜間画面（`#141210` / `#E5984B`）。
- [`static/phone.css`](static/phone.css) (`media="(max-width: 760px)"`) — モバイル専用（`320px`/`360px`/`375px`/`390px`/`430px`）：42px スリムヘッダー、前置き説明なしで `360×740` ファーストビュー内に 2 グラス＋同時チルトボタンを収める設計、4 列折り返し時刻選択、`>= 44px` タップ領域、`<details class="mobile-excerpt">` による根拠保持。
- [`static/wide.css`](static/wide.css) (`media="(min-width: 761px)"`) — デスクトップ 2 カラム構成（`348px` グラス比較＋紙処方箋）および 3 列発見グリッド。
- [`static/print.css`](static/print.css) (`media="print"`) — 冷蔵庫・枕元貼付用の 1 ページ印刷処方箋。

| モバイル初画面 2 グラス (`360×740`, 2×) | モバイル同時チルト実行 (`360×740`, 2×) | モバイル個別ベッドサイド (`360×740`, 2×) |
| :---: | :---: | :---: |
| ![モバイル初画面 2 グラス 360x740](docs/screenshots/mobile-360x740-home.png) | ![モバイル同時チルト 360x740](docs/screenshots/mobile-360x740-split-2200.png) | ![モバイル個別グラス 360x740](docs/screenshots/mobile-360x740-glass.png) |

![デスクトップ 2 グラス同時チルト画面 1440x900](docs/screenshots/desktop-1440x900-split-2200.png)

---

## 全国実測データ交差発見 (`api/protocol_audit.py`)

`audit_nationwide_regions()` が同一測定週の `GenRank.com API v2` 回答と一次確認済みの韓国病院公式案内 (`data/hospital_protocols.json`) を動的に突合します：
- **集計範囲の明記**：ローカルで `GENRANK_API_KEY` 未設定時は江南オフラインデモ（**4 回答**、`seoul-gangnam`、`week_start: 2026-12-27`）で動作し、本番 16 地域環境（`week_start: 2026-12-27`、6 AI モデル、**有効 96 回答**）では以下 3 点を算出します：
  1. **夜 22 時・第 1 位推薦の死角 (`밤 10시 1순위 추천 사각지대`)**：AI が 1 位に挙げた病院が 20:00〜21:00 の早期絶飲締切であるにもかかわらず具体的な飲水締切時刻を案内しなかった件数をモデル別に集計し、該当 `/ko-kr/q/...`・`/ko-kr/e/...` へ直結します。
  2. **「半分の絶食案内」の罠（本番 16 地域 `30 / 31` 件 · `96.8%`）**：絶食や準備に言及した回答でさえ、ほとんどが水を止める時刻を欠落しています。
  3. **首都圏の案内逆転現象（本番 16 地域 `+18.8%p`）**：首都圏 9 地域の完全未言及率 (`75.9%`) が非首都圏 7 地域 (`57.1%`) を上回りました。

---

## ルート別動的 SEO・安全性・自動検証

- **インデックス対象 SSR ルート**：`/`、`/nationwide`、`/m/{model_slug}`、`/r/{region_slug}`、`/e/{region_slug}/{center_slug}`、`/q/services-health-checkup--{region}`、`/evidence/{region_slug}` — 全ルートで固有 `<title>`・`<meta description>`・`canonical`・JSON-LD・固有 PNG Open Graph 画像 (`/og/glass.png`) を生成。
- **個人ユーティリティルート**：`/calendar/last-sip.ics`（`?stages=1` で D-7/D-3/D-1/D-0 の UTC `Z` 75 バイト折り返し予定）および `/card`（`noindex, nofollow`、`private, no-store`、期限切れセンターは HTTP `404`）。
- **自動検証**：**`30 / 30`** 件の単体・医療安全・正規表現（`"건물 개방"`・`"음식물"`・`"약물"` の誤検出防止）・Python 3.10 AST テスト (`tests/test_last_sip.py`) ＋ **`tests/phone_audit.py`** 実 Chrome 6 ビューポート E2E 検証（横溢れ `0px`、コンソールエラー `0` 件、デモ時の `localStorage` 完全分離、センサー拒否フォールバック、`prefers-reduced-motion`）。
