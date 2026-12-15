"""Сообщения FIPA-ACL между агентами."""
from typing import Literal

from pydantic import BaseModel


class Message(BaseModel):
    performative: Literal["request", "inform", "refuse", "failure"]
    sender: str
    receiver: str
    conversation_id: str
    content: dict


def answer(request, tool, text, kind="inform", **fields):
    message = Message(performative=kind, sender=request["receiver"], receiver="orchestrator",
                      conversation_id=request["conversation_id"],
                      content=dict(tool=tool, reply=text, **fields))
    return {"response": message.model_dump()}
