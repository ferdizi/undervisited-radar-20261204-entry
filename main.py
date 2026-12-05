#!/usr/bin/env python3
"""Undervisited Radar: rank the next Roblox breakout.

Reads one snapshot ({"snapshot_date", "games": [...]}) from
$MAKEFUN_INPUT_DIR/<id>.in (falling back to /input, then argv) and writes
{"ranked": [...]} to $MAKEFUN_OUTPUT_DIR/<id>.out (falling back to /output).

Ranking idea, in brief: eligible games (visits < 25000) are split into
steady growers (age > 5 days) and young launches (age <= 5). Growers are
scored on despiked momentum: a linear slope term, a level term against the
snapshot median, a favorites-share term, and a strong recent log-slope
term, with a veto for stopped growth and a penalty for post-peak decay.
Young launches are scored in their own pool, one slot per age band.
The week's kind (viral / normal / quiet / dead) is read from the platform
drift of the big ineligible games, and the list length follows it: a dead
week is answered with an empty list.
"""

import json
import math
import os
import sys

ELIGIBLE_MAX = 25000
BREAKOUT_TARGET = 100000


def median(xs):
    ys = sorted(xs)
    n = len(ys)
    if n == 0:
        return 0.0
    if n % 2:
        return float(ys[n // 2])
    return (ys[n // 2 - 1] + ys[n // 2]) / 2.0


def _lin_slope(xs):
    """Least-squares slope of xs against its index (0..len-1)."""
    n = len(xs)
    if n < 2:
        return 0.0
    mx = (n - 1) / 2.0
    my = sum(xs) / n
    num = 0.0
    den = 0.0
    for i, x in enumerate(xs):
        dx = i - mx
        num += dx * (x - my)
        den += dx * dx
    if den == 0.0:
        return 0.0
    return num / den


def _clean_median(post, raw_med):
    """Median of the post-release days at or below 3x the raw median."""
    low = [d for d in post if d <= 3.0 * raw_med]
    if not low:
        return raw_med
    return median(low)


def despike(series, age):
    """Remove one-day spikes, iteratively (2 passes).

    All medians are over post-release days only (the last min(age, 14)
    days): a young game's pre-release zeros would drag the median to
    zero and make its whole launch ramp look like a spike. Detection is
    anchored on the raw median: a day over 8x the median is replaced,
    as is a day over 3x the median whose next day falls more than 15%.
    The 8x rule has no rising guard: a genuine acceleration grows at a
    roughly constant rate, so its peak never reaches 8x the median,
    while a step (flat baseline, then a 19x jump sustained for two days)
    is a spike even though its second day is higher than its first.
    The 3x rule keeps its falling requirement, so a rising run is never
    touched by it. Replacements use the clean median, the median of
    the post-release days at or below 3x the raw median, so a
    spike-heavy series cannot inflate its own replacement value.
    """
    cur = [float(d) for d in series]
    n = len(cur)
    win = min(max(age, 1), n)
    for _ in range(2):
        post = cur[n - win:]
        raw_med = median(post)
        if raw_med <= 0:
            break
        repl = _clean_median(post, raw_med)
        nxt = list(cur)
        for i, d in enumerate(cur):
            if d > 8.0 * raw_med:
                nxt[i] = repl
            elif (
                i < n - 1
                and d > 3.0 * raw_med
                and cur[i + 1] < 0.85 * d
            ):
                nxt[i] = repl
        if nxt == cur:
            break
        cur = nxt
    return cur


def _log_ratio(x, med):
    if med <= 0:
        return 0.0
    return math.log(max(x, 1e-9) / med)


def young_score(game, med_fav, med_sess):
    """Score for a young launch (age <= 5), by age band.

    Age <= 2: log-product of the last-day level times the
    favorites-share ratio times the session-length ratio, with a -2 veto
    when the launch fell on its last day against its first launch day.
    Age 3-5: log(session length) + favorites share + log1p(slope). The
    session term is a log: raw session minutes (up to ~50) would dominate
    the score and bury steady growers with short sessions.
    """
    raw = game["daily_visits"]
    ds = despike(raw, game["days_since_release"])
    age = game["days_since_release"]
    fav_share = (game["favorites"] / game["visits"]) if game["visits"] else 0.0
    if age <= 2:
        level = ds[-1]
        score = math.log(max(level, 1.0))
        score += _log_ratio(fav_share, med_fav)
        sess = game["avg_session_min"]
        score += _log_ratio(sess, med_sess)
        # Falling-launch veto: last day below the first launch day.
        launch = ds[-age:] if age >= 1 else ds[-1:]
        if len(launch) >= 2 and launch[-1] < launch[0]:
            score -= 2.0
        return score
    slope = _lin_slope(ds[-min(max(age, 1), len(ds)):])
    score = math.log(max(game["avg_session_min"], 0.1))
    score += fav_share
    score += math.log1p(max(slope, 0.0))
    return score


def grower_score(game, med_level, med_fav):
    """Score for a steady grower (age > 5). Returns (score, despiked)."""
    raw = game["daily_visits"]
    ds = despike(raw, game["days_since_release"])
    age = game["days_since_release"]
    level = sum(ds[-7:]) / 7.0
    # Slopes are over post-release days only: the leading pre-release
    # zeros would make any launch look like a steep climb (the 0-to-launch
    # jump dominates both the linear slope and the recent log-slope).
    post = ds[-min(max(age, 1), len(ds)):]
    slope = _lin_slope(post)
    # Recent 7-day log-slope: slope of log1p(daily) over the last week
    # of post-release days.
    logs = [math.log1p(max(d, 0.0)) for d in post[-7:]]
    rls = _lin_slope(logs)
    fav_share = (game["favorites"] / game["visits"]) if game["visits"] else 0.0
    score = math.log1p(max(slope, 0.0))
    score += 1.0 * _log_ratio(level, med_level)
    score += 1.0 * _log_ratio(fav_share, med_fav)
    score += 10.0 * rls
    # Stopped-growth veto: recent log-slope negative and the last three
    # days decelerating against the three before them.
    last3 = sum(ds[-3:]) / 3.0
    prev3 = sum(ds[-6:-3]) / 3.0 if len(ds) >= 6 else last3
    accel = (last3 / prev3) if prev3 > 0 else 1.0
    if rls < 0.0 and accel < 0.85:
        score -= 3.0
    # Post-peak retention penalty, on the RAW series: a one-day spike
    # followed by a decaying tail looks like growth to the 7-day
    # log-slope, because that window includes the rise into the spike.
    # retention = mean of the days after the maximum / maximum.
    peak = max(raw) if raw else 0
    if peak > 0:
        imax = raw.index(peak)
        tail = raw[imax + 1:]
        retention = (sum(tail) / len(tail) / peak) if tail else 1.0
        score -= 6.0 * max(0.0, 0.5 - retention)
    return score, ds


def platform_drift(games):
    """Median growth of the big ineligible games: median of each game's
    median(last 7 daily) / median(first 7 daily). Reads the week's kind:
    viral weeks drift up across the whole platform, dead weeks drift down
    hardest. Practice ranges: dead <= 0.865, quiet 0.919-0.972, normal
    0.998-1.027, viral >= 1.204."""
    ratios = []
    for g in games:
        if g["visits"] < ELIGIBLE_MAX:
            continue
        ds = g["daily_visits"]
        half = len(ds) // 2
        first = median(ds[:half])
        last = median(ds[half:])
        if first > 0:
            ratios.append(last / first)
    if len(ratios) < 5:
        # Too few big games to read the platform drift from (the brief
        # example has one): a single game's ratio is noise, not a week
        # kind. Fall back to neutral instead of trusting it.
        return 1.0
    return median(ratios)


def rank_snapshot(data):
    games = data.get("games", [])
    eligible = [g for g in games if g["visits"] < ELIGIBLE_MAX]
    if not eligible:
        return []
    drift = platform_drift(games)
    # List length follows the week's kind. Dead weeks are answered with
    # an empty list: any pick scores 0 there.
    if drift < 0.89:
        return []
    if drift >= 1.15:
        n_grow, n_young = 8, 2
    elif drift >= 0.985:
        n_grow, n_young = 6, 2
    else:
        n_grow, n_young = 3, 0
    growers = [g for g in eligible if g["days_since_release"] > 5]
    young = [g for g in eligible if g["days_since_release"] <= 5]
    # Snapshot medians for the level, favorites and session terms.
    levels = []
    favs = []
    sess = []
    for g in eligible:
        ds = despike(g["daily_visits"], g["days_since_release"])
        levels.append(sum(ds[-7:]) / 7.0)
        favs.append((g["favorites"] / g["visits"]) if g["visits"] else 0.0)
        sess.append(g["avg_session_min"])
    med_level = median(levels)
    med_fav = median(favs)
    med_sess = median(sess)
    scored = []
    for g in growers:
        s, _ = grower_score(g, med_level, med_fav)
        scored.append((s, g["id"]))
    scored.sort(key=lambda t: (-t[0], t[1]))
    picks = [gid for _, gid in scored[:n_grow]]
    if n_young:
        # Bandsplit: one young slot per age band, so the age <= 2
        # log-products (~7-9) cannot crowd out the age 3-5 games (~5-6).
        band_a = [g for g in young if g["days_since_release"] <= 2]
        band_b = [g for g in young if g["days_since_release"] >= 3]
        ya = sorted(
            ((young_score(g, med_fav, med_sess), g["id"]) for g in band_a),
            key=lambda t: (-t[0], t[1]),
        )
        yb = sorted(
            ((young_score(g, med_fav, med_sess), g["id"]) for g in band_b),
            key=lambda t: (-t[0], t[1]),
        )
        if ya:
            picks.append(ya[0][1])
        if yb:
            picks.append(yb[0][1])
    return picks[:10]


def _read_input():
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR") or "/input"
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    case_id = None
    if len(sys.argv) > 1:
        case_id = sys.argv[1]
        in_path = os.path.join(in_dir, case_id + ".in")
        if not os.path.exists(in_path):
            in_path = case_id
    else:
        files = sorted(f for f in os.listdir(in_dir) if f.endswith(".in"))
        if not files:
            raise SystemExit("no input file found")
        case_id = files[0][:-3]
        in_path = os.path.join(in_dir, files[0])
    with open(in_path, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    return data, case_id, out_dir


def main():
    data, case_id, out_dir = _read_input()
    ranked = rank_snapshot(data)
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, case_id + ".out")
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump({"ranked": ranked}, fh)
        fh.write("\n")
    os.chmod(out_path, 0o644)


if __name__ == "__main__":
    main()
