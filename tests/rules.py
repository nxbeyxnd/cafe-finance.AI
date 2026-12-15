"""Фиксированные правила для автономных сценариев pytest."""
import re

from coffee_ai.agents.language import Filters, Order, Route
from coffee_ai.models import Item


def route(text):
    advice = re.search("посовет|подбер|подоб|зимн|меню|рекоменд|настроен|что-то|что есть", text)
    return Route(tool="ask_barista" if advice else "ask_cashier")


def milk_type(text):
    for part, name in [("овсян", "овсяное"), ("кокос", "кокосовое"), ("обычн", "обычное")]:
        if part in text:
            return name
    return ""


def filters(text, preferred, temperature):
    limit = re.search(r"\d+", text)
    taste = ""
    for word in ["несладкий", "сладкий", "мягкий", "крепкий", "шоколадный"]:
        if word[:-2] in text:
            taste = word
            break
    return Filters(taste=taste, budget=int(limit[0]) if limit else 10000,
                   season="зима" if "зим" in text else "",
                   milk=milk_type(text) or preferred, large="больш" in text)


def parse_order(text, cart, suggested):

    if "статус" in text or "готов" in text:
        number = re.search(r"\d+", text)
        return Order(action="status", number=int(number[0]) if number else 0)
    if "повтор" in text or "как обычно" in text:
        return Order(action="repeat")
    milk = milk_type(text)
    if "запомни" in text and milk:
        return Order(action="remember", milk=milk)
    items = [Item(**row) for row in cart]
    names = list(re.finditer(r"(?:(\d+|два|две)\s+)?(латте|капучино|американо|какао|брауни)", text))
    if names:
        for match in names:
            qty = match[1] or "1"
            count = int(qty) if qty.isdigit() else 2
            item = Item(product=match[2], count=count)
            if item.product != "брауни":
                change(item, text)
            items.append(item)
    elif items and ("ещё один" in text or "еще один" in text or "такой же" in text):
        items[-1] = Item(**{**items[-1].model_dump(), "count": items[-1].count + 1})
    elif items and "убери" in text and "сироп" not in text:
        items.pop()
        if not items:
            return Order(action="cancel")
    elif (items or suggested) and (milk or re.search("больш|стандарт|сироп|беру|маленьк", text)):
        if not items:
            items.append(Item(**suggested))
        change(items[-1], text)
    else:
        return Order(action="clarify", question="Что приготовить? Укажите напиток, размер и молоко.")
    return Order(action="cart", cart=items)


def change(item, text):
    if milk_type(text):
        item.milk = milk_type(text)
    if "больш" in text:
        item.large = True
    if "стандарт" in text or "маленьк" in text:
        item.large = False
    if "сироп" in text:
        item.syrup = not re.search("без сироп|убери сироп", text)
