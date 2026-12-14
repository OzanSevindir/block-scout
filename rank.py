"""Where to open: measures to scores, scores to a ranking. Plain Python, standard library only.

Twin: web/lib/rank.ts, so the browser can rank again when a person moves the weight sliders. Change both
files together, with the same order of operations and the same rounding (r4); tests/test_rank.py and
`npm run test:rank` run both on tests/fixtures/rank_cases.json.

Three groups of measures, each pointing the same way once signed: a higher score is a better place to open.

  People             residents (more is better), median age (lower is better: the layer's youth measure)
  Competition        shops per 10,000 residents and strong leaders (fewer is better)
  Room to stand out  share of shops not open past 10 PM on weeknights, share of well-known shops rated below
                     typical (higher is better)

A share from a handful of shops swings a ranking ("3 of 4 well-known shops rate below typical"), so every share
is shrunk before it is scored: pulled toward the share across all scanned shops, with the weight of
SCAN_SHARE_PRIOR_SHOPS (5) shops. shrink(k, n, overall) = (k + 5 x overall) / (n + 5). With many shops the
share barely moves; with none it is the overall share. The table shows the raw share; the score uses the
shrunk one (neighborhoods.measures computes both, inputs() hands rank() the shrunk one).

A measure becomes a z-score across the neighborhoods being ranked: how far a neighborhood sits from their
average, in standard deviations. When every neighborhood has the same value, or there is one neighborhood,
the z-score is 0: the measure tells them apart by nothing. A neighborhood missing a measure is left out of
that measure's average and gets no z-score for it. A group's score is the average of its signed z-scores,
and the total is the weighted average of the group scores. Licenses and income are context: never scored.

Only neighborhoods with enough data are ranked (neighborhoods.measures marks them). stability() says how
much the ranking depends on the weights: across random weightings, how often a neighborhood lands in the top 2.
"""
from __future__ import annotations

import math
import random

GROUPS = [
    {"id": "people", "label": "People", "measures": [
        {"id": "residents", "label": "Residents", "better": "higher", "shrunk": False},
        {"id": "median_age", "label": "Median age", "better": "lower", "shrunk": False}]},
    {"id": "competition", "label": "Competition", "measures": [
        {"id": "shops_per_10k_residents", "label": "Shops per 10,000 residents", "better": "lower", "shrunk": False},
        {"id": "strong_leaders", "label": "Strong leaders", "better": "lower", "shrunk": False}]},
    {"id": "room", "label": "Room to stand out", "measures": [
        {"id": "share_not_open_late", "label": "Share of shops not open past 10 PM on weeknights", "better": "higher", "shrunk": True},
        {"id": "share_well_known_below_typical", "label": "Share of well-known shops rated below typical", "better": "higher",
         "shrunk": True}]},
]
GROUP_IDS = [g["id"] for g in GROUPS]
MEASURE_IDS = [m["id"] for g in GROUPS for m in g["measures"]]
SHARE_IDS = [m["id"] for g in GROUPS for m in g["measures"] if m["shrunk"]]      # every share in the scores is shrunk
SHRUNK = "_shrunk"                     # a row holds the raw share under the measure's id and the shrunk one under id + SHRUNK
SHRINK_SHOPS = 5                       # the default weight; neighborhoods.measures passes settings.SCAN_SHARE_PRIOR_SHOPS
DEFAULT_WEIGHTS = {g: 1.0 for g in GROUP_IDS}
TOP_N = 2
STABILITY_DRAWS = 1_000
STABILITY_SEED = 20261213


def r4(x: float) -> float:
    """Round to four places, halves up: the same rule in rank.ts."""
    return math.floor(x * 10_000 + 0.5) / 10_000


def shrink(k: float | None, n: float | None, overall: float | None, weight: float = SHRINK_SHOPS) -> float | None:
    """A share of k in n shops, pulled toward the share across all scanned shops with the weight of `weight`
    shops: (k + weight x overall) / (n + weight). Three of four becomes much less than three quarters; thirty of
    forty hardly moves; none of none is the overall share. None when the overall share is unknown."""
    if overall is None:
        return None
    k, n = k or 0, n or 0
    if n + weight <= 0:
        return None
    return (k + weight * overall) / (n + weight)


def inputs(rows: list[dict]) -> list[dict]:
    """neighborhoods.measures() rows as rank() takes them: a name, whether the data is enough, and one number
    (or None) per measure. A share goes in shrunk (the row's id + "_shrunk"); the raw share stays in the table."""
    out = []
    for r in rows:
        leaders = r.get("strong_leaders")
        values = {m: r.get(m + SHRUNK) if m in SHARE_IDS else r.get(m) for m in MEASURE_IDS}
        values["strong_leaders"] = leaders.get("count") if isinstance(leaders, dict) else leaders
        out.append({"name": r["name"], "enough_data": bool(r.get("enough_data")), "values": values})
    return out


def z_scores(values: list[float | None]) -> list[float | None]:
    """Each value's distance from the average of the known values, in standard deviations (the spread of the
    values themselves, not an estimate for a wider population). 0 for all when they do not differ or there is
    one; None where the value is unknown."""
    known = [v for v in values if v is not None]
    if not known:
        return [None for _ in values]
    mean = sum(known) / len(known)
    spread = math.sqrt(sum((v - mean) * (v - mean) for v in known) / len(known))
    return [None if v is None else (0.0 if spread == 0 else (v - mean) / spread) for v in values]


def rank(measures: list[dict], weights: dict | None = None) -> list[dict]:
    """The ranked neighborhoods, best first: [{"name", "rank", "total", "scores": {group: score},
    "z": {measure: signed z-score or None}}]. Only rows with enough data are ranked. Equal weights by default;
    a weight of 0 switches a group off, and when every weight is 0 the weights are taken as equal.
    Equal totals share a rank, and are listed by name."""
    rows = [m for m in measures if m.get("enough_data")]
    w = {g: max(float((weights or DEFAULT_WEIGHTS).get(g) or 0.0), 0.0) for g in GROUP_IDS}
    if sum(w[g] for g in GROUP_IDS) == 0:
        w = dict(DEFAULT_WEIGHTS)
    signed: dict[str, list[float | None]] = {}
    for group in GROUPS:
        for m in group["measures"]:
            sign = 1.0 if m["better"] == "higher" else -1.0
            signed[m["id"]] = [None if z is None else sign * z for z in z_scores([r["values"].get(m["id"]) for r in rows])]
    out = []
    for i, r in enumerate(rows):
        scores, total, weight = {}, 0.0, 0.0
        for group in GROUPS:
            have = [signed[m["id"]][i] for m in group["measures"] if signed[m["id"]][i] is not None]
            score = sum(have) / len(have) if have else 0.0          # nothing known in a group: neutral, neither for nor against
            scores[group["id"]] = r4(score)
            total += w[group["id"]] * score
            weight += w[group["id"]]
        out.append({"name": r["name"], "total": r4(total / weight), "scores": scores,
                    "z": {m: (None if signed[m][i] is None else r4(signed[m][i])) for m in MEASURE_IDS}})
    out.sort(key=lambda x: (-x["total"], x["name"]))
    for i, x in enumerate(out):
        x["rank"] = out[i - 1]["rank"] if i and x["total"] == out[i - 1]["total"] else i + 1
    return out


def random_weights(rng: random.Random) -> dict:
    """One weighting drawn evenly from every way of splitting the weight among the groups."""
    draws = [rng.expovariate(1.0) for _ in GROUP_IDS]
    total = sum(draws)
    return {g: d / total for g, d in zip(GROUP_IDS, draws)}


def stability(measures: list[dict], draws: int = STABILITY_DRAWS, seed: int = STABILITY_SEED, top: int = TOP_N) -> dict:
    """How much the ranking depends on the weights: across `draws` random weightings (fixed seed, so it repeats),
    the share of times each ranked neighborhood lands in the top `top`. {"draws", "seed", "top", "ranked",
    "neighborhoods": {name: {"share", "times", "copy"}}}. Neighborhoods without enough data are not counted."""
    rng = random.Random(seed)
    names = [m["name"] for m in measures if m.get("enough_data")]
    times = {n: 0 for n in names}
    for _ in range(draws):
        for x in rank(measures, random_weights(rng)):
            if x["rank"] <= top:
                times[x["name"]] += 1
    return {"draws": draws, "seed": seed, "top": top, "ranked": len(names),
            "neighborhoods": {n: {"share": r4(times[n] / draws) if draws else None, "times": times[n],
                                  "copy": stability_copy(times[n] / draws if draws else 0.0, top)} for n in names}}


def stability_copy(share: float, top: int = TOP_N) -> str:
    """ "Top 2 in 7 of 10 slider settings": the share in tenths, halves up. A setting is one random weighting of the sliders."""
    return f"Top {top} in {tenths(share)} of 10 slider settings"


def tenths(share: float) -> int:
    """A share in tenths, halves up: 0.733 -> 7."""
    return int(math.floor(share * 10 + 0.5))
