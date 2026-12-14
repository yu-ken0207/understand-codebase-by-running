"""Scenario 1: one GET request (main path, offline).

client.get("/users", params={"page": 2}) from start to end:
build the request (merge base_url, params, headers), send, auth layer (no auth here, passes straight through),
redirect layer (runs event hooks), single-request layer, MockTransport (fake server), read the response, .json()
"""
from fake_server import make_client

with make_client() as client:
    r = client.get("/users", params={"page": 2})
    print(r.status_code, r.json())
    print("hooks:", client.tour_log)
