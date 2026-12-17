"""Buying vs selling volume for v2 (moved here from v1's fetch-breadth.yml on 24 Nov 2026).

v2 runs this inside the 5-min pulse loop (fetch-pulse.yml) and publishes to the
pulse-data branch. Method: each 1-min bar's volume counts as buying if the bar closed
above the one before, selling if below (SPY/QQQ/DIA/IWM, Yahoo), first 4 trading hours
only (9:30am-1:30pm ET). Context only - not scored.

17 Dec 2026 - fake Yahoo volume repaired. Yahoo sometimes reports a 1-min bar as that
minute's volume PLUS the whole day's volume before it (16 Dec: SPY 12:55pm = 29.9M
shares; QQQ's bars added up to 248M against a real day of 49M). The old sum counted those
and showed 0.51 on an up day. Now:
  1. Such a bar is spotted by its size against all earlier volume that day, and the
     earlier volume is subtracted to get the minute's true figure. The largest genuine
     bar after the first 5 minutes on 16 Dec (QQQ) was 24% of earlier volume; fakes are 100%+.
  2. What is left must add up to 65-110% of the ticker's real day volume (Yahoo's own
     running total; bars never reach 100% because auctions are not in them).
  3. Yahoo's servers disagree with each other, so up to 3 tries are made and the one
     needing the fewest repairs wins.
  A ticker that still fails is marked verified=false and left out; the headline ratio is
  null unless SPY and QQQ both pass. No number is better than a wrong one.
"""
import datetime
import json
import os
import time
import urllib.request
import zoneinfo

NY = zoneinfo.ZoneInfo("America/New_York")
SYMBOLS = {"SPY": "S&P 500", "QQQ": "NASDAQ 100", "DIA": "Dow 30", "IWM": "Russell 2000"}
REQUIRED = ("SPY", "QQQ")        # the headline ratio needs both
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; MarketShockMonitor/1.0)"}
METHOD = 2                       # the page ignores files without this (old, unfiltered method)
FAKE_SHARE = 0.5                 # bar >= this share of all earlier volume = fake
WARMUP_BARS = 5                  # real bars can still be large next to the total before this,
FAKE_SHARE_EARLY = 0.98          # so be stricter then
COVER_MIN, COVER_MAX = 0.65, 1.10
TRIES = 3                        # kept low: Yahoo's rate limit is shared with the other panels


def fetch(ticker, attempt):
    host = f"query{1 + attempt % 2}.finance.yahoo.com"
    url = f"https://{host}/v8/finance/chart/{ticker}?interval=1m&range=1d"
    with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=15) as r:
        return json.load(r)["chart"]["result"][0]


def classify(res):
    """Pure calculation on one Yahoo 1-min response."""
    q = res["indicators"]["quote"][0]
    closes, volumes, ts = q["close"], q["volume"], res["timestamp"]
    up = down = flat = used = fakes = seen = 0
    kept = 0                     # real volume so far, whole session (for the total check)
    last = prev = None
    for c, v, stamp in zip(closes, volumes, ts):
        if c is None or v is None:
            prev = None          # same as before: no direction across a gap
            continue
        share = FAKE_SHARE if seen >= WARMUP_BARS else FAKE_SHARE_EARLY
        if kept > 0 and v >= share * kept:
            fakes += 1
            while v >= share * kept:     # 15 Dec: QQQ 11:10am had it added twice
                v = max(0, v - kept)
        seen += 1
        kept += v
        t = datetime.datetime.fromtimestamp(stamp, NY)
        if prev is not None and (t.hour, t.minute) <= (13, 30):
            last = stamp
            used += 1
            if c > prev:
                up += v
            elif c < prev:
                down += v
            else:
                flat += v
        prev = c
    real = res.get("meta", {}).get("regularMarketVolume") or 0
    cover = kept / real if real else None
    ok = cover is not None and COVER_MIN <= cover <= COVER_MAX and up + down > 0
    return {"upVolume": up, "downVolume": down, "flatVolume": flat, "barsUsed": used,
            "lastBarTimestamp": last, "fakeBarsRepaired": fakes, "dayVolume": real,
            "coverage": round(cover, 3) if cover is not None else None, "verified": ok}


def best_read(ticker):
    best, err = None, None
    for i in range(TRIES):
        try:
            r = classify(fetch(ticker, i))
        except Exception as e:
            err = e
        else:
            if best is None or (not r["verified"], r["fakeBarsRepaired"]) < (not best["verified"], best["fakeBarsRepaired"]):
                best = r
            if best["verified"] and best["fakeBarsRepaired"] == 0:
                break
        time.sleep(1)
    if best is None:
        raise err
    return best


def main():
    out, failures, unverified, tu, td = {"method": METHOD, "symbols": {}}, [], [], 0, 0
    for t, label in SYMBOLS.items():
        try:
            r = best_read(t)
        except Exception as e:
            failures.append(t)
            print(f"FAIL {t}: {e}")
            continue
        out["symbols"][t] = {"label": label, **r}
        if r["verified"]:
            tu += r["upVolume"]; td += r["downVolume"]
        else:
            unverified.append(t)
        print(f"{'OK  ' if r['verified'] else 'BAD '}{t}: up={r['upVolume']} down={r['downVolume']} "
              f"bars={r['barsUsed']} fake={r['fakeBarsRepaired']} coverage={r['coverage']}")
    if len(failures) == len(SYMBOLS):
        raise SystemExit("All symbols failed - not writing breadth.json")
    headline_ok = td > 0 and all(out["symbols"].get(t, {}).get("verified") for t in REQUIRED)
    out["totalUpVolume"], out["totalDownVolume"] = tu, td
    out["upDownRatio"] = round(tu / td, 3) if headline_ok else None
    out["_lastUpdated"] = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    out["_failedSymbols"] = failures
    out["_unverifiedSymbols"] = unverified
    out["_methodology"] = ("Bar-direction proxy (1-min bar volume classified by close vs prior close, first 4 trading "
                           "hours; fake Yahoo bars repaired and totals checked against real day volume), NOT tick-level "
                           "aggressor-side (Lee-Ready) volume - that requires paid NBBO quote data.")
    os.makedirs("data", exist_ok=True)
    with open("data/breadth.json", "w") as f:
        json.dump(out, f, indent=2)
    print(f"ratio={out['upDownRatio']} failed={failures} unverified={unverified}")


if __name__ == "__main__":
    main()
