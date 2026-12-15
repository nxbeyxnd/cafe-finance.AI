"""Передача сообщений в диалог LangGraph."""
from langchain_core.callbacks import BaseCallbackHandler
from langgraph.types import Command

from .agents.orchestrator import build

__all__ = ["build", "send"]


class AgentLog(BaseCallbackHandler):
    """Один журнал на входящее сообщение, без текста и ключей."""

    def __init__(self):
        self.calls = 0
        self.steps = []

    def on_chain_start(self, serialized, inputs, *, name=None, **kwargs):
        if name in ("router", "prepare_filters", "load_menu", "recommend",
                    "parse_order", "quote", "place_order", "approve"):
            self.steps.append(name)
            print("LangGraph:", name)

    def on_chat_model_start(self, serialized, messages, *, metadata=None, **kwargs):
        self.calls += 1
        node = (metadata or {}).get("langgraph_node", "agent")
        print("LLM:", node)


def send(graph, user, thread, text):
    text = text.lower().strip().rstrip(".!")
    config = {"configurable": {"thread_id": f"{len(user)}:{user}:{thread}"}}
    snapshot = graph.get_state(config)
    if snapshot.next == ("approve",):
        message = Command(resume=text)
    else:
        message = {"user": user, "text": text}
    log = AgentLog()
    graph.invoke(message, {**config, "callbacks": [log]})
    state = graph.get_state(config).values
    return {**state, "calls": log.calls, "steps": log.steps}
