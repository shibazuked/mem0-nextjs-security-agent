"""mem0 の設定。OpenAI を使わず、Claude とローカルの部品だけで組む。

- Embedder: fastembed（ローカル、多言語モデル）  … API キー不要
- Vector Store: Qdrant（ローカルのディレクトリ）   … API キー不要
- LLM: infer=True のときだけ呼ばれる。ANTHROPIC_API_KEY があれば Anthropic API を直接、
       なければ Claude Agent SDK 経由（Claude Code のログイン）で呼ぶ
"""

import os
from pathlib import Path

from mem0 import Memory  # テレメトリは __init__.py で、mem0 の import より前に止めている

# 記憶の保存先。既定はカレントディレクトリの mem0_db/（MEM0_DB_DIR で変えられる）
DB_DIR = Path(os.environ.get("MEM0_DB_DIR", "mem0_db")).resolve()

# mem0 の事実抽出に使うモデル
EXTRACTION_MODEL = "claude-sonnet-5-5"


def has_api_key() -> bool:
    return bool(os.environ.get("ANTHROPIC_API_KEY"))


def build_memory(db_dir: Path = DB_DIR) -> Memory:
    db_dir.mkdir(parents=True, exist_ok=True)
    config = {
        "embedder": {
            "provider": "fastembed",
            "config": {"model": "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"},
        },
        "vector_store": {
            "provider": "qdrant",
            "config": {
                "path": str(db_dir / "qdrant"),  # デフォルトの /tmp/qdrant だと消える
                "on_disk": True,
                "collection_name": "nextjs_security",
                "embedding_model_dims": 384,
            },
        },
        # キーがなくても初期化は通る。実際に呼ばれるのは add(infer=True) のときだけ
        "llm": {
            "provider": "anthropic",
            "config": {"model": EXTRACTION_MODEL, "max_tokens": 4000},
        },
        "history_db_path": str(db_dir / "history.db"),
    }
    memory = Memory.from_config(config)
    if not has_api_key():
        # キーがなければ、事実の抽出を Claude Agent SDK（Claude Code のログイン）経由にする
        from .llm_agent_sdk import AgentSDKLLM

        memory.llm = AgentSDKLLM(EXTRACTION_MODEL)
    return memory


def close_memory(memory: Memory) -> None:
    """Memory.close() は SQLite しか閉じないので、Qdrant のクライアントも閉じる。"""
    memory.vector_store.client.close()
    memory.close()


def llm_backend() -> str:
    if has_api_key():
        return "Anthropic API（ANTHROPIC_API_KEY）"
    return "Claude Agent SDK（Claude Code のログイン）"
