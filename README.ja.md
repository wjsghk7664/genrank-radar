# 買う？買わない？（Salkka-Malkka）— GenRank.com API v2 連動・購入直前ブラインド判定ツール

[English](README.md) · [한국어](README.ko.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md)

**ライブ公開 URL**: https://genrank-radar.onrender.com  
**データ出典**: `출처: GenRank.com`（公式週次ライブ API v2）

## サービス概要

**《買う？買わない？（살까 말까）》** は、**今夜ネットショップの購入ボタンを押す直前**に「PR記事やステマ口コミに流されていないか」を確認したい一般消費者のための意思決定ツールです。

単なる順位表やダッシュボードではなく、リアルタイムの **GenRank.com API v2** 週次データを 3 つの体験へ組み替えました：

1. **ブランド名を隠したブラインド二択対決（`/`、`/c/{category_key}`）**：2 つの実在ブランドの名称を隠した状態で、6 つの AI モデルの推薦率と 95% Wilson 信頼区間の差、直近 11 週の推移、引用元エコシステム構成（ブログ・コミュニティ / 動画レビュー / EC サイト）のみを見て選択します。選んだ瞬間にブランド名と隠れたプラットフォーム偏りが明かされます。
2. **予算・1 日あたりコストを加味した 1 分購入判定＆7 日間保留ワークフロー（`/vs/{category_key}/{slug_a}/{slug_b}`、`/calendar/cooling-off.ics`）**：GenRank の実測データに購入予定価格・使用予定月数（1 日あたりの使用単価）・購入目的（コスパ重視 / ギフト / 長期利用）を組み合わせ、結果画面からそのまま次の行動へ進めます：
   - 翌週月曜日の GenRank 新規計測週に合わせた **7 日間保留カレンダー（`.ics`）のダウンロード**
   - ブラウザの **7 日保留リスト保存**（翌週以降に再訪問すると、保存時と最新週の順位・推薦率変化を自動比較）
   - 家族や友人に二択投票を依頼できる **専用共有リンク**（`navigator.share` / クリップボードコピー）
   - 最安値検索・リアルなデメリット動画レビューへのワンクリック遷移
3. **100% サーバーサイドレンダリング（SSR）のカテゴリ・ブランド・質問別個別 URL（`/c/{key}`、`/e/{key}/{slug}`、`/q/{key}/{question_slug}`）**：初期 HTML 内にリアルタイム実測データ、ページ別 `<title>`・`<meta name="description">`・標準ライブラリのみで生成する `1200×630` PNG `og:image`（`/og/card.png`）・JSON-LD・`/robots.txt`・`/sitemap.xml`・計測週表記、および公式 `GenRank.com` 各ページ（`/ko-kr/c/...`、`/ko-kr/w/.../c/...`、`/ko-kr/e/...`、`/ko-kr/q/...`、`/ko-kr/sources`）への直接リンクを備えています。

## 使用している GenRank.com API v2 エンドポイント

すべての API 通信はサーバー側で `Authorization: Bearer <GENRANK_API_KEY>` 環境変数のみを用いて実行し、ブラウザやリポジトリへキーを露出しません：

- `GET /api/v2/runs?language=ko&weeks=4` — 最新の完了計測週（`week_start`）を確認し、新しい週のデータが公開された時点でキャッシュを自動破棄・再取得します。
- `GET /api/v2/categories?language=ko&limit=200` — 韓国語ショッピングカテゴリ一覧を取得。
- `GET /api/v2/categories/{key}/rankings?language=ko&limit=25` — 最新および前週のブランド順位を取得。
- `GET /api/v2/categories/{key}/matrix?language=ko&limit=20` — 各 AI モデルの試行・言及回数から Wilson 95% 信頼区間を算出。
- `GET /api/v2/categories/{key}/history?language=ko&weeks=12&top=20` — 週次推移とノイズフロア比（SNR）による急上昇・急落判定。
- `GET /api/v2/categories/{key}/citations?language=ko&limit=25&urls=3` — 引用ドメイン比率と情報源エコシステム分類。
- `GET /api/v2/categories/{key}/questions?language=ko&limit=15` — 実際の購入相談質問一覧を取得。
- `GET /api/v2/questions/{slug}/results?language=ko` — 個別質問ページ（`/q/{key}/{slug}`）向けの推薦ブランドを取得。

## ローカル起動・テスト実行

外部パッケージ不要（Python 3.10+ 標準ライブラリのみ）：

```bash
export GENRANK_API_KEY="取得した_GenRank_API_v2_キー"
python server.py
# http://127.0.0.1:8787 を開く
```

自動テスト実行（統計計算、ブラインド対決、`.ics` カレンダー、PNG OG 画像、週次キャッシュ自動更新、SSR/SEO ルート、セキュリティ検証）：

```bash
python -m unittest discover -s tests -v
```

## 出典・ライセンス

- データ出典：**출처: GenRank.com**（https://www.genrank.com）
- MIT License。
