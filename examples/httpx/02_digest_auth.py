"""Scenario 2: Digest auth (branch, offline).

The first request to /protected has no Authorization, so the server answers 401 with a challenge.
DigestAuth's auth_flow is a generator: it yields the original request, receives the 401 through .send(),
computes Authorization and yields again. The client's auth layer decides whether to resend by talking to that generator.
"""
import httpx
from fake_server import make_client

with make_client() as client:
    r = client.get("/protected", auth=httpx.DigestAuth("ada", "secret"))
    print(r.status_code, r.json())
    print("hooks:", client.tour_log)
    print("history:", [h.status_code for h in r.history])
