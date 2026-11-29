# mem0 × Claude Agent SDK：Next.js セキュリティ相談エージェント

AI モデルはナレッジカットオフのため、最新のフレームワークのセキュリティ対策に疎いことがあります。このリポジトリは、Next.js の公式ドキュメントから作った記憶を [mem0](https://github.com/mem0ai/mem0) に持たせ、その記憶をもとに答える相談エージェントを [Claude Agent SDK](https://code.claude.com/docs/en/agent-sdk/overview)（Python）で作った検証用のサンプルです。

解説記事：[AI が知らない最新のセキュリティ対策を mem0 の記憶で補う - Claude Agent SDK で Next.js 相談エージェントを作る](https://shibazukelab.com/posts/2026-11-29-mem0-claude-agent-sdk)

## できること

- Next.js（App Router）のセキュリティについて、「デフォルトでやってくれること」と「自分でやる必要があること」を分けて答えます。
- 答えるときは、公式ドキュメントから作った記憶を出典の URL と更新日付きで使います。
- 相談の中で分かったユーザーのプロジェクトの事情（認証方式など）を覚え、次の会話でも使います。

記憶は次の3種類で、それぞれ別々に検索します。

| 記憶の種類 | 作り方 | mem0 での分け方 |
|---|---|---|
| プロジェクトの事情 | 会話中にエージェント（Claude）が保存 | `user_id=me` + `source=conversation` |
| 公式ドキュメント由来の知識 | `ingest` が mem0 の `infer=True` で事実を抽出 | `agent_id=nextjs-docs` |
| 手書きの知識 | `seed` がそのまま保存 | `user_id=me` + `source=seed` |

## 構成

| 部品 | 使っているもの |
|---|---|
| エージェント本体 | Claude Agent SDK + Claude Opus 5.5（`claude-opus-5-5`） |
| 記憶レイヤー | mem0（OSS）2.2.1 |
| mem0 の事実抽出の LLM | Claude Sonnet 5.5（`claude-sonnet-5-5`） |
| mem0 の埋め込みモデル | fastembed（`paraphrase-multilingual-MiniLM-L12-v2`、手元で動く） |
| mem0 の保存先 | Qdrant のローカルモード（`mem0_db/`）と SQLite |

OpenAI は使いません。また `ANTHROPIC_API_KEY` がなくても動きます。その場合、エージェント本体も mem0 の事実抽出も、Claude Agent SDK を通して Claude Code のログインで Claude を呼びます。mem0 のテレメトリは止めてあります（`MEM0_TELEMETRY=False`）。

## 必要なもの

- Python 3.13（動作を確認したバージョン）
- 次のどちらか
  - [Claude Code](https://code.claude.com/docs/en/overview) にログイン済みであること（`claude-agent-sdk` は Claude Code の CLI を同梱しています）
  - 環境変数 `ANTHROPIC_API_KEY` を設定すること

## セットアップ

```bash
git clone https://github.com/shibazuked/mem0-nextjs-security-agent.git
cd mem0-nextjs-security-agent
python -m venv .venv
source .venv/bin/activate
pip install -e .
```

インストールすると `nextjs-sec-agent` コマンドが使えるようになります（`python -m nextjs_security_agent` でも同じです）。コマンドはリポジトリのルートで実行してください。

- 記憶はカレントディレクトリの `mem0_db/` に保存されます。保存先は環境変数 `MEM0_DB_DIR` で変えられます。
- 初回の実行時に、fastembed の埋め込みモデルのダウンロードが入ります。
- 「Failed to load spaCy …」という警告が出ますが、検索のキーワード処理の一部を飛ばすだけで動作には問題ありません。
- Qdrant のローカルモードは、1つの保存先を1つのプロセスからしか開けません。`chat` を動かしている間は、同じ保存先を使うほかのコマンドを実行できません。

## 使い方

```bash
# 1. 手書きの知識を入れる（LLM を呼ばない）
nextjs-sec-agent seed

# 2. Next.js の公式ドキュメントから記憶を作る（LLM を呼ぶ。6ページで十数分かかる）
nextjs-sec-agent ingest --dry-run   # 取得と分割だけ確認する
nextjs-sec-agent ingest --all       # 全ページを取り込む

# 3. エージェントと話す（終了は exit か Ctrl-D）
nextjs-sec-agent chat
```

各サブコマンドのオプションは `nextjs-sec-agent <サブコマンド> --help` で確認できます。

### エージェントの2つのモード

| コマンド | 会話から記憶を作るときに、事実を抜き出すのは |
|---|---|
| `nextjs-sec-agent chat` | エージェント本体の Claude。1文に整えて `add(infer=False)` で保存する |
| `nextjs-sec-agent chat --infer` | mem0 の中の LLM。発言をそのまま `add(infer=True)` に渡す |

### 記憶を見る

```bash
nextjs-sec-agent show                    # 種類ごとに一覧表示
nextjs-sec-agent show --scope docs       # 1種類だけ（conversation / docs / seed）
nextjs-sec-agent show --search "CSRF"    # エージェントと同じ条件で検索し、スコア付きで表示
nextjs-sec-agent show --raw              # mem0 に渡された元の文章（SQLite に残っているもの）
```

### 記憶を消す

```bash
nextjs-sec-agent seed --reset            # 手書きの知識だけを消す（会話から覚えた記憶は残る）
nextjs-sec-agent ingest --reset          # 公式ドキュメント由来の記憶を消す
rm -rf mem0_db                           # すべての記憶を消す
```

### 実験

`experiments/` には、記事で使った検証用のスクリプトがあります。

```bash
python experiments/eval_retrieval.py             # 10問の質問で、引けてほしい記憶が何位に出るかを測る（LLM を呼ばない）
nextjs-sec-agent ingest --all --raw              # 比較用に、節の文章をそのまま infer=False で保存する
python experiments/eval_retrieval.py --raw       # その比較用の記憶で同じ評価をする
nextjs-sec-agent ingest --reset --raw            # 比較用の記憶を消す
python experiments/contradiction.py              # 矛盾・重複する記憶の扱いを、別の保存先で試す（LLM を呼ぶ）
```

`--raw` で作った比較用の記憶は、同じコレクションにあると BM25 の重み（IDF）を通して本番の記憶の検索順位にも影響します。比べ終わったら消してください。

## ディレクトリ構成

```text
.
├── pyproject.toml
├── src/nextjs_security_agent/
│   ├── __main__.py        # コマンドの入口（nextjs-sec-agent）
│   ├── config.py          # mem0 の設定。API キーがなければ LLM を Agent SDK 経由に差し替える
│   ├── scopes.py          # 記憶の持ち主（ID）と種類の定義。検索の件数もここで決める
│   ├── llm_agent_sdk.py   # mem0 の LLM を Claude Agent SDK の query() で呼ぶアダプタ
│   ├── agent.py           # エージェント本体（chat）。mem0 を検索・保存する2つのツールを Claude に渡す
│   ├── ingest_docs.py     # 公式ドキュメントの .md 版を見出しごとに分け、mem0 で事実を抽出して保存（ingest）
│   ├── seed.py            # 手書きの知識 14 件（seed）
│   └── show_memory.py     # 保存されている記憶を見る（show）
└── experiments/
    ├── eval_retrieval.py  # 検索の評価
    └── contradiction.py   # 矛盾・重複の扱いの実験
```

## 注意

- **検証用のサンプルです。** 本番での利用は想定していません。
- **手書きの知識（`seed.py`）には、古い書き方や誤りが含まれています。** たとえば `serverActions.allowedOrigins` は、正しくは `experimental.serverActions.allowedOrigins` です。また Next.js 16 では `middleware` が `proxy` に名前が変わっています。モデルの知識だけで書いた内容と公式ドキュメント由来の記憶を比べるため、あえてそのまま残しています。
- **mem0 の `user_id` などの ID はアクセス制御ではありません。** 複数のユーザーで使う場合は、ID をログイン情報からコードで決めてください。LLM に決めさせてはいけません。
- **`infer=True` で渡した元の文章は、SQLite（`mem0_db/history.db`）にそのまま残ります。**
- **Claude Code のログインで動かす場合は、Claude のプランの利用枠を使います。** Agent SDK で作ったものを他の人に配り、claude.ai のログインで使わせることは、Anthropic が原則として認めていません。手元で試す範囲で使ってください。
- 取り込むドキュメントの内容は Next.js の公式ドキュメント（<https://nextjs.org/docs>）に由来します。このリポジトリにはドキュメントの本文や作った記憶（`mem0_db/`）は含まれません。

## ライセンス

[MIT](LICENSE)
