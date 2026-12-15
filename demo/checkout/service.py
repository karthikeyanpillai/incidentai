from fastapi import FastAPI
from pydantic import BaseModel, Field

from pricing import quote

app = FastAPI()


class Cart(BaseModel):
    unit_cents: int = Field(gt=0, le=100000)
    quantity: int = Field(ge=1, le=100)


@app.post("/quote")
def checkout(cart: Cart):
    return quote(cart.unit_cents, cart.quantity)
