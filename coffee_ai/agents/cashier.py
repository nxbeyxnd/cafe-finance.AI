"""Разбор заказа, проверка корзины и оформление."""
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from ..mcp.client import call
from ..models import Item
from . import language
from .messages import answer


class CashierState(TypedDict, total=False):
    request: dict
    user: str
    cart: list
    response: dict


def first_step(state):
    if state["request"]["content"].get("confirmed"):
        return "place_order"
    return "parse_order"


def place_order(state):
    request = state["request"]
    data = request["content"]
    user = state["user"]
    result = call("place", user=user, cart=data["cart"], token=data["token"],
                  expected=data["bill"])
    if "error" in result:
        return answer(request, "place", result["error"], "refuse")
    return answer(request, "place", f"Заказ №{result['number']} принят.", cart=[], suggested={})


def parse_order(state):
    request = state["request"]
    data = request["content"]
    user = state["user"]
    if data.get("replace"):
        old, new = data["replace"]
        items = [Item(**row) for row in data["cart"]]
        for item in items:
            if item.milk == old or (old == "обычное" and not item.milk
                                    and item.product in ("латте", "капучино", "какао")):
                item.milk = new
        order = language.Order(action="cart", cart=items)
    elif data.get("accept"):
        order = language.Order(action="cart", cart=[Item(**data["suggested"])])
    else:
        order = language.parse_order(data["text"], data["cart"], data["suggested"])
    if order.action == "cancel":
        return answer(request, "cancel", "Корзина очищена.", cart=[], suggested={})
    if order.action == "clarify":
        return answer(request, "clarify", order.question, missing=order.question)
    if order.action == "remember":
        result = call("remember", user=user, milk=order.milk)
        return answer(request, "remember", result.get("error", "Запомнил выбор молока."))
    cart = [item.model_dump() for item in order.cart]
    if order.action in ("repeat", "status"):
        previous = call("profile", user=user, number=order.number)
        if not previous["cart"]:
            return answer(request, "profile", "Заказ не найден.", "refuse")
        if order.action == "status":
            return answer(request, "profile", f"Заказ №{previous['number']} — {previous['status']}.")
        cart = previous["cart"]
    return {"cart": cart}


def quote(state):
    request = state["request"]
    cart = state["cart"]
    bill = call("quote", cart=cart)
    if "error" in bill:
        return answer(request, "quote", bill["error"], "refuse", cart=cart,
                      missing=bill["error"], replacement=bill.get("replace", []))
    receipt = "\n".join(bill["lines"])
    text = f"{receipt}\nИтого {bill['total']} ₽. Подтверждаете? Можно изменить заказ или отменить."
    return answer(request, "quote", text, cart=cart, bill=bill)


def build():
    graph = StateGraph(CashierState)
    graph.add_node(parse_order)
    graph.add_node(quote)
    graph.add_node(place_order)
    graph.add_conditional_edges(START, first_step, ["parse_order", "place_order"])
    graph.add_conditional_edges("parse_order", lambda s: END if "response" in s else "quote",
                                [END, "quote"])
    graph.add_edge("quote", END)
    graph.add_edge("place_order", END)
    return graph.compile(name="cashier")


ask_cashier = build()
