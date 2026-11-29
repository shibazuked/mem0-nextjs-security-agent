"""実験: mem0 2.2 は矛盾する記憶・重複する記憶をどう扱うか。

本番の mem0_db とは別の保存先（mem0_db_experiment）を使い、毎回まっさらな状態から試す。
infer=True の add で mem0 の LLM を呼ぶ。

  python experiments/contradiction.py
"""

import shutil
from pathlib import Path

# パッケージを先に import する（パッケージの __init__ で、mem0 の import より前にテレメトリを止めている）
from nextjs_security_agent.config import build_memory, close_memory

from mem0 import Memory  # noqa: E402,I001

DB = Path("mem0_db_experiment").resolve()
USER = "test"
FILTERS = {"user_id": USER}


def add(memory: Memory, text: str, infer: bool) -> None:
    res = memory.add(text, user_id=USER, infer=infer)
    print(f"\nadd(infer={infer}): {text}")
    for r in res["results"]:
        print(f"   {r['event']}: {r['memory']}")
    if not res["results"]:
        print("   （追加なし）")


def dump(memory: Memory, title: str) -> None:
    items = memory.get_all(filters=FILTERS, top_k=100)["results"]
    print(f"\n--- {title}: {len(items)} 件")
    for m in sorted(items, key=lambda m: m["created_at"]):
        print(f"   {m['created_at'][:19]}  {m['memory']}")


def main() -> None:
    shutil.rmtree(DB, ignore_errors=True)
    memory = build_memory(DB)
    try:
        print("=== 1. 矛盾する情報（infer=True）")
        add(memory, "うちのアプリの認証は next-auth を使っています", infer=True)
        add(memory, "認証は next-auth から Clerk に移行しました。next-auth はもう使っていません", infer=True)
        dump(memory, "矛盾の実験後")
        print("\n検索「認証に何を使っている？」")
        for h in memory.search("認証に何を使っている？", filters=FILTERS, top_k=5)["results"]:
            print(f"   {h['score']:.3f} {h['memory']}")

        print("\n=== 2. 同じ発言をもう一度（infer=True）")
        add(memory, "うちのアプリの認証は next-auth を使っています", infer=True)
        dump(memory, "重複の実験後（infer=True）")

        print("\n=== 3. 同じ文を2回（infer=False）")
        add(memory, "CSP は proxy.ts で設定している", infer=False)
        add(memory, "CSP は proxy.ts で設定している", infer=False)
        dump(memory, "重複の実験後（infer=False）")
    finally:
        close_memory(memory)


if __name__ == "__main__":
    main()
