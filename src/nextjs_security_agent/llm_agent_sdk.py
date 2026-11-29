"""mem0 の LLM を Claude Agent SDK 経由で呼ぶアダプタ。

mem0 が LLM を使うのは generate_response(messages, response_format=...) だけで、
戻り値として文字列（事実抽出では JSON）を期待している。
これを Agent SDK の query() で実装すると、API キーなしで Claude Code のログインのまま
mem0 の infer=True（事実の抽出）が使える。
"""

import asyncio

from claude_agent_sdk import AssistantMessage, ClaudeAgentOptions, ResultMessage, TextBlock, query

JSON_ONLY = "\n\nRespond with a single JSON object only. Do not add any other text or code fences."


class AgentSDKLLM:
    def __init__(self, model: str):
        self.model = model

    def generate_response(self, messages, response_format=None, tools=None, tool_choice="auto", **kwargs) -> str:
        system = "\n\n".join(m["content"] for m in messages if m["role"] == "system")
        prompt = "\n\n".join(m["content"] for m in messages if m["role"] != "system")
        if response_format and response_format.get("type") == "json_object":
            system += JSON_ONLY
        # mem0 は同期で呼ぶ。agent.py からはツールの中で asyncio.to_thread 経由で呼ばれるので、
        # このスレッドにはイベントループがなく、asyncio.run で回せる
        return asyncio.run(self._run(system, prompt))

    async def _run(self, system: str, prompt: str) -> str:
        options = ClaudeAgentOptions(
            model=self.model,
            system_prompt=system,  # Claude Code のシステムプロンプトを mem0 の抽出プロンプトで置き換える
            tools=[],              # ツールは使わせない（文章を返すだけ）
            setting_sources=[],    # ~/.claude の設定や CLAUDE.md を読ませない
            max_turns=1,
        )
        texts = []
        async for msg in query(prompt=prompt, options=options):
            if isinstance(msg, AssistantMessage):
                texts += [b.text for b in msg.content if isinstance(b, TextBlock)]
            elif isinstance(msg, ResultMessage) and msg.is_error:
                raise RuntimeError(f"Agent SDK の呼び出しに失敗しました: {msg.result}")
        return "".join(texts)
