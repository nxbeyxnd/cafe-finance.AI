"""Оркестратор. Заказ создаётся только после подтверждения чека."""
import uuid
from typing import TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import StateGraph, START, END
from langgraph.types import interrupt
from pydantic import ValidationError

from .barista import ask_barista
from .cashier import ask_cashier
from .messages import Message, answer
from ..mcp.client import call
from . import language


class State(TypedDict, total=False):
    request: dict
    user: str
    text: str
    reply: str
    messages: list
    cart: list
    suggested: dict
    missing: str
    bill: dict
    token: str
    version: int
    confirmed: bool
    log: list
    replacement: list


def router(state):
    text = state["text"]
    user = state["user"]
    cart = state.get("cart", [])
    confirmed = state.get("confirmed", False)
    result = {"request": {}, "confirmed": False, "bill": {}, "missing": "", "replacement": []}
    if not confirmed and text in ("нет", "отмена", "отмени", "отменить", "очистить"):
        return dict(result, cart=[], suggested={}, reply="Заказ отменён.")
    accept = not confirmed and text == "да" and not state.get("bill")
    replace = state.get("replacement") if accept else None
    select = accept and state.get("suggested") and not cart
    if not confirmed and text in ("да", "подтверждаю") and not (replace or select):
        return dict(result, reply="Нет заказа, ожидающего подтверждения.")
    if text in ("привет", "здравствуйте", "старт"):
        past = call("profile", user=user)
        greeting = "С возвращением! Повторить прошлый заказ?" if past["cart"] else "Здравствуйте! Какой вкус любите?"
        return dict(result, reply=greeting)

    direct = confirmed or replace or select
    tool = "ask_cashier" if direct else language.route(text).tool
    data = dict(text=text, cart=cart, suggested=state.get("suggested", {}))
    if replace:
        data["replace"] = replace
    elif select:
        data["accept"] = True
    if confirmed:
        data.update(confirmed=True, bill=state["bill"], token=state["token"])
    request = Message(performative="request", sender="orchestrator", receiver=tool,
                      conversation_id=uuid.uuid4().hex, content=data).model_dump()
    result["request"] = request
    return result


def call_agent(state):
    request = state["request"]
    tool = request["receiver"]
    inputs = {"request": request, "user": state["user"]}
    try:
        if tool == "ask_barista":
            agent = ask_barista.invoke(inputs)
        else:
            agent = ask_cashier.invoke(inputs)
    except ValidationError:
        agent = answer(request, tool, "Проверьте параметры и количество от 1 до 20.", "refuse")
    except Exception as exc:
        print("Ошибка агента", tool, type(exc).__name__)
        if request["content"].get("confirmed"):
            raise
        agent = answer(request, tool, "Не удалось обработать запрос. Попробуйте снова.", "failure")
    response = agent["response"]
    result = {"log": state.get("log", []) + [request, response]}
    for key in ("cart", "suggested", "reply", "missing", "bill", "replacement"):
        if key in response["content"]:
            result[key] = response["content"][key]
    if result.get("bill"):
        result["token"] = uuid.uuid4().hex
        result["version"] = state.get("version", 0) + 1
    return result


def respond(state):
    result = {}
    result["messages"] = state.get("messages", []) + [
        {"role": "user", "content": state["text"]},
        {"role": "assistant", "content": state["reply"]}]
    return result


def approve(state):
    decision = interrupt({"version": state["version"], "receipt": state["reply"]})
    return {"text": decision, "confirmed": decision in ("да", "подтверждаю")}


def build(memory=None):
    graph = StateGraph(State)
    graph.add_node(router)
    graph.add_node(call_agent)
    graph.add_node(respond)
    graph.add_node(approve)
    graph.add_edge(START, "router")
    graph.add_conditional_edges("router", lambda s: "call_agent" if s["request"] else "respond",
                                ["call_agent", "respond"])
    graph.add_edge("call_agent", "respond")
    graph.add_conditional_edges("respond", lambda s: "approve" if s["bill"] else END, ["approve", END])
    graph.add_edge("approve", "router")
    return graph.compile(checkpointer=memory if memory is not None else InMemorySaver())
