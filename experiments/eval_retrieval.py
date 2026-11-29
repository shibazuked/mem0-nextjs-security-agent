"""検索の評価: 質問ごとに「引けてほしい記憶」が何位に出るかを測る。LLM は呼ばない。

  python experiments/eval_retrieval.py          … infer=True で作った記憶（agent_id=nextjs-docs）
  python experiments/eval_retrieval.py --raw    … 比較用: 節をそのまま保存したもの（agent_id=nextjs-docs-raw）

expect は、その記憶の本文に含まれる文字列（どれか1つでも含めば当たり）。
日本語の記憶と英語の節の両方を判定できるように、日英の言い回しを並べている。
"""

import argparse

from nextjs_security_agent.config import build_memory, close_memory
from nextjs_security_agent.scopes import DOCS_AGENT_ID, DOCS_RAW_AGENT_ID

CASES = [
    ("Server Actions で Next.js がデフォルトでやってくれることは？", ["クロージャ", "closure", "Closure"]),
    ("Server Actions の CSRF 対策は自分で書く必要がある？", ["Origin"]),
    ("環境変数はクライアントに漏れる？", ["サーバー上でのみ", "only available on the server", "only available in the Node.js"]),
    ("リバースプロキシの後ろで Server Actions を使うときの設定は？", ["allowedOrigins"]),
    ("レイアウトで認証チェックしてもいい？", ["Layout", "レイアウト", "layout"]),
    ("CSP は Next.js が自動で設定してくれる？", ["nonce"]),
    ("x-powered-by ヘッダーは消した方がいい？", ["x-powered-by", "poweredByHeader"]),
    ("Proxy だけで認可しても大丈夫？", ["楽観的", "Optimistic", "optimistic"]),
    ("使っていない Server Action も外から呼べる？", ["除去", "削除", "Dead code", "dead code", "unused"]),
    ("Server Action の戻り値で気をつけることは？", ["戻り値", "return value", "Return value"]),
]
MAX_RANK = 30
KS = (5, 10, 20)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--raw", action="store_true")
    args = parser.parse_args()
    agent_id = DOCS_RAW_AGENT_ID if args.raw else DOCS_AGENT_ID

    memory = build_memory()
    try:
        total = memory.get_all(filters={"agent_id": agent_id}, top_k=1000)["results"]
        print(f"agent_id={agent_id}: {len(total)} 件\n")
        ranks, chars = [], {k: [] for k in KS}
        for question, expect in CASES:
            hits = memory.search(question, filters={"agent_id": agent_id}, top_k=MAX_RANK)["results"]
            rank = next((i + 1 for i, h in enumerate(hits) if any(e in h["memory"] for e in expect)), None)
            ranks.append(rank)
            for k in KS:
                chars[k].append(sum(len(h["memory"]) for h in hits[:k]))
            hit = hits[rank - 1]["memory"][:50].replace("\n", " ") if rank else "-"
            print(f"{str(rank or f'>{MAX_RANK}'):>4} 位  {question}\n        {hit}")
        print()
        for k in KS:
            n = sum(1 for r in ranks if r and r <= k)
            avg = sum(chars[k]) // len(CASES)
            print(f"top_k={k:>2}: {n}/{len(CASES)} 問で引けた  Claude に渡す量は1回あたり平均 {avg:,} 文字")
    finally:
        close_memory(memory)


if __name__ == "__main__":
    main()
