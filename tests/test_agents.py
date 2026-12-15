"""Проверка вызовов ChatOpenAI с локальной имитацией ответов API."""
import json

import httpx
import pytest
from openai import _base_client

from coffee_ai.__main__ import main
from coffee_ai.chat import build, send
from coffee_ai.seed import seed


def test_missing_key(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with pytest.raises(SystemExit, match="OPENAI_API_KEY"):
        main()


def test_agent_calls(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-only")
    monkeypatch.setenv("OPENAI_BASE_URL", "https://test.invalid/v1")
    monkeypatch.setenv("OPENAI_MODEL", "gpt-4o-mini")
    monkeypatch.setenv("COFFEE_FILE", str(tmp_path / "orders.db"))
    monkeypatch.setenv("WEATHER", "0")
    monkeypatch.delenv("MCP_URL", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    seed()
    replies = iter([
        ("ask_barista", {}), ("Filters", {"taste": "мягкий"}),
        ("ask_cashier", {}), ("Order", {"action": "cart", "cart": [{"product": "латте"}]}),
    ])

    def respond(client, request, **kwargs):
        payload = json.loads(request.content)
        name, args = next(replies)
        assert name in [tool["function"]["name"] for tool in payload["tools"]]
        tool = {"id": "call_1", "type": "function",
                "function": {"name": name, "arguments": json.dumps(args)}}
        message = {"role": "assistant", "content": None, "tool_calls": [tool]}
        return transport.Response(200, request=request, json={
            "id": "chatcmpl-test", "model": "gpt-4o-mini", "created": 1,
            "object": "chat.completion",
            "choices": [{"index": 0, "message": message, "finish_reason": "tool_calls"}]})

    transport = getattr(_base_client, "httpx2", httpx)
    monkeypatch.setattr(transport.Client, "send", respond)
    graph = build()
    advice = send(graph, "new", "test", "подбери кофе")
    assert advice["calls"] == 2 and "recommend" in advice["steps"]
    order = send(graph, "new", "test", "латте")
    assert order["calls"] == 2 and "quote" in order["steps"]
    done = send(graph, "new", "test", "да")
    assert done["calls"] == 0 and "place_order" in done["steps"]
    assert "принят" in done["reply"]
