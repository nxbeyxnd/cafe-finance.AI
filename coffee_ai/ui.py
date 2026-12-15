"""Интерфейс Gradio."""
import os
from uuid import uuid4

import gradio as gr

from .chat import send
from .mcp.client import call


def new_thread():
    return uuid4().hex


def interface(graph):
    def submit(text, user, thread):
        if not text.strip():
            raise gr.Error("Введите сообщение.")
        try:
            state = send(graph, user, thread, text)
        except Exception as exc:
            print("Ошибка запроса:", type(exc).__name__)
            raise gr.Error("Не удалось обработать запрос. Проверьте модель, ключ и журнал app.") from None
        profile = call("profile", user=user)
        bill = state.get("bill")
        cart = state.get("cart", [])
        if bill:
            summary = "\n".join(bill["lines"]) + f"\nИтого {bill['total']} ₽"
        elif cart:
            summary = "\n".join(f"{x['product']} × {x['count']}" for x in cart)
        else:
            summary = "Корзина пуста"
        route = "Оркестратор"
        tool = state.get("request", {}).get("receiver")
        if tool:
            route += " → " + {"ask_barista": "Бариста", "ask_cashier": "Кассир"}[tool]
        trace = f"{route} · Вызовов LLM за сообщение — {state['calls']}"
        trace += "\n" + " → ".join(state["steps"])
        return "", state["messages"], summary, profile, state.get("log", []), trace

    with gr.Blocks(title="Coffee.AI") as ui:
        gr.Markdown("# Coffee.AI\nСпросите «Что есть в меню?» или напишите «Повтори прошлый заказ».")
        trace = gr.Textbox(label="Агенты и шаги LangGraph · " + os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
                           interactive=False, lines=2)
        thread = gr.State(new_thread)
        with gr.Row():
            with gr.Column(scale=2):
                chat = gr.Chatbot(label="Кофейня", height=420)
                text = gr.Textbox(label="Сообщение", placeholder="Хочу большой латте")
                submit_button = gr.Button("Отправить", variant="primary")
            with gr.Column():
                user = gr.Radio(["new", "anna"], value="new", label="Демо-профиль")
                reset = gr.Button("Новый диалог")
                cart = gr.Textbox(label="Корзина", interactive=False)
                profile = gr.JSON(label="Профиль и последний заказ")
        with gr.Accordion("Журнал агентов", open=False):
            log = gr.JSON()
        gr.on([text.submit, submit_button.click], submit, [text, user, thread],
              [text, chat, cart, profile, log, trace], concurrency_limit=1)
        gr.on([user.change, reset.click],
              lambda user: (new_thread(), "", [], "", call("profile", user=user), [], ""),
              user, [thread, text, chat, cart, profile, log, trace])
    return ui
