"""Разбор пожеланий через LLM."""
import os
from typing import Literal

from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field

from ..models import Item


class Route(BaseModel):
    tool: Literal["ask_barista", "ask_cashier"]


class Filters(BaseModel):
    taste: Literal["", "сладкий", "несладкий", "мягкий", "крепкий", "шоколадный"] = ""
    budget: int = Field(default=10000, ge=0)
    season: Literal["", "зима"] = ""
    milk: str = ""
    large: bool = False


class Order(BaseModel):
    action: Literal["cart", "repeat", "status", "cancel", "clarify", "remember"]
    cart: list[Item] = Field(default_factory=list, max_length=20)
    number: int = 0
    question: str = ""
    milk: str = ""


def model():
    if not os.getenv("OPENAI_API_KEY", "").strip():
        raise RuntimeError("Не задан OPENAI_API_KEY")
    return ChatOpenAI(model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
                      temperature=0, timeout=20, max_retries=1)


def route(text):
    tools = [{"name": name, "description": description,
              "parameters": {"type": "object", "properties": {}}}
             for name, description in [
                 ("ask_barista", "Подбор по настроению, меню и советы"),
                 ("ask_cashier", "Корзина, уточнения, повтор и статус заказа")]]
    router = model().bind_tools(tools, tool_choice="required")
    reply = router.invoke([("system", "Выбери один инструмент кофейни по намерению клиента."),
                           ("human", text)])
    if not reply.tool_calls:
        raise ValueError("Не выбран агент")
    return Route(tool=reply.tool_calls[0]["name"])


def filters(text, preferred, temperature):
    prompt = ("Ты бариста. Выбери параметры меню по вкусу и настроению. "
              "Явный выбор важнее профиля. Не добавляй ограничений без причины. "
              f"Любимое молоко: {preferred}. Максимум температуры в Москве: {temperature}.")
    agent = model().with_structured_output(Filters, method="function_calling")
    return agent.invoke([("system", prompt), ("human", text)])


def parse_order(text, cart, suggested):
    prompt = ("Ты кассир. Верни всю корзину после правки. Не оформляй заказ. "
              "Товары: латте, американо, капучино, какао, брауни. "
              "Молоко: обычное, овсяное или кокосовое. Есть сироп. "
              "По умолчанию стандартный размер. Если непонятно, задай вопрос. "
              "remember только по просьбе запомнить молоко. "
              f"Корзина: {cart}. Предложение: {suggested}.")
    agent = model().with_structured_output(Order, method="function_calling")
    return agent.invoke([("system", prompt), ("human", text)])
