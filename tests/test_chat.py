"""Сценарии проходят через LangGraph и MCP с временной базой."""
import time

import pytest

from coffee_ai.mcp import client
from coffee_ai.agents import language
from . import rules
from coffee_ai.chat import build, send
from coffee_ai.seed import seed
from coffee_ai.storage.database import database
from coffee_ai.storage.orders import history


@pytest.fixture
def chat(tmp_path, monkeypatch):
    monkeypatch.setattr(language, "route", rules.route)
    monkeypatch.setattr(language, "filters", rules.filters)
    monkeypatch.setattr(language, "parse_order", rules.parse_order)
    monkeypatch.delenv("MCP_URL", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("WEATHER", "0")
    monkeypatch.setenv("COFFEE_FILE", str(tmp_path / "test.db"))
    seed()
    seed()
    graph = build()

    def ask(text, user="new", thread="one"):
        return send(graph, user, thread, text)
    return ask


def test_winter(chat):
    result = chat("Хочу что-то зимнее и несладкое до 200 рублей")
    assert result["suggested"]["product"] == "капучино"
    assert "латте" not in result["reply"]
    assert "какао" not in result["reply"]
    assert not result.get("cart")
    assert not history("new")["cart"]


def test_edit(chat):
    chat("Посоветуй зимний напиток")
    first = chat("большой, на овсяном")
    second = chat("ещё один такой же")
    assert first["bill"]["total"] == 320
    assert second["bill"]["total"] == 640
    assert second["version"] == 2
    assert second["token"] != first["token"]
    assert not history("new")["cart"]
    chat("да")
    assert history("new")["cart"] == second["cart"]


def test_repeat(chat):
    chat("латте", "anna")
    result = chat("Повтори прошлый заказ", "anna", "two")
    assert result["bill"]["total"] == 260
    assert len(result["messages"]) == 2


def test_milk(chat):
    result = chat("латте на кокосовом")
    assert result["bill"]["total"] == 260
    assert result["cart"][0]["milk"] == "кокосовое"
    assert chat("на обычном")["bill"]["total"] == 220
    chat("да")
    assert history("new")["cart"][0]["milk"] == "обычное"


def test_cancel(chat):
    chat("латте и брауни")
    chat("с сиропом")
    assert not chat("отмена")["cart"]
    chat("да")
    assert not history("new")["cart"]
    assert chat("брауни")["bill"]["total"] == 150


def test_confirm(chat):
    result = chat("капучино")
    chat("подтверждаю")
    chat("да")
    same = client.call("place", user="new", cart=result["cart"],
                       token=result["token"], expected=result["bill"])
    assert same["number"] == 2
    assert "№2 — принят" in chat("статус")["reply"]
    assert "не найден" in chat("статус 2", "anna")["reply"]
    with database(True) as query:
        assert query("SELECT COUNT(*) FROM orders").fetchone()[0] == 2
        query("UPDATE orders SET created=0")
    assert "выдан" in chat("статус")["reply"]


def test_unlimited_stock(chat):
    for thread in ("first", "second"):
        assert chat("два брауни", thread=thread)["bill"]["total"] == 300
        chat("да", thread=thread)
        assert history("new")["cart"][0]["count"] == 2
    with database() as query:
        assert query("SELECT COUNT(*) FROM orders WHERE owner='new'").fetchone()[0] == 2


def test_migrate_inventory(chat):
    with database(True) as query:
        query("CREATE TABLE inventory (shop integer, ingredient text, qty integer)")
        query("INSERT INTO inventory VALUES (1, 'брауни', 0)")
    seed()
    with database() as query:
        assert not query("SELECT name FROM sqlite_master WHERE name='inventory'").fetchone()
    assert history("anna")["cart"][0]["product"] == "латте"
    assert chat("брауни")["bill"]["total"] == 150


def test_price_change(chat):
    chat("латте")
    with database(True) as query:
        query("UPDATE products SET price=300 WHERE name='латте'")
    assert "изменились" in chat("да")["reply"]
    assert not history("new")["cart"]


def test_weather_failure(chat, monkeypatch):
    async def unavailable():
        raise TimeoutError
    monkeypatch.setenv("WEATHER", "1")
    monkeypatch.setattr(client, "forecast", unavailable)
    assert chat("меню")["suggested"]


def test_routes(chat):
    cases = {"меню": "ask_barista", "подбери кофе": "ask_barista",
             "что-то мягкое": "ask_barista", "латте": "ask_cashier",
             "повтори": "ask_cashier", "статус": "ask_cashier"}
    start = time.perf_counter()
    calls = 0
    for text, expected in cases.items():
        state = chat(text, thread=text)
        request, response = state["log"]
        assert request["receiver"] == expected
        assert request["conversation_id"] == response["conversation_id"]
        assert response["performative"] != "failure"
        calls += state["calls"]
    print("Среднее время", (time.perf_counter()-start)/len(cases), "LLM", calls/len(cases))
