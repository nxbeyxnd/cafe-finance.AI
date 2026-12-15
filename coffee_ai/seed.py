"""Создание таблиц и примеров без сброса остатков."""
from .models import Item
from .storage.database import database

TABLES = [
    "users (id text primary key)",
    "user_preferences (owner text primary key, milk text)",
    "coffee_shops (id integer primary key, city text)",
    "products (name text primary key, kind text, price integer, taste text, season text)",
    "product_pairings (drink text, dessert text, primary key(drink,dessert))",
    "ingredients (name text primary key)",
    "recipes (product text, ingredient text, amount integer, primary key(product,ingredient))",
    "inventory (shop integer, ingredient text, qty integer check(qty>=0), primary key(shop,ingredient))",
    "orders (id integer primary key, owner text, shop integer, token text unique, total integer, created double precision)",
    "order_items (order_id integer, position integer, item text, primary key(order_id,position))",
]


def seed():
    with database(write=True) as query:
        for table in TABLES:
            query("CREATE TABLE IF NOT EXISTS " + table)

        def add(table, *values):
            marks = ",".join("?" for _ in values)
            query(f"INSERT INTO {table} VALUES ({marks}) ON CONFLICT DO NOTHING", *values)

        add("coffee_shops", 1, "Москва")
        add("users", "new")
        add("users", "anna")
        add("user_preferences", "anna", "овсяное")
        add("orders", 1, "anna", 1, "demo", 260, 0)
        add("order_items", 1, 0, Item(product="латте", milk="овсяное").model_dump_json())
        add("products", "латте", "напиток", 220, "несладкий мягкий", "зима")
        add("products", "капучино", "напиток", 190, "несладкий крепкий", "зима")
        add("products", "американо", "напиток", 140, "несладкий крепкий", "весь год")
        add("products", "какао", "напиток", 200, "сладкий мягкий", "зима")
        add("products", "брауни", "десерт", 150, "сладкий шоколадный", "весь год")
        add("product_pairings", "латте", "брауни")
        stocks = {"кофе": 100, "обычное": 60, "овсяное": 20, "кокосовое": 0,
                  "сироп": 10, "шоколад": 12, "брауни": 1}
        for name, qty in stocks.items():
            add("ingredients", name)
            add("inventory", 1, name, qty)
        for name in ("латте", "капучино", "американо"):
            add("recipes", name, "кофе", 1)
        for name in ("латте", "капучино", "какао"):
            add("recipes", name, "обычное", 1)
        add("recipes", "какао", "шоколад", 1)
        add("recipes", "брауни", "брауни", 1)


if __name__ == "__main__":
    seed()
