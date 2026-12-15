"""Подбор напитков и десертов."""
from functools import wraps
from time import perf_counter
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


def trace_step(step):
    @wraps(step)
    def run(state):
        start = perf_counter()
        prefix = f"[barista] {step.__name__}"
        print(prefix, "начало")
        try:
            result = step(state)
        except Exception as exc:
            field = f", поле={exc.args[0]!r}" if isinstance(exc, KeyError) and exc.args else ""
            print(prefix, f"ошибка {type(exc).__name__}{field}, {perf_counter() - start:.3f} с")
            raise
        print(prefix, f"готово за {perf_counter() - start:.3f} с")
        return result
    return run


@trace_step
def prepare_filters(state):
    request = state["request"]
    milk = call("profile", user=state["user"])["milk"]
    print("[barista] профиль получен, запрашиваю погоду")
    temperature = weather()
    print("[barista] температура:", temperature, "→ LLM filters")
    filters = language.filters(request["content"]["text"], milk, temperature)
    print("[barista] фильтры:", filters.model_dump())
    return {"filters": filters.model_dump(), "temperature": temperature}


@trace_step
def load_menu(state):
    print("[barista] MCP menu, параметры:", list(state["filters"]))
    result = call("menu", **state["filters"])
    options = result.get("options", [])
    print("[barista] MCP menu, позиций:", len(options), "первая позиция:", options[:1])
    return result


@trace_step
def recommend(state):
    request = state["request"]
    temperature = state["temperature"]
    options = state["options"]
    if not options:
        print("[barista] нет подходящих позиций")
        return answer(request, "menu", "Нет подходящих позиций. Изменим вкус или бюджет?",
                      "refuse", suggested={})
    choice = options[0]
    lines = []
    if temperature is not None:
        lines.append(f"В Москве сегодня до {temperature} °C.")
        if temperature < 5:
            choice = next((x for x in options if x["season"] == "зима"), choice)
            lines.append("В прохладу предлагаю горячий напиток.")
    '''TODO не парсит item из option langgraph'''
    for option in options: 
        name = option["item"]["product"]
        # ingredients = ", ".join(option["ingredients"])
        # lines.append(f"{name} — {option['price']} ₽, {option['taste']} ({ingredients})")
        lines.append(f"{name} — {option['price']} ₽, {option['taste']}")

    lines.append(f"Предлагаю {choice['item']['product']}. Берём?")
    # if choice["dessert"]:
        # lines.append(f"К нему подойдёт {choice['dessert']}.")
    print("[barista] рекомендация:", choice["item"]["product"], "цена:", choice["price"])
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
