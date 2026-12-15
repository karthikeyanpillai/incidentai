import fastapi

app = fastapi.FastAPI()


@app.get("/divide")
def divide(denominator: int):
    return 100 / denominator


@app.get("/profile")
def profile(nickname: str | None = None):
    fields = {"nickname": nickname} if nickname else {}
    return fields["nickname"]


@app.get("/discount")
def discount(price: float, percent: float):
    return price * percent / 100


@app.get("/average")
def average(value: int | None = None):
    values = [] if value is None else [value]
    return sum(values) / len(values)


@app.get("/page")
def page(start: int):
    items = [1, 2, 3]
    return items[start:-1]
