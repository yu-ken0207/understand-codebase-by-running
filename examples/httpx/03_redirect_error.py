"""Scenario 3: a redirect that ends in an error (branch, offline).

/old answers 302 to /new; with follow_redirects=True the redirect layer sends again by itself. /new answers 404,
and raise_for_status() raises HTTPStatusError. httpx does not raise on 4xx or 5xx unless the caller asks.
"""
import httpx
from fake_server import make_client

with make_client(follow_redirects=True) as client:
    r = client.get("/old")
    print("final status:", r.status_code, "| redirects:", [h.status_code for h in r.history])
    try:
        r.raise_for_status()
    except httpx.HTTPStatusError as exc:
        print("caught:", type(exc).__name__, "-", str(exc).splitlines()[0])
    print("hooks:", client.tour_log)
