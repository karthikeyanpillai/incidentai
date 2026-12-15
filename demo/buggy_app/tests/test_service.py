from fastapi.testclient import TestClient

from service import app

client = TestClient(app)


def test_divide():
    assert client.get("/divide?denominator=4").json() == 25


def test_profile():
    assert client.get("/profile?nickname=Sam").json() == "Sam"


def test_discount():
    assert client.get("/discount?price=100&percent=50").json() == 50


def test_average():
    assert client.get("/average?value=4").json() == 4


def test_page():
    assert client.get("/page?start=3").json() == []
