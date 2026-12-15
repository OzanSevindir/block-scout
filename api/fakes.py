"""Fake clients for SerpApi, Tavily, Anthropic and Seattle's open data, for tests and for checking a built server.

They replace the engine's one seam per service (serp._http_get, enrich._http_get, tavily_tools._new_client,
llm._new_client, and api.keycheck's _http_get), so everything above the seams runs as it would live: the
search plan, the account check, the caches, the analysis, the views. Nothing here touches the network.

The server uses them only when it is started with BLOCKSCOUT_FAKE_CLIENTS=1, and then says so on /api/health.

Made-up data, on purpose: every shop is "Fixture Tea N", every review is a stock sentence. A fake key whose
value ends in a marker makes a service refuse it, so each friendly failure can be tested:
    ...-invalid      the service does not accept the key (SerpApi, Tavily, Anthropic)
    ...-short-month  SerpApi: 20 searches left this month
    ...-short-hour   SerpApi: 15 searches left this hour
An idea (concept) with "nothing" in it finds no shops.
"""
from __future__ import annotations

import json
import math
import re
from datetime import date, timedelta
from types import SimpleNamespace
from urllib.parse import unquote

INVALID, SHORT_MONTH, SHORT_HOUR = "-invalid", "-short-month", "-short-hour"
SHOPS_PER_PAGE = 10
REVIEWS_PER_PAGE = 10
LINES = [
    "The milk tea was smooth and the boba was chewy, a good spot to study after class with friends.",
    "Too sweet for me even at half sugar, and the line was long on a Friday night before the game.",
    "Friendly counter, quick drinks, fair prices for the size. I come here most weeks between lectures.",
    "The fruit tea tasted fresh but the wait was long and the seating was full when we arrived.",
    "Great taste and texture, a little pricey, but they stay open late which helps during finals week.",
]


class Response:
    def __init__(self, status: int, body):
        self.status_code, self._body = status, body

    def json(self):
        if isinstance(self._body, (dict, list)):
            return self._body
        raise ValueError("not JSON")

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            import requests
            raise requests.HTTPError(f"HTTP {self.status_code}")


def _key_ends(params: dict, marker: str) -> bool:
    return str(params.get("api_key") or "").endswith(marker)


# ---------- SerpApi ----------

def _account(params: dict) -> Response:
    if _key_ends(params, INVALID):
        return Response(401, {"error": "Invalid API key. Your API key should be here: https://serpapi.com/manage-api-key"})
    left, hour = (20, 0) if _key_ends(params, SHORT_MONTH) else (1000, 35 if _key_ends(params, SHORT_HOUR) else 0)
    # the real endpoint also returns the key and the account's email: the engine must keep neither
    return Response(200, {"account_id": "fake", "api_key": params.get("api_key"), "account_email": "owner@example.com",
                          "plan_name": "Free Plan", "searches_per_month": 250, "plan_searches_left": left,
                          "total_searches_left": left, "this_month_usage": 250 - left, "this_hour_searches": hour,
                          "account_rate_limit_per_hour": 50})


def _around(lat: float, lng: float, start: int, label: str) -> list[dict]:
    """SHOPS_PER_PAGE made-up shops within about 300 m of a point, rated, with posted hours."""
    out = []
    for i in range(SHOPS_PER_PAGE):
        n = start + i + 1
        a = 2 * math.pi * i / SHOPS_PER_PAGE
        out.append({
            "position": n, "title": f"Fixture Tea {label} {n}", "place_id": f"fake-place-{label}-{n}",
            "data_id": f"0xfake:{label}:{n}", "rating": round(3.9 + (n % 7) / 10, 1), "reviews": 40 + 37 * (n % 9),
            "type": "Bubble tea store", "types": ["Bubble tea store"],
            "address": f"{4500 + 10 * n} University Way NE, Seattle, WA 98105",
            "gps_coordinates": {"latitude": lat + 0.0025 * math.sin(a), "longitude": lng + 0.0035 * math.cos(a)},
            "operating_hours": {d: ("11 AM–11 PM" if n % 3 == 0 else "11 AM–9 PM")
                                for d in ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")},
        })
    return out


def _maps(params: dict) -> Response:
    if params.get("place_id"):                       # a place lookup: rating and count, as Google lists them
        return Response(200, {"place_results": {"title": "Fixture Tea", "place_id": params["place_id"], "rating": 4.4,
                                                "reviews": 120, "type": "Bubble tea store", "types": ["Bubble tea store"]}})
    q = str(params.get("q") or "")
    if "nothing" in q.lower():
        return Response(200, {"local_results": []})
    start = int(params.get("start") or 0)
    if params.get("ll"):                              # the neighborhood scan: a page around the map's middle
        lat, lng = (float(x) for x in str(params["ll"]).lstrip("@").split(",")[:2])
        label = f"{abs(lat):.4f}-{abs(lng):.4f}"
        return Response(200, {"local_results": [] if start else _around(lat, lng, 0, label)})
    import area
    where = re.search(r" in (.+?), Seattle", q)
    shape = area.shape(where.group(1)) if where else None
    middle = (shape or {}).get("centroid") or {"lat": 47.6599, "lng": -122.3072}
    return Response(200, {"local_results": [] if start else _around(middle["lat"], middle["lng"], 0, "A")})


def _reviews(params: dict) -> Response:
    page = int(str(params.get("next_page_token") or "page-1").split("-")[-1])
    today = date.today()
    out = []
    for i in range(REVIEWS_PER_PAGE):
        k = (page - 1) * REVIEWS_PER_PAGE + i
        out.append({"review_id": f"{params.get('data_id')}-r{k}", "rating": 5 - (k % 3), "likes": 0,
                    "iso_date": (today - timedelta(days=3 + 9 * k)).isoformat() + "T12:00:00Z",
                    "snippet": LINES[k % len(LINES)], "extracted_snippet": {"original": LINES[k % len(LINES)]}})
    more = {"next_page_token": f"page-{page + 1}"} if page < 3 else {}
    return Response(200, {"reviews": out, "topics": [], "serpapi_pagination": more})


def serp_http_get(url: str, params: dict, timeout: float) -> Response:
    if url.endswith("/account.json"):
        return _account(params)
    if _key_ends(params, INVALID):
        return Response(401, {"error": "Invalid API key."})
    engine = params.get("engine")
    if engine == "google_maps":
        return _maps(params)
    if engine == "google_maps_reviews":
        return _reviews(params)
    if engine == "yelp":
        return Response(200, {"organic_results": []})
    if engine == "yelp_reviews":
        return Response(200, {"reviews": []})
    return Response(200, {})                          # the knowledge panel and anything else: nothing found


# ---------- Seattle open data ----------

def open_data_get(url: str, params: dict, headers: dict, timeout: float) -> Response:
    return Response(200, [])


# ---------- Tavily ----------

class FakeTavily:
    def __init__(self, api_key: str | None):
        self.bad = str(api_key or "").endswith(INVALID)

    def _check(self):
        if self.bad:
            from tavily.errors import InvalidAPIKeyError
            raise InvalidAPIKeyError("Unauthorized: missing or invalid API key.")

    def search(self, query: str, **kw) -> dict:
        self._check()
        return {"query": query, "results": [], "usage": {"credits": 1}}

    def extract(self, urls, **kw) -> dict:
        self._check()
        return {"results": [], "failed_results": [], "usage": {"credits": 0}}


# ---------- Anthropic ----------

def _minimal(schema: dict):
    """The smallest value that matches a schema: what an extraction with nothing to report returns."""
    if "anyOf" in schema:
        return _minimal(schema["anyOf"][0])
    if "enum" in schema:
        return schema["enum"][0]
    if "const" in schema:
        return schema["const"]
    kind = schema.get("type")
    kind = next((k for k in kind if k != "null"), "null") if isinstance(kind, list) else kind
    if kind == "object":
        props = schema.get("properties") or {}
        return {k: _minimal(props.get(k) or {}) for k in schema.get("required") or []}
    if kind == "array":
        return [_minimal(schema.get("items") or {}) for _ in range(schema.get("minItems") or 0)]
    return {"string": "", "number": 0, "integer": 0, "boolean": False}.get(kind)


def _where_takes(prompt: str) -> dict:
    """A take per neighborhood that keeps the copy rules: one fact each, no typed digit, the code's best fit."""
    data = json.loads(prompt.split("DATA:\n", 1)[1])
    out = {"takes": []}
    for n in data["neighborhoods"]:
        if n["enough_data"]:
            out["takes"].append({"neighborhood": n["name"], "take": f"The scan lists {{{n['facts_start_with']}shops}} shops of this kind here."})
        else:
            out["takes"].append({"neighborhood": n["name"], "take": "There is too little data to rank it yet."})
    best = data.get("best_fit")
    if best:
        pick = next(n for n in data["neighborhoods"] if n["name"] == best["neighborhood"])
        why = f"It ranks highest of the neighborhoods rated Fair or better, with {{{pick['facts_start_with']}shops}} shops listed."
        thin = best.get("ranks_above_but_thin") or []
        if thin:
            why += " " + " and ".join(t["name"] for t in thin) + " score higher but rest on " + \
                   " and ".join(f"{{{t['shops_fact']}}}" for t in thin) + " shops."
        out["best_fit"] = {"neighborhood": best["neighborhood"], "why": why}
    out["limit"] = "This counts residents, not workers or visitors."
    return out


class _Messages:
    def __init__(self, owner: "FakeAnthropic"):
        self.owner = owner

    def create(self, betas=None, fallbacks=None, **kw):
        self.owner._check()
        schema = ((kw.get("output_config") or {}).get("format") or {}).get("schema") or {"type": "object"}
        prompt = (kw.get("messages") or [{}])[0].get("content") or ""
        system = kw.get("system") or ""
        answer = _where_takes(prompt) if "short takes for someone choosing which Seattle neighborhood" in system else _minimal(schema)
        text = json.dumps(answer, ensure_ascii=False)
        return SimpleNamespace(content=[SimpleNamespace(type="text", text=text)], stop_reason="end_turn", model=kw.get("model"),
                               usage=SimpleNamespace(input_tokens=(len(system) + len(prompt)) // 4, output_tokens=len(text) // 4))


class FakeAnthropic:
    def __init__(self, api_key: str | None):
        self.bad = str(api_key or "").endswith(INVALID)
        self.messages = _Messages(self)
        self.beta = SimpleNamespace(messages=_Messages(self))
        self.models = SimpleNamespace(list=self._models)

    def _check(self):
        if self.bad:
            import anthropic
            import httpx
            response = httpx.Response(401, request=httpx.Request("POST", "https://api.anthropic.com/v1/messages"))
            raise anthropic.AuthenticationError("invalid x-api-key", response=response,
                                                body={"type": "error", "error": {"type": "authentication_error"}})

    def _models(self, **kw):
        self._check()
        return SimpleNamespace(data=[SimpleNamespace(id="claude-sonnet-5-5")])


# ---------- the key checks' own requests (Tavily usage, SerpApi account) ----------

def keycheck_http_get(url: str, params: dict, headers: dict, timeout: float) -> Response:
    if "serpapi.com" in url:
        return _account(params)
    token = unquote(str((headers or {}).get("Authorization") or "")).removeprefix("Bearer ")
    if token.endswith(INVALID):
        return Response(401, {"detail": {"error": "Unauthorized: missing or invalid API key."}})
    return Response(200, {"key": {"usage": 12, "limit": 1000}, "account": {"current_plan": "Researcher"}})


# ---------- install ----------

def install() -> callable:
    """Swap every seam for its fake. Returns a function that puts the real ones back."""
    import enrich
    import llm
    import serp
    import tavily_tools
    from api import keycheck
    saved = [(serp, "_http_get", serp._http_get), (enrich, "_http_get", enrich._http_get),
             (tavily_tools, "_new_client", tavily_tools._new_client), (llm, "_new_client", llm._new_client),
             (keycheck, "_http_get", keycheck._http_get)]
    serp._http_get = serp_http_get
    enrich._http_get = open_data_get
    tavily_tools._new_client = FakeTavily
    llm._new_client = FakeAnthropic
    keycheck._http_get = keycheck_http_get
    for mod in (tavily_tools, llm):
        mod._reset()

    def restore() -> None:
        for mod, name, fn in saved:
            setattr(mod, name, fn)
        for mod in (tavily_tools, llm):
            mod._reset()
    return restore
