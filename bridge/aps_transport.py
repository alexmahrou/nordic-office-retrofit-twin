"""Read-only APS GraphQL transport. Fixed destination; bounded response; no redirects."""
import json
import os
import time
from urllib.request import HTTPRedirectHandler, Request, build_opener

ENDPOINT = "https://developer.api.autodesk.com/aec/graphql"
MAX_RESPONSE_BYTES = 131_072


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


opener = build_opener(NoRedirect())


def request_graphql(query, variables, credential, timeout=20):
    region = os.environ.get("NORDIC_APS_REGION", "US")
    if region not in {"US", "EMEA"}:
        raise ValueError("Configure NORDIC_APS_REGION as US or EMEA.")
    req = Request(
        ENDPOINT,
        headers={
            "Authorization": "Bearer " + credential,
            "Content-Type": "application/json",
            "Region": region,
            "Accept-Encoding": "identity",
        },
        data=json.dumps({"query": query, "variables": variables}).encode(),
        method="POST",
    )
    start = time.perf_counter()
    with opener.open(req, timeout=timeout) as response:
        raw = response.read(MAX_RESPONSE_BYTES + 1)
    if len(raw) > MAX_RESPONSE_BYTES:
        raise ValueError("Unexpectedly large Autodesk response.")
    return json.loads(raw), len(raw), round(1000 * (time.perf_counter() - start), 1)
