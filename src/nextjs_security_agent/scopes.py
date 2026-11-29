"""記憶の持ち主（ID）と種類の定義。

ID と種類はコードで決め、エージェント（LLM）には決めさせない。
mem0 の ID はアクセス制御ではなく、ただの絞り込み条件のため。
"""

from dataclasses import dataclass
from typing import Any

USER_ID = "me"  # 誰の記憶か（search / add で必須）
DOCS_AGENT_ID = "nextjs-docs"  # ドキュメント由来の知識は agent_id で持つ（user_id は付けない）
DOCS_RAW_AGENT_ID = "nextjs-docs-raw"  # 比較用: 節をそのまま保存したもの（infer=False）


@dataclass(frozen=True)
class Scope:
    label: str  # 検索結果や一覧に付ける見出し
    filters: dict[str, Any]  # mem0.search / get_all に渡す絞り込み条件
    top_k: int  # エージェントの検索で返す件数


# 記憶の種類ごとに分けて検索する。
# 1回の検索で混ぜると、件数の多い一般知識に件数の少ないプロジェクトの記憶が押し出される。
# ドキュメント由来の記憶は 200 件以上あり似た記憶も多いので多めに返す
# （experiments/eval_retrieval.py で top_k=5 だと 10 問中 8 問、20 だと 10 問すべてで引けた）
SCOPES: dict[str, Scope] = {
    "conversation": Scope(
        "このユーザーのプロジェクトについての記憶",
        {"user_id": USER_ID, "source": "conversation"},
        5,
    ),
    "docs": Scope("Next.js 公式ドキュメント由来の知識", {"agent_id": DOCS_AGENT_ID}, 20),
    "seed": Scope(
        "Next.js のセキュリティ知識（手書き）",
        {"user_id": USER_ID, "source": "seed"},
        5,
    ),
}
