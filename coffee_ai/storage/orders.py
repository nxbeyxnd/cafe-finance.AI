"""Расчёт корзины, оформление и история заказов."""
import json
import time
from collections import Counter

from .database import database


def calculate(query, cart, shop):
    """Суммируем расход по всей корзине, включая общие ингредиенты."""
    total = 0
    lines = []
    need = Counter()
    if not cart:
        return {"error": "Корзина пуста."}
    for item in cart:
        name = item.product
        row = query("SELECT price, kind FROM products WHERE name=?", name).fetchone()
        if not row:
            return {"error": f"Нет в меню: {name}."}
        price, kind = row
        recipe = dict(query("SELECT ingredient, amount FROM recipes WHERE product=?", name))
        if kind == "десерт" and (item.large or item.milk or item.syrup):
            return {"error": "Для десерта нельзя выбрать размер, молоко или сироп."}
        if item.milk and "обычное" not in recipe:
            return {"error": f"{name} идёт без молока."}
        if "обычное" in recipe:
            milk = item.milk or "обычное"
            if milk not in ("обычное", "овсяное", "кокосовое"):
                return {"error": "Уточните вид молока."}
            recipe[milk] = recipe.pop("обычное")
            name += f", молоко {milk}"
            if milk != "обычное":
                price += 40
        if kind == "напиток":
            name += ", большой" if item.large else ", стандартный"
        if item.large:
            price += 60
            recipe = {key: value * 2 for key, value in recipe.items()}
        if item.syrup:
            recipe["сироп"] = 1
            price += 30
            name += ", с сиропом"
        for key, value in recipe.items():
            need[key] += value * item.count
        total += price * item.count
        lines.append(f"{name} × {item.count} = {price * item.count} ₽")

    stock = dict(query("SELECT ingredient, qty FROM inventory WHERE shop=?", shop))
    for key, amount in need.items():
        if stock.get(key, 0) < amount:
            message = f"Не хватает ингредиента «{key}»."
            if key in ("обычное", "овсяное", "кокосовое"):
                for other in ("обычное", "овсяное", "кокосовое"):
                    if other != key and stock.get(other, 0) >= amount + need[other]:
                        message += f" Выбрать {other} молоко?"
                        return {"error": message, "replace": [key, other]}
            return {"error": message}
    return {"total": total, "lines": lines, "need": dict(need)}


def checkout(user, cart, shop, token, expected):
    """Один токен соответствует одной подтверждённой корзине."""
    with database(write=True) as query:
        old = query("SELECT id FROM orders WHERE token=? AND owner=?", token, user).fetchone()
        if old:
            return {"number": old[0]}
        bill = calculate(query, cart, shop)
        if "error" in bill:
            return bill
        if bill != expected:
            return {"error": "Цена или состав изменились. Проверьте корзину ещё раз."}
        number = query("SELECT COALESCE(MAX(id),0)+1 FROM orders").fetchone()[0]
        query("INSERT INTO users VALUES (?) ON CONFLICT DO NOTHING", user)
        query("INSERT INTO orders VALUES (?,?,?,?,?,?)",
              number, user, shop, token, bill["total"], time.time())
        for i, item in enumerate(cart):
            query("INSERT INTO order_items VALUES (?,?,?)", number, i, item.model_dump_json())
        for ingredient, amount in bill["need"].items():
            query("UPDATE inventory SET qty=qty-? WHERE shop=? AND ingredient=?",
                  amount, shop, ingredient)
        return {"number": number}


def history(user, number=0):
    with database() as query:
        row = query("SELECT id,created FROM orders WHERE owner=? AND (?=0 OR id=?) "
                    "ORDER BY id DESC LIMIT 1", user, number, number).fetchone()
        pref = query("SELECT milk FROM user_preferences WHERE owner=?", user).fetchone()
        result = {"milk": pref[0] if pref else "", "cart": []}
        if row:
            number, created = row
            items = query("SELECT item FROM order_items WHERE order_id=? ORDER BY position", number)
            stages = ["принят", "готовится", "готов", "выдан"]
            step = min(3, max(0, int((time.time() - created) / 30)))
            result.update(number=number, status=stages[step], cart=[json.loads(x[0]) for x in items])
        return result
