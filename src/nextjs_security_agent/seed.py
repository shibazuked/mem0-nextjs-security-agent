"""Next.js のセキュリティ対策を、手書きの初期知識として mem0 に入れる。

1件1事実に整えてあるので infer=False（LLM なし・キー不要）で入れる。
内容はモデル（Claude）の知識だけで書いたもので、古い書き方や誤りを含む。
公式ドキュメント由来の記憶と比べるため、あえてそのまま残している。

  nextjs-sec-agent seed          … 投入（投入済みならスキップ）
  nextjs-sec-agent seed --list   … 保存されている記憶を一覧表示
  nextjs-sec-agent seed --reset  … 手書きの知識（seed）だけを消す（会話から覚えた記憶は残す）
"""

import argparse

from mem0 import Memory

from .config import build_memory, close_memory
from .scopes import USER_ID

SEED = [
    ("middleware",
     "Next.js の middleware だけで認証・認可をしてはいけない。CVE-2025-29927 では x-middleware-subrequest ヘッダーで middleware を丸ごと飛ばせた（12.3.5 / 13.5.9 / 14.2.25 / 15.2.3 で修正）。データを読み書きする場所でも認可を確認する"),
    ("server-actions",
     "Server Actions は外部から直接呼べる公開の POST エンドポイントになる。画面に出していないアクションでも、アクションの中で認証・認可と入力値の検証（zod など）を行う"),
    ("server-actions",
     "Server Actions の CSRF 対策として、Next.js は Origin ヘッダーと Host ヘッダーを比べる。リバースプロキシ越しなどで別ドメインから呼ぶ場合は serverActions.allowedOrigins で明示的に許可する"),
    ("route-handlers",
     "Route Handlers（app/**/route.ts）は Server Actions の Origin チェックの対象外。Route Handler ごとに認証・認可と CSRF 対策を自分で実装する"),
    ("env",
     "NEXT_PUBLIC_ を付けた環境変数はビルド時にクライアントの JavaScript に埋め込まれ、誰でも読める。API キーやシークレットに NEXT_PUBLIC_ を付けてはいけない"),
    ("data-exposure",
     "Server Component から Client Component に props で渡したデータは、シリアライズされてブラウザに届く。DB のレコードをそのまま渡さず、必要な項目だけの DTO に詰め替える"),
    ("data-exposure",
     "サーバー専用のモジュール（DB アクセスやシークレットを扱うコード）の先頭で import 'server-only' を書くと、Client Component から import したときにビルドエラーにできる"),
    ("data-exposure",
     "React の taint API（experimental_taintObjectReference / experimental_taintUniqueValue）を使うと、指定したオブジェクトや値が Client Component に渡されたときにエラーにできる。next.config の experimental.taint を有効にする必要がある"),
    ("headers",
     "CSP は middleware でリクエストごとに nonce を生成してヘッダーに付けるのが Next.js の推奨パターン。nonce を使うとページは動的レンダリングになる"),
    ("headers",
     "next.config の headers() でセキュリティヘッダーを付ける: Strict-Transport-Security、X-Content-Type-Options: nosniff、Referrer-Policy、frame-ancestors（または X-Frame-Options）"),
    ("xss",
     "dangerouslySetInnerHTML にユーザー入力を渡すと XSS になる。どうしても HTML を描画する場合は DOMPurify などでサニタイズする"),
    ("image",
     "next/image の images.remotePatterns はワイルドカードで広く許可せず、使う画像ホストとパスだけに絞る。広く許すと画像最適化エンドポイントを他人に使われる"),
    ("dependencies",
     "CVE-2025-55182（React2Shell）は React Server Components の Flight プロトコルの処理の不備で、認証なしでリモートコード実行ができた。App Router を使う Next.js 15 / 16 系が影響を受けるので、修正版へ更新する"),
    ("dependencies",
     "Next.js はセキュリティ修正をパッチバージョンで出す。npm audit や Dependabot で依存関係を監視し、セキュリティアドバイザリが出たら早めに更新する"),
]


def run(memory: Memory, args: argparse.Namespace) -> None:
    filters = {"user_id": USER_ID}

    if args.reset:
        # delete_all(user_id=...) だと会話の記憶まで消えるので、seed だけを1件ずつ消す
        items = memory.get_all(filters={**filters, "source": "seed"}, top_k=200)["results"]
        for m in items:
            memory.delete(m["id"])
        print(f"手書きの知識を {len(items)} 件消しました")
        return

    if args.list:
        items = memory.get_all(filters=filters, top_k=200)["results"]
        for m in items:
            meta = m.get("metadata") or {}
            print(f"- [{meta.get('source', '?')}/{meta.get('category', '-')}] {m['memory']}")
        print(f"合計 {len(items)} 件")
        return

    existing = memory.get_all(filters={**filters, "source": "seed"}, top_k=200)["results"]
    if existing:
        print(f"投入済みです（{len(existing)} 件）。入れ直すなら --reset してから実行してください")
        return

    for category, text in SEED:
        memory.add(text, user_id=USER_ID, infer=False, metadata={"source": "seed", "category": category})
    print(f"{len(SEED)} 件を投入しました")


def main(argv: list[str] | None = None, prog: str | None = None) -> None:
    parser = argparse.ArgumentParser(prog=prog, description="手書きの知識を mem0 に入れる")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--list", action="store_true", help="保存されている記憶を一覧表示する")
    group.add_argument("--reset", action="store_true", help="手書きの知識だけを消す")
    args = parser.parse_args(argv)

    memory = build_memory()
    try:
        run(memory, args)
    finally:
        close_memory(memory)


if __name__ == "__main__":
    main()
