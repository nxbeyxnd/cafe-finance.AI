"""Модели данных кофейни."""
from pydantic import BaseModel, Field


class Item(BaseModel):
    product: str
    count: int = Field(default=1, ge=1, le=20)
    large: bool = False
    milk: str = ""
    syrup: bool = False
