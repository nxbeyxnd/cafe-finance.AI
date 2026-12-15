"""Запуск чата командой python -m coffee_ai."""
import os

from .agents.orchestrator import build
from .seed import seed
from .ui import interface


def main():
    if not os.getenv("OPENAI_API_KEY", "").strip():
        raise SystemExit("Задайте OPENAI_API_KEY в .env и перезапустите приложение.")
    if not os.getenv("MCP_URL"):
        seed()
    print("Графы LangGraph готовы: оркестратор, бариста, кассир.")
    print("Модель:", os.getenv("OPENAI_MODEL", "gpt-4o-mini"))
    url = os.getenv("REDIS_URL")
    if url:
        from langgraph.checkpoint.redis import RedisSaver
        with RedisSaver.from_conn_string(url) as memory:
            memory.setup()
            interface(build(memory)).launch()
    else:
        interface(build()).launch()


if __name__ == "__main__":
    main()
