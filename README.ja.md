# GenRank Radar — 複数 AI 間のブランド推奨格差・信頼区間・引用元トラッカー

**言語**: [English](README.md) | [한국어](README.ko.md) | [简体中文](README.zh-CN.md) | **日本語**

**GenRank Radar** は、**GenRank.com 2027 開発コンテスト**向けに構築された依存パッケージ不要（Zero-dependency）のテレメトリ Web アプリケーションです。すべての主要モジュールが GenRank.com 独自の週次マルチ AI 計測構造（`ChatGPT`・`Claude`・`Gemini`・`Naver AI Briefing` の可視性スコア、95% 信頼区間、週次順位推移、引用元ドメイン構成）を前提に設計されており、GenRank.com のデータから直接的な実務インサイトを引き出します。

---

## 実装済みの主要機能

1. **01 // クロス AI 可視性乖離マトリクス（Cross-LLM Divergence Matrix）**
   - 4 つの AI プラットフォームにおけるブランド可視性スコアと正確な **95% 信頼区間（CI）エラーバー**を Tufte インライン SVG チャートで可視化します。
   - 最高スコア AI と最低スコア AI の **95% 信頼区間が重複しない統計的有意格差**（$\text{CI}_{\text{low}}(\max) > \text{CI}_{\text{high}}(\min)$）を自動検出します。
2. **02 // 週次ランクショック・モメンタム検知（Weekly Rank Shock & SNR）**
   - 前週比スコア変動（$\Delta s$）を合成 95% CI ノイズフロア（$\sqrt{\text{hw}_t^2 + \text{hw}_{t-1}^2}$）と比較します。
   - 統計的に有意な **`BREAKOUT`（急上昇）**・**`SHOCK_DROP`（急落）**とサンプリング誤差内の **`WITHIN_CI_NOISE`** を明確に分離し、6 週間推移と 95% CI バンドを表示します。
3. **03 // 引用元ドメイン依存性グラフ（Citation Source Dependency Graph）**
   - Web ドメインから各 AI プラットフォームへの引用構成比を二部（Bipartite）SVG フロー図で描画し、**ハーフィンダール・ハーシュマン指数（`HHI`）**により単一引用元への集中リスク（`LOW` / `ELEVATED` / `CRITICAL`）を評価します。
4. **04 // ブランド対カテゴリ ベンチマークカード出力 & `⌘K` コマンドパレット**
   - 選択ブランドとカテゴリ中央値・P75・首位スコアを 4 プラットフォーム別に比較し、ワンクリックで **Markdown コピー**、**`.md` ダウンロード**、UTF-8 BOM 付き **`.csv` ダウンロード**を実行できます。
   - `⌘K`（`Ctrl+K`）コマンドパレット、ライト／ダーク切替（`ATELIER SILICON`）、全稼働ステート（`LIVE/DEMO`・`LOADING`・`EMPTY`・`ERROR`）、リアルタイム **API Connection & Schema Inspector** ドロワーを備えています。

---

## クイックスタート（外部依存ゼロ）

**Python 3.10+** の標準ライブラリのみで動作します（`pip install` 不要）。

```bash
cd contests/genrank2027/app
python server.py
```

ブラウザで `http://127.0.0.1:8787` を開きます。

### ライブ `GENRANK_API_KEY` の接続方法（公式 GenRank API v2）

1. `https://www.genrank.com/ko-kr/contest` で参加登録（`30回/分・1,000回/日・10,000回/月`、`2027-01-19` まで）を行い、`https://www.genrank.com/api-key` で `grk_...` キーを発行します。
2. ソースコードにキーを直書きせず、環境変数から渡します。
   ```powershell
   $env:GENRANK_API_KEY = "grk_your_live_key"
   python server.py
   ```
3. `GENRANK_API_KEY` が設定されると、バックエンドは公式 GenRank API v2（`GET /categories`・`/categories/{key}/rankings`・`/categories/{key}/matrix` の `mentions`/`trials` からの厳密 Wilson 95% CI・`/categories/{key}/history`・`/categories/{key}/citations`）を `Authorization: Bearer`、`language=ko`、`ETag`（`If-None-Match`）、`600秒` サーバー TTL キャッシュ付きで自動連携し、画面に **`출처: GenRank.com`** を明示します。
4. クラウドデプロイ用 `Dockerfile`・`render.yaml`（`PORT` 自動バインド＋ `GENRANK_API_KEY` シークレット設定）を同梱し、`14/14` の単体・v2 モック・HTTP E2E テストを通過しています。

> **データ出典の明示**: `GENRANK_API_KEY` 未設定時は、ヘッダー・バナー・出力レポートすべてに **`DEMO SNAPSHOT — LIVE API KEY 미연결`** を明記し、オフラインプレビューデータとライブ API 応答を混同しない設計としています。

---

## 静的ホスティング対応

`static/` ディレクトリは Cloudflare Pages・Vercel・GitHub Pages へそのまま静的デプロイ可能です。Python プロキシが存在しない環境では、クライアント側でのオフラインスナップショット表示と Markdown/CSV 出力へ自動的に切り替わります。

---

## 自動テストと検証

```bash
cd contests/genrank2027/app
python -m unittest discover -s tests -v
```

95% CI 非重複判定、週次 SNR ショック分類、HHI 引用集中度、Markdown/CSV 出力、許可ホスト検証（`genrank.com` 限定）、ローカル HTTP E2E、およびセキュリティ・規定準拠チェックを一括検証します。
