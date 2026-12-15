from pricing import quote


def test_exact():
    assert quote(100, 2) == {"savings": 30, "due": 170}
