"""保存されている記憶を見る。

  nextjs-sec-agent show                    … 全部の記憶を、種類ごとに一覧表示
  nextjs-sec-agent show --scope docs       … 1種類だけ（conversation / docs / seed）
  nextjs-sec-agent show --search "CSRF"    … エージェントと同じように検索して、スコア付きで表示
  nextjs-sec-agent show --raw              … mem0 に渡された元の文章（SQLite の messages テーブル）
"""

import argparse
import sqlite3

from .config import DB_DIR, build_memory, close_memory
from .scopes import SCOPES


def show_raw() -> None:
    path = DB_DIR / "history.db"
    if not path.exists():
        print(f"{path} がありません")
        return
    con = sqlite3.connect(path)
    try:
        rows = con.execute(
            "select created_at, session_scope, role, content from messages order by created_at"
        ).fetchall()
    finally:
        con.close()
    for created_at, scope, role, content in rows:
        print(f"--- {created_at}  {scope}  {role}\n{content[:300]}{' …' if len(content) > 300 else ''}\n")
    print(f"合計 {len(rows)} 件（mem0 は同じスコープの直近のメッセージだけを残す）")


def main(argv: list[str] | None = None, prog: str | None = None) -> None:
    parser = argparse.ArgumentParser(prog=prog, description="保存されている記憶を見る")
    parser.add_argument("--scope", choices=SCOPES, help="1種類だけ表示する")
    parser.add_argument("--search", help="この文で検索し、スコア付きで表示する")
    parser.add_argument("--top-k", type=int, default=5, help="--search で表示する件数（既定: 5）")
    parser.add_argument("--raw", action="store_true", help="mem0 に渡された元の文章を表示する")
    args = parser.parse_args(argv)

    if args.raw:
        show_raw()
        return

    memory = build_memory()
    try:
        for key, scope in SCOPES.items():
            if args.scope and key != args.scope:
                continue
            if args.search:
                items = memory.search(args.search, filters=scope.filters, top_k=args.top_k)["results"]
            else:
                items = memory.get_all(filters=scope.filters, top_k=1000)["results"]
            print(f"\n=== {scope.label}（{len(items)} 件） filters={scope.filters}")
            for m in items:
                score = f"{m['score']:.3f} " if "score" in m else ""
                meta = m.get("metadata") or {}
                where = meta.get("heading") or meta.get("category") or ""
                print(f"- {score}{m['memory']}" + (f"  〈{where}〉" if where else ""))
    finally:
        close_memory(memory)


if __name__ == "__main__":
    main()
