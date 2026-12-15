"""Подбор напитков и десертов."""
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from ..mcp.client import call, weather
from . import language
from .messages import answer


class BaristaState(TypedDict, total=False):
    user: str
    request: dict
    temperature: float | None
    filters: dict
    options: list
    response: dict


def prepare_filters(state):
    request = state["request"]
    milk = call("profile", user=state["user"])["milk"]
    temperature = weather()
    filters = language.filters(request["content"]["text"], milk, temperature)
    return {"filters": filters.model_dump(), "temperature": temperature}


def load_menu(state):
    return call("menu", **state["filters"])


def recommend(state):
    request = state["request"]
    temperature = state["temperature"]
    options = state["options"]
    if not options:
        return answer(request, "menu", "Нет подходящих позиций. Изменим вкус или бюджет?",
                      "refuse", suggested={})
    choice = options[0]
    lines = []
    if temperature is not None:
        lines.append(f"В Москве сегодня до {temperature} °C.")
        if temperature < 5:
            choice = next((x for x in options if x["season"] == "зима"), choice)
            lines.append("В прохладу предлагаю горячий напиток.")
    for option in options:
        name = option["item"]["product"]
        ingredients = ", ".join(option["ingredients"])
        lines.append(f"{name} — {option['price']} ₽, {option['taste']} ({ingredients})")
    lines.append(f"Предлагаю {choice['item']['product']}. Берём?")
    if choice["dessert"]:
        lines.append(f"К нему подойдёт {choice['dessert']}.")
    return answer(request, "menu", "\n".join(lines), suggested=choice["item"])


def build():
    graph = StateGraph(BaristaState)
    graph.add_node(prepare_filters)
    graph.add_node(load_menu)
    graph.add_node(recommend)
    graph.add_edge(START, "prepare_filters")
    graph.add_edge("prepare_filters", "load_menu")
    graph.add_edge("load_menu", "recommend")
    graph.add_edge("recommend", END)
    return graph.compile(name="barista")


ask_barista = build()
