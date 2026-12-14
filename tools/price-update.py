#!/usr/bin/env python3
"""Move every entry's « Prix courant » range with the INSEE consumer price index of its family, once a quarter.

Each family in tools/prices.json points at one INSEE consumer price index (base 2025, all households, France;
public SDMX service, no key). An entry's range moves by the ratio of its family's 12-month average index now to
the 12-month average ending the month the range was written: a 12-month average cancels the seasons, which move
fresh vegetables by about 15 % in two months. A range is always rescaled from the range as written, never from an
earlier rescale, so rounding never builds up; a range edited by hand since the last run becomes its own new base.
A range moves only when its family moved 5 % or more since that range was set; below that it stays as it is.

The index only follows inflation: it cannot fix a range that was wrong when written. The yearly check against
shop prices does that, and the range it writes becomes the new base here.

Run:  python3 tools/price-update.py [--dry-run] [--month YYYY-MM] [--report FILE]
          writes js/data-*.js and tools/prices.json; prints the moves, and writes them to FILE as Markdown
      python3 tools/price-update.py --init YYYY-MM [--force]
          once: records every current range as written in that month, and changes no range
Exit: 0 with moves written, 3 with nothing to move, 1 on any error (nothing is written then).
"""
import argparse, json, math, pathlib, re, sys, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
STATE = ROOT / "tools/prices.json"
SDMX = "https://bdm.insee.fr/series/sdmx/data/SERIES_BDM/%s?startPeriod=%s"
THRESHOLD = 0.05
REPORT_ROWS = 400                                            # an issue body holds 65,536 characters
NUM = r"\d{1,3}(?: \d{3})+(?:,\d+)?|\d+(?:,\d+)?"
PK = re.compile(r"^(%s)(?:–(%s))? (€.*)$" % (NUM, NUM))
ENTRY = re.compile(r'^\{id:"([^"]+)",cat:"([^"]+)",(.*?)pk:"([^"]*)"', re.M)


def num(s): return float(s.replace(" ", "").replace(",", "."))


def fmt(v):
    """French form: 2 000, 16, 1,50."""
    if abs(v - round(v)) < 1e-9:
        return "{:,}".format(int(round(v))).replace(",", " ")
    return ("%.2f" % v).replace(".", ",")


def step(v):
    for top, s in ((1, 0.05), (10, 0.1), (100, 1), (300, 5), (1000, 10)):
        if v < top: return s
    return 50


def snap(v):
    s = step(v)
    return round(math.floor(v / s + 0.5) * s, 2)                # half up: Python's round() alternates on ties


def scale(pk, f):
    m = PK.match(pk)
    if not m: raise ValueError("price %r has no shape this tool knows" % pk)
    lo = snap(num(m.group(1)) * f)
    if m.group(2) is None: return "%s %s" % (fmt(lo), m.group(3))
    hi = snap(num(m.group(2)) * f)
    if hi <= lo: hi = snap(lo + step(lo))
    return "%s–%s %s" % (fmt(lo), fmt(hi), m.group(3))


def months_back(month, n):
    y, m = map(int, month.split("-"))
    m -= n
    while m < 1: y, m = y - 1, m + 12
    return "%04d-%02d" % (y, m)


def fetch(ids, start):
    url = SDMX % ("+".join(sorted(set(ids))), start)
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "copius-prices"}), timeout=60) as r:
        t = r.read().decode("utf-8")
    out = {}
    for m in re.finditer(r"<Series ([^>]*)>(.*?)</Series>", t, re.S):
        idb = re.search(r'IDBANK="(\d+)"', m.group(1)).group(1)
        out[idb] = {p: float(v) for p, v in re.findall(r'TIME_PERIOD="(\d{4}-\d{2})" OBS_VALUE="([\d.]+)"', m.group(2))}
    missing = sorted(set(ids) - set(out))
    if missing: raise RuntimeError("INSEE sent no series for %s (%s)" % (", ".join(missing), url))
    return out


def avg12(series, idb, end):
    ms = [months_back(end, k) for k in range(12)]
    gap = [m for m in ms if m not in series[idb]]
    if gap: raise RuntimeError("INSEE series %s has no value for %s" % (idb, ", ".join(gap)))
    return sum(series[idb][m] for m in ms) / 12


def read_entries():
    """Every priced entry: id -> (file, cat, pk). An id twice, or a pk the tool cannot read, stops the run."""
    found = {}
    for f in sorted((ROOT / "js").glob("data-*.js")):
        for m in ENTRY.finditer(f.read_text(encoding="utf-8")):
            rid, cat, pk = m.group(1), m.group(2), m.group(4)
            if rid in found: raise RuntimeError("id %s appears twice (%s, %s)" % (rid, found[rid][0].name, f.name))
            if not PK.match(pk): raise RuntimeError("%s in %s: price %r has no shape this tool knows" % (rid, f.name, pk))
            found[rid] = (f, cat, pk)
    return found


def set_pk(t, fname, rid, old, new):
    pat = re.compile(r'^(\{id:"%s",cat:"[^"]+",.*?pk:")%s(")' % (re.escape(rid), re.escape(old)), re.M)
    t2, n = pat.subn(lambda m: m.group(1) + new + m.group(2), t)
    if n != 1: raise RuntimeError("%s: expected its price once in %s, found %d" % (rid, fname, n))
    return t2


def dump(state):
    STATE.write_text(json.dumps(state, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--init", metavar="YYYY-MM")
    ap.add_argument("--force", action="store_true", help="with --init: replace the bases already recorded")
    ap.add_argument("--month", metavar="YYYY-MM", help="use this INSEE month, not the newest (the publish run uses the proposal's)")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--report")
    a = ap.parse_args()
    for m in (a.init, a.month):
        if m and not re.fullmatch(r"\d{4}-\d{2}", m): raise ValueError("a month is YYYY-MM, not %r" % m)
    state = json.loads(STATE.read_text(encoding="utf-8"))
    families, rec = state["series"], state.setdefault("entries", {})
    entries = read_entries()
    unmapped = sorted({c for _, c, _ in entries.values()} - set(families))
    if unmapped: raise RuntimeError("no INSEE index for famil%s %s: add it to tools/prices.json"
                                    % ("y" if len(unmapped) == 1 else "ies", ", ".join(unmapped)))
    if a.init:
        if rec and not a.force: raise RuntimeError("bases are already recorded: --init --force replaces every one of them")
        state["entries"] = {rid: {"base": pk, "month": a.init, "written": pk, "factor": 1.0}
                            for rid, (_, _, pk) in sorted(entries.items())}
        dump(state)
        print("%d ranges recorded as written in %s" % (len(entries), a.init))
        return 0

    ids = {v["idbank"] for v in families.values()}
    oldest = min([r["month"] for rid, r in rec.items() if rid in entries] or [a.month or "2026-01"])
    series = fetch(ids, months_back(oldest, 11))
    newest = min(max(series[i]) for i in ids)                # the newest month every family has
    if a.month and a.month > newest: raise RuntimeError("INSEE has no %s yet for every family (newest %s)" % (a.month, newest))
    now = a.month or newest
    if state.get("checked") and now < state["checked"]:
        raise RuntimeError("%s is older than %s, already applied: an older proposal never undoes a newer one" % (now, state["checked"]))
    notes, moves = [], []
    for rid in sorted(set(rec) - set(entries)):
        notes.append("%s left the atlas or lost its price: dropped" % rid); del rec[rid]
    for rid, (f, cat, pk) in sorted(entries.items()):
        r = rec.get(rid)
        if r is None or pk != r["written"]:                  # new, or edited by hand: that range is the new base
            notes.append("%s: %s, recorded as written in %s" % (rid, "new" if r is None else "edited by hand", now))
            rec[rid] = {"base": pk, "month": now, "written": pk, "factor": 1.0}
            continue
        idb = families[cat]["idbank"]
        f_ = avg12(series, idb, now) / avg12(series, idb, r["month"])
        # A range moves only when its family moved 5 % or more since the range shown was written: the same
        # threshold both ways, so an index hovering near it cannot flip a range every quarter.
        if abs(f_ / r["factor"] - 1) < THRESHOLD: continue
        target = r["base"] if abs(f_ - 1) < THRESHOLD else scale(r["base"], f_)   # back near the base: the base itself
        if target != pk:                                     # the factor follows only a range actually shown
            moves.append((cat, rid, pk, target, f_, f))
            r["written"], r["factor"] = target, round(f_, 6)

    lines = ["# Prices, %s" % now, "",
             "INSEE consumer price index (base 2025, France), 12-month average to %s against the 12 months to when "
             "each range was written. A range moves when its family moved %d %% or more since it was last set." % (now, THRESHOLD * 100), "",
             "%d ranges move." % len(moves), "",
             "| Family | Entry | Was | Now | Index |", "|---|---|---|---|---|"]
    lines += ["| %s | %s | %s | %s | %+.1f %% |" % (c, rid, o, n, (x - 1) * 100) for c, rid, o, n, x, _ in moves[:REPORT_ROWS]]
    if len(moves) > REPORT_ROWS: lines += ["", "…and %d more." % (len(moves) - REPORT_ROWS)]
    if notes: lines += ["", "Notes:", ""] + ["- " + n for n in notes[:REPORT_ROWS]]
    if len(notes) > REPORT_ROWS: lines += ["- …and %d more notes" % (len(notes) - REPORT_ROWS)]
    report = "\n".join(lines) + "\n"
    print(report)
    if a.report: pathlib.Path(a.report).write_text(report, encoding="utf-8")
    if a.dry_run: return 0 if moves else 3
    texts = {}                                               # every edit in memory first: an error writes nothing
    for _, rid, o, n, _, f in moves: texts[f] = set_pk(texts.get(f) or f.read_text(encoding="utf-8"), f.name, rid, o, n)
    for f, t in texts.items(): f.write_text(t, encoding="utf-8")
    state["checked"] = now
    dump(state)                                              # last: data written without it reads as hand edits
    return 0 if moves else 3


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (RuntimeError, ValueError, OSError) as e:
        print("price update stopped, nothing written: %s" % e, file=sys.stderr)
        sys.exit(1)
