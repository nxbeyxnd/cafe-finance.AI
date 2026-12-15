"""Проверка того же HTTP-транспорта, который используется в Compose."""
import socket
import threading
import time

import httpx
import uvicorn

from coffee_ai.mcp.client import call
from coffee_ai.mcp.server import server
from coffee_ai.seed import seed


def test_mcp_http(tmp_path, monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("COFFEE_FILE", str(tmp_path / "menu.db"))
    seed()
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        url = f"http://127.0.0.1:{sock.getsockname()[1]}"
        monkeypatch.setenv("MCP_URL", url + "/mcp")
        config = uvicorn.Config(server.streamable_http_app(), log_level="error")
        http = uvicorn.Server(config)
        thread = threading.Thread(target=http.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        try:
            for _ in range(100):
                if http.started:
                    break
                time.sleep(0.05)
            assert httpx.get(url + "/health").status_code == 200
            assert call("menu", budget=200)["options"]
            assert call("quote", cart=[{"product": "латте"}])["total"] == 220
        finally:
            http.should_exit = True
            thread.join(timeout=5)
