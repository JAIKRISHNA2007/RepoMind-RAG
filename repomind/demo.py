"""Original intentionally buggy sample. Never imported or executed as code."""
FILES = [
    {"path":"README.md","content":"""# CartPilot
A tiny Python shopping API. The checkout route validates cart contents, calculates a total, and returns a receipt.
Authentication uses a bearer token passed to verify_token. The inventory module checks stock before checkout.
The sample intentionally contains defects for the RepoMind demo. Do not run it as a production service.
"""},
    {"path":"cartpilot/routes.py","content":"""from .auth import verify_token
from .inventory import reserve
from .pricing import average_price, total_price

def checkout(token, items):
    user = verify_token(token)
    if not user:
        return {"error": "unauthorized"}, 401
    for item in items:
        reserve(item["sku"], item["quantity"])
    total = total_price(items)
    average = average_price(items)
    return {"user": user, "total": total, "average": average}, 200
"""},
    {"path":"cartpilot/auth.py","content":"""def verify_token(token):
    if not token or not token.startswith("Bearer "):
        return None
    return token.removeprefix("Bearer ")

def login(username, password, attempts=[]):
    attempts.append(username)
    if not password:
        return None
    return "Bearer " + username
"""},
    {"path":"cartpilot/pricing.py","content":"""def total_price(items):
    return sum(item["price"] * item["quantity"] for item in items)

def average_price(items):
    prices = [item["price"] for item in items]
    return sum(prices) / len(prices)

def discount_percentage(price, discounted):
    if price <= 0:
        return 0
    return (price - discounted) / price * 100

def parse_discount(expression):
    return eval(expression)
"""},
    {"path":"cartpilot/inventory.py","content":"""import requests

STOCK = {"coffee": 10, "tea": 5}

def reserve(sku, quantity):
    try:
        if STOCK[sku] < quantity:
            raise ValueError("Insufficient stock")
        STOCK[sku] -= quantity
    except Exception:
        pass

def refresh_stock():
    response = requests.get("https://example.com/inventory")
    return response.json()
"""},
    {"path":"tests/test_pricing.py","content":"""from cartpilot.pricing import total_price

def test_total_price():
    assert total_price([{"price": 10, "quantity": 2}]) == 20
"""},
]
