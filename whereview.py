"""The "where to open" page's contract: WhereView. A neighborhood report stays one ReportView (viewmodel.py);
this is the page that compares neighborhoods, with its own schema (schema/where.schema.json).

build_where_view(run) takes a saved where run (where.py) and returns the pydantic WhereView. Fields are copied
by allowlist: what a model does not name does not reach the page. No place ids, no review text. The browser
gets what it needs to rank again when a person moves the weight sliders (each neighborhood's rank_values and
the groups), which web/lib/rank.ts turns into the same scores rank.py gives.

where_problems(view, run) is every reason not to publish: a take with a typed digit, jargon or a long
sentence; a number in a take that is not one of the run's facts; a default rank that rank.py does not give for
the view's own values; a ranked neighborhood without stability or an unranked one with a rank; geometry over
the size limit. tools/export_where.py refuses to write with any.
"""
from __future__ import annotations

import json
import os
import re
from typing import Literal, Optional

from pydantic import Field

import area
import facts as fact_book
import rank
import settings
import viewmodel as vm
import where as engine

Model = vm.Model
NOTE = "Based on public listings and ratings. A snapshot, not an endorsement or criticism."
# shown under a neighborhood drawn from a regional center, in the owner's words (the scan's own label is engine talk)
CENTER_NOTE = "Drawn from the City's center outline, a rougher boundary."
MAX_GEOMETRY_BYTES = 50_000
COORD_DECIMALS = 5
SAMPLES = os.path.join(area.ROOT, "samples")
vm.COST_STEPS.setdefault("where_takes", "Writing the neighborhood takes")


class WhereShop(Model):
    """A shop the scan lists in the neighborhood. Public listing fields only."""
    name: str
    rating: Optional[float] = Field(description="Google's rating. Null when Google lists the shop without one.")
    review_count: Optional[int]
    lat: float
    lng: float
    on_boundary_street: bool = Field(description="True when the shop is within the buffer of the polygon's edge, not inside it.")


class Coverage(Model):
    """How the neighborhood was searched, and whether its count is complete."""
    zoom: int
    pages: int
    shops_per_page: list[int] = Field(description="Per page of results: shops of this kind in the area.")
    complete: bool
    sentence: str


class Licenses(Model):
    """New drink-shop licenses in the ZIP codes the neighborhood's shops sit in. ZIP-level: context, never scored."""
    level: Literal["ZIP"]
    zips: list[str]
    total: int
    tea: int
    coffee_or_juice: int
    unclear: int
    note: str


class WhereMeasures(Model):
    shop_count: Optional[int]
    rated_shops: Optional[int]
    median_rating: Optional[float]
    strong_leaders: Optional[int]
    strong_leader_names: list[str]
    well_known_shops: Optional[int]
    well_known_below_typical: Optional[int]
    open_past_10pm_weeknights: Optional[int]
    shops_with_hours: Optional[int]
    share_not_open_late: Optional[float] = Field(description="Raw share of shops with posted hours that are not open past 10 PM on a weeknight.")
    share_not_open_late_shrunk: Optional[float] = Field(description="The same share pulled toward the share across all scanned shops: what the score uses.")
    share_well_known_below_typical: Optional[float] = Field(description="Raw share of well-known shops rated below typical. Null with no well-known shop.")
    share_well_known_below_typical_shrunk: Optional[float] = Field(description="The same share, shrunk: what the score uses.")
    residents: Optional[int]
    median_age: Optional[float] = Field(description="The youth measure: lower is younger.")
    shops_per_10k_residents: Optional[float]
    per_capita_income: Optional[float] = Field(description="Context: not in the score.")
    households_100k_share: Optional[float] = Field(description="Context: not in the score.")
    new_licenses: Optional[Licenses]


class WhereScores(Model):
    """Signed z-scores averaged within each group: higher is a better place to open. Equal weights."""
    total: float
    people: float
    competition: float
    room: float


def plain_source(name: str | None) -> str:
    """The scan's own name for its source, in plain words: a scan saved before R5 says "centroid"."""
    return (name or "Google Maps (SerpApi)").replace("searched at each neighborhood's centroid", "searched from the middle of each neighborhood")


class Stability(Model):
    share: float = Field(description="Share of random slider settings in which the neighborhood lands in the top 2.")
    times: int
    draws: int
    text: str = Field(description='Ready to show, e.g. "Top 2 in 7 of 10 slider settings".')
    tenths: int = Field(ge=0, le=10, description="The share in tenths, halves up: the 7 in the text. For the ten marks.")
    short: str = Field(description='For a table cell under the column head: "7 of 10".')
    detail: str = Field(description="For the tooltip: how many random settings of the three sliders were tried, and how many it led.")


Geometry = vm.Geometry      # one shape for both contracts: the report's area outline and a neighborhood's polygon


class Point(Model):
    lat: float
    lng: float


class WhereNeighborhood(Model):
    name: str = Field(description="As the City's layer names it.")
    asked_as: Optional[str] = Field(description="The name on the scan list, when it differs.")
    polygon_label: Optional[str] = Field(description="A plain note, set when the polygon is a center, not a reporting area.")
    geometry: Geometry
    centroid: Point
    enough_data: bool
    not_enough_data: list[str] = Field(description="Why the neighborhood is not ranked. Empty when it is.")
    how_sure: Optional[Literal["Fair", "Thin"]] = Field(description="Thin with fewer than eight shops: its shares rest on a handful.")
    measures: WhereMeasures
    rank_values: dict[str, Optional[float]] = Field(description="One number per scored measure, for rank() in the browser.")
    scores: Optional[WhereScores] = Field(description="Null when the neighborhood is not ranked.")
    rank_default: Optional[int] = Field(description="Place in the ranking with equal weights. Null when not ranked.")
    stability: Optional[Stability]
    take: str
    full_report_slug: Optional[str] = Field(description="The sample report for this neighborhood, when there is one.")
    coverage: Coverage
    shops: list[WhereShop]


class ScoredMeasure(Model):
    id: str
    label: str
    better: Literal["higher", "lower"]
    shrunk: bool = Field(description="True for a share: the score uses the shrunk share, the table shows the raw one.")


class OverallShare(Model):
    """A share across all scanned shops: what a neighborhood's own share is pulled toward."""
    id: str
    count: int
    of: int
    share: Optional[float]


class ShareShrink(Model):
    weight_shops: int = Field(description="The overall share counts as this many shops: (count + weight x overall) / (shops + weight).")
    overall: list[OverallShare]
    note: str


class WeightGroup(Model):
    id: str
    label: str
    weight_default: float
    measures: list[ScoredMeasure]


class ThinAbove(Model):
    """A neighborhood that ranks above the best fit but rests on a handful of shops."""
    name: str
    rank: int
    shop_count: Optional[int]


class BestFit(Model):
    """Picked in code: the highest-ranked neighborhood rated Fair or better. Claude words why."""
    name: str
    why: str
    picked_by: str
    ranks_above_but_thin: list[ThinAbove]


class WhereView(Model):
    """Which neighborhood to open in: measures, scores, a default ranking, and one take per neighborhood."""
    concept: str
    question: str
    as_of: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    note: str
    neighborhoods: list[WhereNeighborhood]
    ranked: int
    not_ranked: list[str]
    weights_default: dict[str, float]
    groups: list[WeightGroup]
    share_shrink: ShareShrink
    thin_under_shops: int
    stability_note: str
    stability_column: str = Field(description='The table\'s column head for steadiness, e.g. "Top 2, of 10 settings".')
    measure_notes: list[str] = Field(description="What each column of the comparison counts, with the cut-offs the engine used.")
    best_fit: Optional[BestFit] = Field(description="Null when no ranked neighborhood is rated Fair or better.")
    no_best_fit: Optional[str] = Field(description="What the page says instead when there is no best fit.")
    limit: str
    method_notes: list[str]
    sources: list[vm.DataSource]
    cost: vm.CostReceipt


def report_slug(concept: str, name: str, samples_dir: str | None = None) -> str | None:
    """The slug of the full sample report for this concept and neighborhood, when samples/ has one."""
    slug = re.sub(r"[^a-z0-9]+", "-", f"{concept} {name}".lower()).strip("-")
    return slug if os.path.exists(os.path.join(samples_dir or SAMPLES, f"{slug}.report.json")) else None


def geometry(layer: dict) -> Geometry:
    """The polygon the scan used, from the trimmed City layer in data/, coordinates to COORD_DECIMALS places."""
    return vm.outline(layer["layer_name"], kind=layer["layer_type"])


def build_where_view(run: dict, samples_dir: str | None = None) -> WhereView:
    out, words = run["measures"], run["takes"]["filled"]
    ranked = {x["name"]: x for x in run["ranking"]}
    stab = run["stability"]
    values = {r["name"]: r["values"] for r in run["rank_inputs"]}
    hoods = []
    for r in out["rows"]:
        name, layer, search = r["name"], run["layers"][r["name"]], r.get("search") or {}
        x, top = ranked.get(name), stab["neighborhoods"].get(name)
        lic, late = r.get("new_licenses"), r.get("open_past_10pm_weeknights") or {}
        hoods.append(WhereNeighborhood(
            name=name, asked_as=r.get("asked") if r.get("asked") and r.get("asked") != name else None,
            polygon_label=CENTER_NOTE if r.get("layer_label") else None, geometry=geometry(layer), centroid=Point(**layer["centroid"]),
            enough_data=bool(r["enough_data"]), how_sure=r.get("how_sure"),
            not_enough_data=[vm.cap(re.sub(r"\bonly 1 of its shops have\b", "only 1 of its shops has", w)) + "." for w in r["not_enough_data"]],
            measures=WhereMeasures(
                shop_count=r["shop_count"], rated_shops=r["rated_shops"], median_rating=r["median_rating"],
                strong_leaders=(r.get("strong_leaders") or {}).get("count"), strong_leader_names=(r.get("strong_leaders") or {}).get("names") or [],
                well_known_shops=r.get("well_known_shops"), well_known_below_typical=(r.get("well_known_below_typical") or {}).get("count"),
                open_past_10pm_weeknights=late.get("shops"), shops_with_hours=late.get("shops_with_hours"),
                share_not_open_late=r.get("share_not_open_late"), share_not_open_late_shrunk=r.get("share_not_open_late_shrunk"),
                share_well_known_below_typical=r.get("share_well_known_below_typical"),
                share_well_known_below_typical_shrunk=r.get("share_well_known_below_typical_shrunk"),
                residents=r["residents"], median_age=r["median_age"], shops_per_10k_residents=r["shops_per_10k_residents"],
                per_capita_income=r["per_capita_income"], households_100k_share=r["households_100k_share"],
                new_licenses=None if not lic else Licenses(level="ZIP", zips=lic["zips"], total=lic["total"], tea=lic["tea"],
                                                           coffee_or_juice=lic["coffee_or_juice"], unclear=lic["unclear"],
                                                           note="Counted in the ZIP codes the shops sit in, not the neighborhood itself.")),
            rank_values=values[name],
            scores=None if not x else WhereScores(total=x["total"], **x["scores"]),
            rank_default=None if not x else x["rank"],
            stability=None if not top else Stability(
                share=top["share"], times=top["times"], draws=stab["draws"], text=rank.stability_copy(top["share"], stab["top"]),
                tenths=rank.tenths(top["share"]), short=f"{rank.tenths(top['share'])} of 10",
                detail=(f"We tried {stab['draws']:,} random settings of the three sliders. "
                        f"It landed in the top {stab['top']} in {top['times']:,} of them.")),
            take=words["takes"][name], full_report_slug=report_slug(run["concept"], r.get("asked") or name, samples_dir),
            coverage=Coverage(zoom=search.get("zoom") or 0, pages=len(search.get("pages") or []),
                              shops_per_page=[p["of_kind_in_area"] for p in search.get("pages") or []], complete=bool(r["complete"]),
                              sentence=("The count is complete: " if r["complete"] else "The count is not complete: ") + r["coverage"] + "."),
            shops=[WhereShop(name=s["name"], rating=s.get("rating"), review_count=s.get("review_count"), lat=s["lat"], lng=s["lng"],
                             on_boundary_street=s.get("where") == "boundary street") for s in r.get("shops") or []]))
    src, lic_src = area.source(), (run.get("scan") or {}).get("licenses") or {}
    groups = [WeightGroup(id=g["id"], label=g["label"], weight_default=run["weights_default"][g["id"]],
                          measures=[ScoredMeasure(**m) for m in g["measures"]]) for g in rank.GROUPS]
    receipt = run.get("cost_receipt") or {}
    lines = [vm.CostLine(step=vm.COST_STEPS.get(x["stage"], vm.cap(x["stage"].replace("_", " "))), model=vm.model_name(x["model"]), calls=x["calls"],
                         input_tokens=x["input_tokens"], output_tokens=x["output_tokens"], cost_usd=x.get("cost_usd"))
             for x in receipt.get("stages") or []]
    whole = bool(receipt.get("measured"))
    cost_note = ("What this scan's call to Claude cost at API list prices, from the token counts Anthropic reported. "
                 "Thinking is billed as output and is included." if whole else
                 "What Claude's step would cost at list prices, asked once. "
                 + ("Tokens are estimated from the length of the text. " if receipt.get("tokens_estimated") else "")
                 + "Thinking is billed as output and is not counted, so a real run costs more.")
    pick = engine.pick_best_fit(out["rows"], run["ranking"])
    best = None
    if pick and words.get("best_fit"):
        best = BestFit(name=pick["name"], why=words["best_fit"]["why"],
                       picked_by="The highest-ranked neighborhood with Fair or better evidence.",
                       ranks_above_but_thin=[ThinAbove(**t) for t in pick["thin_above"]])
    overall = out.get("overall_shares") or {}
    weight = next((v["weight_shops"] for v in overall.values()), settings.SCAN_SHARE_PRIOR_SHOPS)
    return WhereView(
        concept=run["concept"], question=f"Where in Seattle should I open a {run['concept']} shop?", as_of=run["as_of"], note=NOTE,
        neighborhoods=hoods, ranked=len(ranked), not_ranked=[r["name"] for r in out["rows"] if not r["enough_data"]],
        weights_default=run["weights_default"], groups=groups,
        share_shrink=ShareShrink(
            weight_shops=weight, overall=[OverallShare(id=k, count=v["count"], of=v["of"], share=v["share"]) for k, v in overall.items()],
            note="A share from few shops is pulled toward the share across all scanned shops. The table shows the raw share."),
        thin_under_shops=settings.SCAN_THIN_SHOPS,
        stability_column=f"Top {stab['top']}, of 10 settings",
        stability_note=(f"We tried {stab['draws']:,} random settings of the three sliders. "
                        f"A steady neighborhood lands in the top {stab['top']} in most of them."),
        measure_notes=[
            "Typical rating: the middle shop's Google rating.",
            "Median age: half the residents are younger than this, half are older.",
            "Well known: more Google reviews than the typical scanned shop.",
            f"Strong leaders: well-known shops rated {settings.LEADER_MIN_RATING:g} or higher.",
            "Open late: open past 10 PM on a weeknight, of shops with posted hours.",
            f"Rated below typical: of the well-known shops, those rated under {settings.BELOW_TYPICAL_RATING:g}.",
            f"Top {stab['top']}, of 10 slider settings: how often it lands in the top {stab['top']} when the sliders move.",
        ],
        best_fit=best, no_best_fit=None if best else engine.NO_BEST_FIT, limit=words["limit"],
        method_notes=[
            "Each measure is compared across the ranked neighborhoods, then averaged within its group. Equal weights by default.",
            "Shops count by their main Google listing, or by a name that says what they sell.",
            f"Cafes, restaurants and donut shops that sell {run['concept']} on the side are not counted.",
            "It must sit inside the neighborhood or on a boundary street.",
            "Shares are pulled toward the share across all scanned shops, so a handful of shops cannot swing the ranking.",
            "A neighborhood with fewer than eight shops is marked Thin. It can rank, but it is never the best fit.",
            "The best fit is the highest-ranked neighborhood with Fair or better evidence.",
            "A neighborhood needs a complete count and three rated shops to be ranked. The others are shown, not ranked.",
            "The youth measure is median age. The City layer has no college enrollment or age band for young adults.",
            "Income and new business licenses are context. They are not in the score.",
            "Residents are counted, not workers or visitors.",
        ],
        sources=[vm.DataSource(name=plain_source((run.get("scan") or {}).get("source")), url=None, fetched_at=run["as_of"]),
                 vm.DataSource(name=f"{src.get('title')} (ACS {src.get('acs_vintage')})", url=src.get("source_url"), fetched_at=src.get("downloaded")),
                 vm.DataSource(name=lic_src.get("source") or "Seattle open data: business licenses", url=lic_src.get("url"),
                               fetched_at=lic_src.get("fetched_at"))],
        cost=vm.CostReceipt(available=bool(lines), label=vm.COST_LABEL_MEASURED if whole else vm.COST_LABEL, measured=whole, note=cost_note if lines else "Not recorded for this run.", lines=lines,
                            input_tokens=receipt.get("input_tokens") or 0, output_tokens=receipt.get("output_tokens") or 0,
                            total_usd=receipt.get("total_usd") if lines else None))


def copy_lines(data: dict):
    """(path, text) for every line of copy on the page that Claude or a template wrote."""
    for i, n in enumerate(data["neighborhoods"]):
        yield f"$.neighborhoods[{i}].take", n["take"]
        yield f"$.neighborhoods[{i}].coverage.sentence", n["coverage"]["sentence"]
        if n.get("polygon_label"):
            yield f"$.neighborhoods[{i}].polygon_label", n["polygon_label"]
        for j, w in enumerate(n["not_enough_data"]):
            yield f"$.neighborhoods[{i}].not_enough_data[{j}]", w
    if data.get("best_fit"):
        yield "$.best_fit.why", data["best_fit"]["why"]
    if data.get("no_best_fit"):
        yield "$.no_best_fit", data["no_best_fit"]
    yield "$.limit", data["limit"]
    yield "$.stability_note", data["stability_note"]
    yield "$.share_shrink.note", data["share_shrink"]["note"]
    for i, text in enumerate(data["measure_notes"]):
        yield f"$.measure_notes[{i}]", text
    for i, text in enumerate(data["method_notes"]):
        yield f"$.method_notes[{i}]", text


def where_problems(view: WhereView | dict, run: dict) -> list[str]:
    """Every reason not to publish this view. Empty list = fit to show."""
    data = view.model_dump(mode="json") if isinstance(view, WhereView) else view
    out = list(engine.take_problems(run["takes"]["answer"], run["facts"], run["measures"], run["ranking"]))
    for path, text in copy_lines(data):
        for word, rx in vm.BANNED:
            if re.search(rx, text, re.I):
                out.append(f"{path}: jargon '{word}'")
        for s in vm.sentences(text):
            if len(s.split()) > vm.MAX_SENTENCE_WORDS:
                out.append(f"{path}: sentence has {len(s.split())} words (max {vm.MAX_SENTENCE_WORDS}): {s[:60]}...")
    # every number in Claude's words is one of the run's facts, as Python printed it
    by_topic: dict[str, set[str]] = {}
    for x in run["facts"]:
        by_topic.setdefault(x["about"], set()).update(re.findall(r"\d[\d,.]*\d|\d", x["text"]))
    shared = by_topic.get("all neighborhoods", set())
    words = [(f"take for {n['name']}", n["take"], n["name"]) for n in data["neighborhoods"]]
    best = data.get("best_fit")
    lent: set[str] = set()                      # the shop counts of Thin neighborhoods that rank above the best fit
    if best:
        words.append(("best_fit.why", best["why"], best["name"]))
        for t in best["ranks_above_but_thin"]:
            lent |= {x["text"] for x in run["facts"] if x["id"] == f"{engine.slug(t['name'])}_shops"}
    words.append(("limit", data["limit"], None))
    for where, text, name in words:
        allowed = shared | by_topic.get(name, set()) if name else set().union(*by_topic.values())
        if where == "best_fit.why":
            allowed = allowed | lent
        stray = [n for n in re.findall(r"\d[\d,.]*\d|\d", text) if n not in allowed]
        if stray:
            out.append(f"{where}: numbers that are not this run's facts: {stray}")
    # the default ranking is what rank.py gives for the view's own values
    again = {x["name"]: x for x in rank.rank([{"name": n["name"], "enough_data": n["enough_data"], "values": n["rank_values"]}
                                              for n in data["neighborhoods"]], data["weights_default"])}
    for n in data["neighborhoods"]:
        x = again.get(n["name"])
        if n["enough_data"]:
            if not x or n["rank_default"] != x["rank"] or (n["scores"] or {}).get("total") != x["total"]:
                out.append(f"{n['name']}: its default rank or score is not what rank.py gives for its values")
            if not n["stability"]:
                out.append(f"{n['name']}: ranked without a stability count")
        elif n["rank_default"] is not None or n["scores"] is not None or n["stability"] is not None:
            out.append(f"{n['name']}: not enough data, yet it carries a rank, a score or a stability count")
        for m in rank.SHARE_IDS:            # the score uses the shrunk share, and the shrunk share is the formula's
            if n["rank_values"].get(m) != n["measures"].get(m + rank.SHRUNK):
                out.append(f"{n['name']}: {m} is ranked on a value that is not its shrunk share")
        count = n["measures"].get("shop_count")
        if count is not None and (n.get("how_sure") == "Thin") != (count < data["thin_under_shops"]):
            out.append(f"{n['name']}: {count} shops, yet how_sure is {n.get('how_sure')}")
    for m, (k_id, n_id) in {"share_not_open_late": (None, "shops_with_hours"),
                            "share_well_known_below_typical": ("well_known_below_typical", "well_known_shops")}.items():
        total = next((o for o in data["share_shrink"]["overall"] if o["id"] == m), None)
        for n in data["neighborhoods"]:
            ms = n["measures"]
            if total is None or ms.get(n_id) is None:
                continue
            k = ms[k_id] if k_id else ms[n_id] - (ms.get("open_past_10pm_weeknights") or 0)
            want = rank.shrink(k, ms[n_id], total["share"], data["share_shrink"]["weight_shops"])
            if want is not None and abs((ms.get(m + rank.SHRUNK) or 0) - want) > 0.0001:
                out.append(f"{n['name']}: {m}{rank.SHRUNK} is not (count + weight x overall) / (shops + weight)")
    # the best fit is the one the code picks from the view's own ranking and chips: never a Thin neighborhood
    pick = engine.pick_best_fit([{"name": n["name"], "how_sure": n.get("how_sure"), "shop_count": n["measures"].get("shop_count")}
                                 for n in data["neighborhoods"]], list(again.values()))
    if (best or {}).get("name") != (pick or {}).get("name"):
        out.append(f"best_fit: the view says {(best or {}).get('name')!r}, the code picks {(pick or {}).get('name')!r}")
    if best and pick:
        if [t["name"] for t in best["ranks_above_but_thin"]] != [t["name"] for t in pick["thin_above"]]:
            out.append("best_fit: ranks_above_but_thin is not what the ranking gives")
        for t in pick["thin_above"]:
            if not re.search(rf"\b{re.escape(t['name'])}\b", best["why"]):
                out.append(f"best_fit: {t['name']} ranks above it but is Thin, and the why does not say so")
    if not best and not data.get("no_best_fit"):
        out.append("no best fit, and no line saying the scan needs more shops")
    size = len(json.dumps([n["geometry"] for n in data["neighborhoods"]], separators=(",", ":")))
    if size > MAX_GEOMETRY_BYTES:
        out.append(f"geometry is {size:,} bytes in all (max {MAX_GEOMETRY_BYTES:,})")
    if data.get("note") != NOTE:
        out.append("note missing or changed")
    return out
