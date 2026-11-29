"""コマンドラインの入口。

  nextjs-sec-agent seed   [--list | --reset]
  nextjs-sec-agent ingest [--dry-run | --all | --list | --raw | --reset]
  nextjs-sec-agent chat   [--infer]
  nextjs-sec-agent show   [--scope … | --search … | --raw]

各サブコマンドのオプションは `nextjs-sec-agent <サブコマンド> --help` で確認できる。
"""

import importlib
import sys

COMMANDS = {
    "seed": ("seed", "手書きの知識を mem0 に入れる"),
    "ingest": ("ingest_docs", "Next.js 公式ドキュメントから記憶を作る"),
    "chat": ("agent", "エージェントと話す"),
    "show": ("show_memory", "保存されている記憶を見る"),
}


def usage() -> str:
    lines = ["使い方: nextjs-sec-agent <サブコマンド> [オプション]", "", "サブコマンド:"]
    lines += [f"  {name:<7} {desc}" for name, (_, desc) in COMMANDS.items()]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> None:
    argv = sys.argv[1:] if argv is None else argv
    if not argv or argv[0] in ("-h", "--help"):
        print(usage())
        return
    if argv[0] not in COMMANDS:
        sys.exit(f"不明なサブコマンドです: {argv[0]}\n\n{usage()}")
    module_name, _ = COMMANDS[argv[0]]
    # 使うサブコマンドのモジュールだけを読み込む（mem0 や Agent SDK の読み込みは重いため）
    module = importlib.import_module(f"nextjs_security_agent.{module_name}")
    module.main(argv[1:], prog=f"nextjs-sec-agent {argv[0]}")


if __name__ == "__main__":
    main()
