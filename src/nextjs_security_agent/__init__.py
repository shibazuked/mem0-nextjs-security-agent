"""mem0 を記憶レイヤーにした Next.js セキュリティ相談エージェント（Claude Agent SDK）。"""

import os

# mem0 はテレメトリ（PostHog）を初期設定で送り、設定を import 時に読む。
# パッケージのどのモジュールより先にここが実行されるので、ここで止めておく。
os.environ.setdefault("MEM0_TELEMETRY", "False")

__version__ = "0.1.0"
