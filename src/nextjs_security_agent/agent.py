"""mem0 を記憶レイヤーにした「Next.js セキュリティ相談エージェント」。

  nextjs-sec-agent chat           … エージェントの Claude が事実を1文に整えて保存（mem0 は infer=False）
  nextjs-sec-agent chat --infer   … 発言をそのまま渡し、mem0 内の LLM が事実を抽出（mem0 は infer=True）
                                    mem0 の LLM は ANTHROPIC_API_KEY があれば API、なければ Agent SDK 経由

終了は exit か Ctrl-D。
"""

import argparse
import asyncio
import json
from typing import Any

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    ClaudeSDKClient,
    ResultMessage,
    SdkMcpTool,
    TextBlock,
    ToolUseBlock,
    create_sdk_mcp_server,
    tool,
)
from mem0 import Memory

from .config import build_memory, close_memory, llm_backend
from .scopes import SCOPES, USER_ID

MODEL = "claude-opus-5-5"
SERVER = "memory"

SYSTEM_PROMPT = """\
あなたは Next.js（App Router）のセキュリティに詳しい相談相手です。

- 回答する前に、必ず search_security_memory で関連する記憶を検索してください。
- 検索結果のうち、ユーザーのプロジェクトに関する記憶があれば、それを踏まえて具体的に答えてください。
- 記憶どうしが食い違う場合は、日付の新しいものを優先し、食い違っていることをユーザーに伝えてください。
- ユーザーのプロジェクトについて新しい事実が分かったら、save_security_memory で保存してください。
- 記憶にないことは、一般的な知識として答えてよいですが、記憶から得たことと区別してください。
"""


def text_result(text: str) -> dict[str, Any]:
    return {"content": [{"type": "text", "text": text}]}


def format_hit(hit: dict[str, Any]) -> str:
    """検索結果1件を、作成日時と（あれば）出典付きの1行にする。"""
    meta = hit.get("metadata") or {}
    src = f" 出典: {meta['url']}（{meta.get('last_updated', '')}更新）" if meta.get("url") else ""
    return f"- ({hit.get('created_at', '')}) {hit['memory']}{src}"


def build_tools(memory: Memory, infer: bool) -> list[SdkMcpTool]:
    """エージェントに渡す2つのツール（検索・保存）を作る。

    ID と記憶の種類はここで固定する。Claude が渡せるのは検索文と保存する内容だけ。
    """

    @tool(
        "search_security_memory",
        "Next.js のセキュリティ対策の知識と、このユーザーのプロジェクトについて覚えていることを検索する。"
        "回答の前に必ず呼ぶ。query には調べたい内容を短い文で書く。",
        {"query": str},
    )
    async def search_security_memory(args: dict[str, Any]) -> dict[str, Any]:
        sections = []
        for scope in SCOPES.values():
            res = await asyncio.to_thread(memory.search, args["query"], filters=scope.filters, top_k=scope.top_k)
            hits = res["results"]
            print(f"  [mem0.search {scope.filters}] {args['query']!r} → {len(hits)} 件")
            for h in hits[:5]:  # 画面には上位5件だけ出す（Claude には全件渡す）
                print(f"     {h['score']:.3f} {h['memory'][:60]}")
            body = "\n".join(format_hit(h) for h in hits) or "- なし"
            sections.append(f"## {scope.label}\n{body}")
        return text_result("\n\n".join(sections))

    @tool(
        "save_security_memory",
        "ユーザーのプロジェクトについて、次回以降も役に立つ事実を1件保存する"
        "（使っている技術、認証方式、設定、決めたこと、残っている課題など）。"
        "fact は主語を含む1文で、それだけ読んで意味が通るように書く。事実が複数あるなら、1件ずつ複数回呼ぶ。"
        "一般的な Next.js の知識や、その場限りの雑談は保存しない。",
        {"fact": str},
    )
    async def save_fact(args: dict[str, Any]) -> dict[str, Any]:
        """既定のモード: Claude が整えた1文をそのまま保存する（mem0 の LLM は呼ばない）。"""
        await asyncio.to_thread(
            memory.add, args["fact"], user_id=USER_ID, infer=False, metadata={"source": "conversation"}
        )
        print(f"  [mem0.add infer=False] + {args['fact']}")
        return text_result("保存しました。")

    @tool(
        "save_security_memory",
        "ユーザーのプロジェクトについて、次回以降も役に立つ事実を保存する"
        "（使っている技術、認証方式、設定、決めたこと、残っている課題など）。"
        "一般的な Next.js の知識や、その場限りの雑談は保存しない。",
        {"text": str},
    )
    async def save_raw(args: dict[str, Any]) -> dict[str, Any]:
        """--infer のモード: 発言をそのまま渡し、mem0 の LLM に事実を抽出させる。"""
        res = await asyncio.to_thread(
            memory.add,
            [{"role": "user", "content": args["text"]}],
            user_id=USER_ID,
            infer=True,
            metadata={"source": "conversation"},
        )
        saved = [r["memory"] for r in res["results"]]
        print(f"  [mem0.add infer=True] {len(saved)} 件抽出")
        for s in saved:
            print(f"     + {s}")
        if not saved:
            return text_result("保存する事実はありませんでした。")
        return text_result("保存しました:\n" + "\n".join(f"- {s}" for s in saved))

    return [search_security_memory, save_raw if infer else save_fact]


def build_options(memory: Memory, infer: bool) -> ClaudeAgentOptions:
    server = create_sdk_mcp_server(name=SERVER, tools=build_tools(memory, infer))
    return ClaudeAgentOptions(
        model=MODEL,
        system_prompt=SYSTEM_PROMPT,
        mcp_servers={SERVER: server},
        tools=[],  # Bash や Read などの組み込みツールは渡さない（最小権限）
        allowed_tools=[f"mcp__{SERVER}__search_security_memory", f"mcp__{SERVER}__save_security_memory"],
        setting_sources=[],  # ~/.claude の設定や CLAUDE.md を読ませない
        max_turns=10,
    )


async def chat(memory: Memory, infer: bool) -> None:
    async with ClaudeSDKClient(options=build_options(memory, infer)) as client:
        while True:
            try:
                prompt = input("you> ").strip()
            except EOFError:
                break
            if prompt in ("exit", "quit"):
                break
            if not prompt:
                continue

            await client.query(prompt)
            async for msg in client.receive_response():
                if isinstance(msg, AssistantMessage):
                    for block in msg.content:
                        if isinstance(block, TextBlock):
                            print(f"\nclaude> {block.text}\n")
                        elif isinstance(block, ToolUseBlock):
                            print(f"  [tool] {block.name} {json.dumps(block.input, ensure_ascii=False)}")
                elif isinstance(msg, ResultMessage):
                    cost = f"${msg.total_cost_usd:.4f}" if msg.total_cost_usd else "-"
                    print(f"  (turns={msg.num_turns}, cost={cost})\n")


def main(argv: list[str] | None = None, prog: str | None = None) -> None:
    parser = argparse.ArgumentParser(prog=prog, description="Next.js セキュリティ相談エージェントと話す")
    parser.add_argument("--infer", action="store_true", help="会話からの事実の抽出を mem0 の LLM に任せる")
    args = parser.parse_args(argv)

    mode = f"mem0 が抽出 / infer=True / {llm_backend()}" if args.infer else "エージェントの Claude が抽出 / infer=False"
    print("mem0 を初期化中…（初回はモデルのダウンロードで数分かかります）")
    memory = build_memory()
    print(f"モード: {mode}\n")
    try:
        asyncio.run(chat(memory, args.infer))
    finally:
        close_memory(memory)


if __name__ == "__main__":
    main()
