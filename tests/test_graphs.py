"""Проверяем структуру каждого графа без обращения к модели."""
from coffee_ai.agents.barista import ask_barista
from coffee_ai.agents.cashier import ask_cashier
from coffee_ai.agents.orchestrator import build


def test_graph_nodes():
    assert {"router", "call_agent", "approve", "respond"} <= build().nodes.keys()
    assert {"prepare_filters", "load_menu", "recommend"} <= ask_barista.nodes.keys()
    assert {"parse_order", "quote", "place_order"} <= ask_cashier.nodes.keys()
