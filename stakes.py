"""Stars at stake: how many stars a complaint on a theme goes with. Plain Python, standard library only.

  1. review_table(): one row per tagged review in the run (all of them, not only the recent window): stars,
     shop, source, date, and per theme a complained flag and a praised flag. How much a complaint costs moves
     slowly, so older reviews are useful here; where shops fall short today is measured on the window.
  2. estimate(): stars regressed on the theme flags, with shop fixed effects (each shop is compared with
     itself, so a shop that is simply better or worse does not colour the answer) and a source term (Google
     and Yelp rate differently). The theme flags are ridge-regularized. A bootstrap (resampling reviews
     within each shop, fixed seed) gives a 90% range.
  3. A complaint or praise effect is reported only with settings.STAKE_MIN_MENTIONS reviews behind it.
  4. group_of(): Win here (a complaint costs stars and shops here draw repeat complaints), Must match
     (it costs stars, shops here mostly get it right), Low stakes (the rest).

The numbers describe what goes together in these reviews. They are not proof that fixing a theme adds stars.
The review table holds one row per review, so it is never written to a run's signals or to a public sample.
"""
from __future__ import annotations

import random
from datetime import datetime

import settings

GROUPS = ("Win here", "Must match", "Low stakes")
# Labels a saved run may still carry, with what they are called now (old, new), most specific first. A re-score
# reads a saved Claude stage's inputs through these, so a renamed label alone never marks the stage stale.
RENAMED_LABELS = (("a theme is in Fix first:", "a theme is in the Win here group:"),
                  ("no theme is in Fix first", "no theme is in the Win here group"),
                  ("Fix first", "Win here"))
NOT_ENOUGH = "Not enough data"


# ---------- 1. the review-level table ----------

def review_table(profiles: list[dict], themes: list[str]) -> list[dict]:
    """One row per tagged review with a star rating, from every read shop given."""
    rows = []
    for p in profiles:
        name = (p.get("place") or {}).get("name")
        for t in (p.get("analysis") or {}).get("review_tags") or []:
            if t.get("rating") is None:
                continue
            neg, pos = set(t.get("neg") or []), set(t.get("pos") or [])
            try:
                day = datetime.fromisoformat((t.get("iso_date") or "").replace("Z", "+00:00")).date().isoformat()
            except ValueError:
                day = None
            rows.append({"shop": name, "source": t.get("source") or "google", "date": day, "stars": float(t["rating"]),
                         "complained": {th: th in neg for th in themes}, "praised": {th: th in pos for th in themes}})
    return rows


# ---------- 2. the fit ----------

def design(table: list[dict], themes: list[str]) -> dict:
    """Sparse design: a column per (theme, complained) and (theme, praised) flag that occurs at all, then a
    column per review source other than the first. Shop effects are handled in fit(), not as columns."""
    columns, penalized = [], []
    for th in themes:
        for kind in ("complained", "praised"):
            if any(r[kind][th] for r in table):
                columns.append((kind, th))
                penalized.append(True)
    sources = sorted({r["source"] for r in table})
    for s in sources[1:]:
        columns.append(("source", s))
        penalized.append(False)
    index = {c: i for i, c in enumerate(columns)}
    rows = []
    for r in table:
        idx = [index[(kind, th)] for th in themes for kind in ("complained", "praised") if (kind, th) in index and r[kind][th]]
        if ("source", r["source"]) in index:
            idx.append(index[("source", r["source"])])
        rows.append(idx)
    shops = sorted({r["shop"] for r in table}, key=str)
    return {"columns": columns, "penalized": penalized, "rows": rows, "y": [r["stars"] for r in table],
            "shop": [shops.index(r["shop"]) for r in table], "shops": shops, "baseline_source": sources[0] if sources else None}


def _solve(a: list[list[float]], b: list[float]) -> list[float]:
    """Gaussian elimination with partial pivoting, for the small positive-definite systems fit() builds."""
    n = len(b)
    m = [row[:] + [b[i]] for i, row in enumerate(a)]
    for col in range(n):
        pivot = max(range(col, n), key=lambda r: abs(m[r][col]))
        m[col], m[pivot] = m[pivot], m[col]
        head = m[col][col]
        for r in range(col + 1, n):
            f = m[r][col] / head
            if f:
                row, top = m[r], m[col]
                for c in range(col, n + 1):
                    row[c] -= f * top[c]
    x = [0.0] * n
    for i in range(n - 1, -1, -1):
        x[i] = (m[i][n] - sum(m[i][c] * x[c] for c in range(i + 1, n))) / m[i][i]
    return x


def fit(d: dict, weights: list[int] | None = None, ridge: float | None = None, fixed_effects: bool = True) -> list[float]:
    """Ridge coefficients for the design's columns. With fixed_effects, every review is measured against its
    own shop's average (the within transformation); without, against one overall average. weights: how many
    times each review counts (a bootstrap resample)."""
    lam = settings.STAKE_RIDGE if ridge is None else ridge
    p = len(d["columns"])
    a = [[0.0] * p for _ in range(p)]
    b = [0.0] * p
    groups = len(d["shops"]) if fixed_effects else 1
    s = [[0.0] * p for _ in range(groups)]          # per shop: sum of each column
    w_sum, y_sum = [0.0] * groups, [0.0] * groups
    for i, idx in enumerate(d["rows"]):
        w = 1 if weights is None else weights[i]
        if not w:
            continue
        g, y = (d["shop"][i] if fixed_effects else 0), d["y"][i]
        w_sum[g] += w
        y_sum[g] += w * y
        sg = s[g]
        for j in idx:
            row = a[j]
            for k in idx:
                row[k] += w
            b[j] += w * y
            sg[j] += w
    for g in range(groups):                          # subtract the shop means: X'X - sum_g n_g * mean_g mean_g'
        if not w_sum[g]:
            continue
        nz = [j for j in range(p) if s[g][j]]
        for j in nz:
            f = s[g][j] / w_sum[g]
            row = a[j]
            for k in nz:
                row[k] -= f * s[g][k]
            b[j] -= f * y_sum[g]
    for j in range(p):
        a[j][j] += max(lam, 1e-6) if d["penalized"][j] else 1e-6     # always solvable, even if a flag is absent
    return _solve(a, b)


def quantile(sorted_values: list[float], q: float) -> float:
    pos = q * (len(sorted_values) - 1)
    lo = int(pos)
    hi = min(lo + 1, len(sorted_values) - 1)
    return sorted_values[lo] + (sorted_values[hi] - sorted_values[lo]) * (pos - lo)


def estimate(table: list[dict], themes: list[str], ridge: float | None = None, draws: int | None = None,
             seed: int | None = None, fixed_effects: bool = True) -> dict:
    """Coefficients with a 90% bootstrap range: {(kind, theme): {"value", "low", "high"}} plus the source terms.
    The bootstrap resamples reviews within each shop, so every shop keeps its size in every resample."""
    draws = settings.STAKE_BOOTSTRAP if draws is None else draws
    rng = random.Random(settings.STAKE_SEED if seed is None else seed)
    d = design(table, themes)
    if not d["columns"]:
        return {"columns": {}, "tagged_reviews": len(table), "shops": len(d["shops"]), "resamples": 0}
    point = fit(d, None, ridge, fixed_effects)
    by_shop: dict[int, list[int]] = {}
    for i, g in enumerate(d["shop"]):
        by_shop.setdefault(g, []).append(i)
    samples = [[] for _ in d["columns"]]
    for _ in range(draws):
        weights = [0] * len(table)
        for members in by_shop.values():
            for i in rng.choices(members, k=len(members)):
                weights[i] += 1
        for j, v in enumerate(fit(d, weights, ridge, fixed_effects)):
            samples[j].append(v)
    out = {}
    for j, col in enumerate(d["columns"]):
        vals = sorted(samples[j])
        out[col] = {"value": point[j], "low": quantile(vals, 0.05) if vals else point[j],
                    "high": quantile(vals, 0.95) if vals else point[j]}
    return {"columns": out, "tagged_reviews": len(table), "shops": len(d["shops"]), "resamples": draws,
            "baseline_source": d["baseline_source"]}


# ---------- 3. per theme ----------

def _shops_agreeing(table: list[dict], kind: str, theme: str) -> tuple[int, int]:
    """Shops with 2+ flagged reviews, and how many of them show the expected direction on their own:
    complaining reviews rate lower than the shop's other reviews (praising ones higher)."""
    agree = total = 0
    for shop in {r["shop"] for r in table}:
        mine = [r for r in table if r["shop"] == shop]
        flagged = [r["stars"] for r in mine if r[kind][theme]]
        others = [r["stars"] for r in mine if not r[kind][theme]]
        if len(flagged) < 2 or not others:
            continue
        total += 1
        gap = sum(flagged) / len(flagged) - sum(others) / len(others)
        agree += gap < 0 if kind == "complained" else gap > 0
    return agree, total


def group_of(stars_lost: float | None, gap: float, stake_min: float | None = None, gap_min: float | None = None) -> str:
    """Win here: stars at stake >= stake_min and gap >= gap_min. Must match: stars at stake >= stake_min,
    gap below gap_min. Low stakes: the rest. No estimate, no group."""
    stake_min = settings.STAKE_MIN_STARS if stake_min is None else stake_min
    gap_min = settings.GAP_MIN_SHARE if gap_min is None else gap_min
    if stars_lost is None:
        return NOT_ENOUGH
    if stars_lost + 1e-9 < stake_min:
        return "Low stakes"
    return "Win here" if gap + 1e-9 >= gap_min else "Must match"


def sensitivity(stars_lost: float | None, gap: float) -> dict:
    """The theme's group if each threshold moved by SENSITIVITY_STEP either way, and whether any move changes it."""
    step, stake, share = settings.SENSITIVITY_STEP, settings.STAKE_MIN_STARS, settings.GAP_MIN_SHARE
    base = group_of(stars_lost, gap)
    moves = {f"stars threshold {stake - step:.2g}": group_of(stars_lost, gap, stake - step, share),
             f"stars threshold {stake + step:.2g}": group_of(stars_lost, gap, stake + step, share),
             f"gap threshold {share - step:.2g}": group_of(stars_lost, gap, stake, share - step),
             f"gap threshold {share + step:.2g}": group_of(stars_lost, gap, stake, share + step)}
    changes = {k: v for k, v in moves.items() if v != base}
    return {"stable": not changes, "changes": changes}


def stars_at_stake(profiles: list[dict], themes: list[str], gaps: dict[str, tuple[int, int]]) -> dict:
    """Per theme: stars lost with a complaint and the lift from praise (each with a 90% range and n), the gap
    (share of read shops with repeat complaints, from the window), the group, and how sensitive it is.
    gaps: {theme: (shops with repeat complaints, read shops)}."""
    table = review_table(profiles, themes)
    est = estimate(table, themes)
    need = settings.STAKE_MIN_MENTIONS
    out = []
    for th in themes:
        n_neg = sum(1 for r in table if r["complained"][th])
        n_pos = sum(1 for r in table if r["praised"][th])
        neg, pos = est["columns"].get(("complained", th)), est["columns"].get(("praised", th))
        k, shops = gaps.get(th, (0, 0))
        gap = k / shops if shops else 0.0
        row = {"theme": th, "complaints": n_neg, "praise_mentions": n_pos,
               "stars_lost": None, "stars_lost_range_90": None, "shops_agreeing": None, "shops_compared": None,
               "praise_lift": None, "praise_lift_range_90": None, "praise_shops_agreeing": None, "praise_shops_compared": None,
               "gap": {"shops_with_repeat_complaints": k, "shops_read": shops, "share": round(gap, 2)}}
        if neg and n_neg >= need:      # a complaint coefficient is negative when complaints go with fewer stars
            row["stars_lost"] = round(-neg["value"], 2)
            row["stars_lost_range_90"] = {"low": round(-neg["high"], 2), "high": round(-neg["low"], 2)}
            row["shops_agreeing"], row["shops_compared"] = _shops_agreeing(table, "complained", th)
        if pos and n_pos >= need:
            row["praise_lift"] = round(pos["value"], 2)
            row["praise_lift_range_90"] = {"low": round(pos["low"], 2), "high": round(pos["high"], 2)}
            row["praise_shops_agreeing"], row["praise_shops_compared"] = _shops_agreeing(table, "praised", th)
        row["group"] = group_of(row["stars_lost"], gap)
        row["sensitivity"] = sensitivity(row["stars_lost"], gap) if row["stars_lost"] is not None else None
        out.append(row)
    rank = {g: i for i, g in enumerate(GROUPS + (NOT_ENOUGH,))}
    out.sort(key=lambda r: (rank[r["group"]], -(r["stars_lost"] or 0), -r["complaints"]))
    sources = {col[1]: {"stars": round(v["value"], 2), "range_90": {"low": round(v["low"], 2), "high": round(v["high"], 2)}}
               for col, v in est["columns"].items() if col[0] == "source"}
    return {
        "method": "stars regressed on theme flags with shop fixed effects and a source term; ridge on the theme "
                  "flags; 90% range from a bootstrap within shops",
        "basis": "every tagged review in the run (not only the recent window)",
        "tagged_reviews": est["tagged_reviews"], "shops": est["shops"], "settings": settings.snapshot(),
        "source_terms": {"baseline": est.get("baseline_source"), "others": sources},
        "themes": out,
        "groups": {g: [r["theme"] for r in out if r["group"] == g] for g in GROUPS + (NOT_ENOUGH,)},
    }
