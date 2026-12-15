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
def menu(taste: str = "", budget: int = 10000, season: str = "",
         shop: int = 1, milk: str = "", large: bool = False) -> dict:
    """Подобрать доступные позиции по вкусу, сезону и цене."""
    options = []
    with database() as query:
        rows = query(
            "SELECT name,kind,taste,season FROM products WHERE price<=? "
            "AND (' ' || taste || ' ') LIKE ? AND (?='' OR season=?) ORDER BY price DESC",
            budget, f"% {taste} %" if taste else "%", season, season)
        for name, kind, flavor, period in rows.fetchall():
            item = Item(product=name, milk=milk, large=large)
            bill = calculate(query, [item], shop)
            if "error" in bill or bill["total"] > budget:
                continue
            pair = query("SELECT dessert FROM product_pairings WHERE drink=?", name).fetchone()
            dessert = ""
            if pair:
                combo = calculate(query, [item, Item(product=pair[0])], shop)
                if combo.get("total", budget + 1) <= budget:
                    dessert = pair[0]
            options.append(dict(item=item.model_dump(), kind=kind, taste=flavor,
                                season=period, price=bill["total"], dessert=dessert,
                                ingredients=list(bill["need"])))
    return {"options": options}


@server.tool()
def quote(cart: list[Item], shop: int = 1) -> dict:
    """Проверить ингредиенты, остатки и стоимость корзины."""
    with database() as query:
        return calculate(query, cart, shop)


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
