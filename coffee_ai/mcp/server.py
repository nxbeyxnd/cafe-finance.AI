"""Инструменты кофейни. В Compose сервер доступен только внутри сети проекта."""
import os

from mcp.server.fastmcp import FastMCP
from starlette.responses import PlainTextResponse

from ..models import Item
from ..storage.database import database
from ..storage.orders import calculate, checkout, history

server = FastMCP("Coffee Shop", host=os.getenv("MCP_HOST", "127.0.0.1"),
                 stateless_http=True, json_response=True)


@server.custom_route("/health", methods=["GET"])
async def health(request):
    return PlainTextResponse("ok")


@server.tool()
def menu() -> dict:
    """Вернуть все позиции из таблицы products."""
    options = []
    with database() as query:
        rows = query("SELECT name, price, kind, taste, season FROM products")
        for name, price, kind, flavor, period in rows.fetchall():
            item = Item(product=name)
            options.append(dict(item=item.model_dump(), kind = kind, taste = flavor, season = period, price = price))
    return {"options": options}


@server.tool()
def quote(cart: list[Item], shop: int = 1) -> dict:
    """Проверить состав и стоимость корзины."""
    with database() as query:
        return calculate(query, cart)


@server.tool()
def profile(user: str, number: int = 0) -> dict:
    """Получить предпочтения и последний или указанный заказ."""
    return history(user, number)


@server.tool()
def remember(user: str, milk: str) -> dict:
    """Запомнить явно выбранное клиентом молоко."""
    if milk not in ("обычное", "овсяное", "кокосовое"):
        return {"error": "Неизвестное молоко."}
    with database(write=True) as query:
        query("INSERT INTO users VALUES (?) ON CONFLICT DO NOTHING", user)
        query("INSERT INTO user_preferences VALUES (?,?) ON CONFLICT(owner) "
              "DO UPDATE SET milk=excluded.milk", user, milk)
    return {"milk": milk}


@server.tool()
def place(user: str, cart: list[Item], token: str, expected: dict, shop: int = 1) -> dict:
    """Оформить подтверждённую корзину."""
    return checkout(user, cart, shop, token, expected)
