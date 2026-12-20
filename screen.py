"""Nifty 50 swing-trade screener (educational, rules-based).

Rules (user chose "show both"):
  A) Trend pullback: close > SMA50, SMA20 > SMA50, today's low touched SMA20,
     close held within 1% of SMA20 and closed green (close > open).  Entry = today's high + 0.2% (buy-stop).
     Stop = lowest low of last 5 sessions - 0.5%.
  B) 20-day breakout: close > highest high of the previous 20 sessions.
     Entry = close.  Stop = close - 1.5 * ATR14.
Sizing: capital Rs 5,000, max risk Rs 100 per trade.
  qty = min(floor(100 / (entry - stop)), floor(5000 / entry)); skipped if qty == 0.
  Target = entry + 2 * (entry - stop)  (2R).
Output: JSON with both lists plus every stock's trend status.
"""
import csv, io, json, math, sys, time, datetime as dt
import urllib.request, urllib.parse

CAPITAL, RISK = 5000, 100
UA = {"User-Agent": "Mozilla/5.0"}

def get(url, tries=4):
    for k in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=20) as r:
                return r.read().decode()
        except Exception:
            if k == tries - 1: raise
            time.sleep(2 * (k + 1))

FALLBACK = "ADANIENT,ADANIPORTS,APOLLOHOSP,ASIANPAINT,AXISBANK,BSE,BAJAJ-AUTO,BAJFINANCE,BAJAJFINSV,BEL,BHARTIARTL,CIPLA,COALINDIA,DRREDDY,EICHERMOT,ETERNAL,GRASIM,HCLTECH,HDFCBANK,HDFCLIFE,HINDALCO,HINDUNILVR,ICICIBANK,ITC,INFY,INDIGO,JSWSTEEL,JIOFIN,KOTAKBANK,LT,M&M,MARUTI,MAXHEALTH,NTPC,NESTLEIND,ONGC,POWERGRID,RELIANCE,SBILIFE,SHRIRAMFIN,SBIN,SUNPHARMA,TCS,TATACONSUM,TMPV,TATASTEEL,TECHM,TITAN,TRENT,ULTRACEMCO".split(",")

def nifty50():
    try:
        return _nifty50()
    except Exception:
        return [(s, s, "") for s in FALLBACK]

def _nifty50():
    txt = get("https://www.niftyindices.com/IndexConstituent/ind_nifty50list.csv")
    rows = list(csv.DictReader(io.StringIO(txt)))
    return [(r["Symbol"].strip(), r["Company Name"].strip(), r["Industry"].strip()) for r in rows]

def history(sym):
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(sym)}.NS?range=2y&interval=1d"
    d = json.loads(get(url))["chart"]["result"][0]
    q = d["indicators"]["quote"][0]
    bars = [(t, o, h, l, c, v or 0) for t, o, h, l, c, v in zip(d["timestamp"], q["open"], q["high"], q["low"], q["close"], q["volume"])
            if None not in (o, h, l, c)]
    return bars

def sma(xs, n):
    return sum(xs[-n:]) / n

def atr(bars, n=14):
    trs = []
    for i in range(len(bars) - n, len(bars)):
        _, _, h, l, _, _ = bars[i]
        pc = bars[i - 1][4]
        trs.append(max(h - l, abs(h - pc), abs(l - pc)))
    return sum(trs) / n

def size(entry, stop):
    per = entry - stop
    if per <= 0:
        return None
    # Default sizing (Rs 5,000 / Rs 100). The page re-sizes every setup with the user's own settings,
    # so setups are kept even when they don't fit the default capital.
    qty = max(0, min(math.floor(RISK / per), math.floor(CAPITAL / entry)))
    return {"entry": round(entry, 2), "stop": round(stop, 2), "target": round(entry + 2 * per, 2),
            "qty": qty, "cost": round(qty * entry, 2), "risk": round(qty * per, 2),
            "per_share_risk": round(per, 2), "stop_pct": round(100 * per / entry, 2)}

def history_raw(ysym):
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(ysym)}?range=2y&interval=1d"
    d = json.loads(get(url))["chart"]["result"][0]
    q = d["indicators"]["quote"][0]
    return [(t, o, h, l, c, v or 0) for t, o, h, l, c, v in zip(d["timestamp"], q["open"], q["high"], q["low"], q["close"], q["volume"])
            if None not in (o, h, l, c)]

def sma_at(closes, i, n):
    return sum(closes[i - n + 1:i + 1]) / n

def atr_at(bars, i, n=14):
    return sum(max(bars[j][2] - bars[j][3], abs(bars[j][2] - bars[j-1][4]), abs(bars[j][3] - bars[j-1][4]))
               for j in range(i - n + 1, i + 1)) / n

def pullback_sig(bars, closes, i):
    if i < 60: return None
    t, o, h, l, c, v = bars[i]
    s20, s50 = sma_at(closes, i, 20), sma_at(closes, i, 50)
    if c > s50 and s20 > s50 and l <= s20 and c >= s20 * 0.99 and c > o:
        return h * 1.002, min(b[3] for b in bars[i-4:i+1]) * 0.995
    return None

def breakout_sig(bars, closes, i):
    if i < 60: return None
    c = bars[i][4]
    if c > max(b[2] for b in bars[i-20:i]):
        return c, c - 1.5 * atr_at(bars, i)
    return None

def simulate(bars, i, entry, stop, kind, max_hold=30):
    """R multiple of one past trade, or None if never filled / not finished. Stop wins ties (conservative)."""
    risk = entry - stop
    if risk <= 0: return None, i
    target = entry + 2 * risk
    j, fill = i + 1, None
    if kind == "pullback":
        while j < len(bars) and j <= i + 3:
            if bars[j][2] >= entry: fill = j; break
            j += 1
        if fill is None: return None, i + 3
    else:
        if j >= len(bars): return None, i
        fill = j
    for k in range(fill, min(len(bars), fill + max_hold)):
        _, o, h, l, c, v = bars[k]
        if l <= stop: return -1.0, k
        if h >= target: return 2.0, k
    k = min(len(bars), fill + max_hold) - 1
    if fill + max_hold > len(bars): return None, k   # still open today
    return (bars[k][4] - entry) / risk, k

def backtest(bars, closes, sigfn, kind):
    rs, i = [], 60
    while i < len(bars) - 1:
        sg = sigfn(bars, closes, i)
        if sg:
            r, last = simulate(bars, i, sg[0], sg[1], kind)
            if r is not None: rs.append(r)
            i = max(i + 1, last + 1)
        else:
            i += 1
    return rs

def btstats(rs):
    n = len(rs); w = sum(1 for r in rs if r >= 2.0)
    return {"bt_trades": n, "bt_wins": w, "bt_winrate": round(100 * w / n, 1) if n else None,
            "bt_avg_r": round(sum(rs) / n, 2) if n else None}

def main(out):
    stocks, pull, brk, errors, hist = [], [], [], [], {}
    allr = {"pullback": [], "breakout": []}
    nifty = history_raw("^NSEI"); nc = [b[4] for b in nifty]
    nifty20 = 100 * (nc[-1] / nc[-21] - 1)
    asof = None
    for sym, name, ind in nifty50():
        try:
            bars = history(sym)
        except Exception as e:
            errors.append(f"{sym}: {e}"); continue
        if len(bars) < 120:
            errors.append(f"{sym}: only {len(bars)} bars"); continue
        closes = [b[4] for b in bars]
        i = len(bars) - 1
        t, o, h, l, c, v = bars[i]
        asof = max(asof or 0, t)
        s20, s50 = sma_at(closes, i, 20), sma_at(closes, i, 50)
        chg = 100 * (c - closes[-2]) / closes[-2]
        trend = "Up" if c > s50 and s20 > s50 else ("Down" if c < s50 and s20 < s50 else "Mixed")
        rs20 = 100 * (c / closes[-21] - 1) - nifty20
        slope50 = 100 * (s50 / sma_at(closes, i - 10, 50) - 1)
        avgv = sum(b[5] for b in bars[-21:-1]) / 20
        volx = v / avgv if avgv else 0
        base = {"symbol": sym, "name": name, "industry": ind, "close": round(c, 2), "chg": round(chg, 2),
                "sma20": round(s20, 2), "sma50": round(s50, 2), "trend": trend,
                "rs20": round(rs20, 2), "slope50": round(slope50, 2), "volx": round(volx, 2)}
        stocks.append(base)
        for kind, fn, lst in (("pullback", pullback_sig, pull), ("breakout", breakout_sig, brk)):
            rs = backtest(bars[:-1], closes[:-1], fn, kind)
            allr[kind] += rs
            sg = fn(bars, closes, i)
            if not sg: continue
            p = size(*sg)
            if not p: continue
            st = btstats(rs)
            pts, why = 0, []
            if st["bt_trades"] >= 5 and st["bt_avg_r"] > 0:
                pts += 1; why.append(f"same rule on {sym}: {st['bt_wins']}/{st['bt_trades']} hit target in 2y, avg {st['bt_avg_r']:+.2f}R")
            else:
                why.append(f"weak history: {st['bt_wins']}/{st['bt_trades']} past setups hit target" + (f", avg {st['bt_avg_r']:+.2f}R" if st['bt_trades'] else ""))
            if rs20 > 0: pts += 1; why.append(f"beat Nifty by {rs20:.1f}% over 20 days")
            else: why.append(f"lagged Nifty by {-rs20:.1f}% over 20 days")
            if slope50 > 0.5: pts += 1; why.append(f"50-day avg rising {slope50:.1f}% in 10 days")
            if volx >= 1.2: pts += 1; why.append(f"volume {volx:.1f}x normal")
            if p["stop_pct"] <= 3.5: pts += 1; why.append(f"tight stop, {p['stop_pct']:.1f}% away")
            lst.append({**base, **p, **st, "score": pts, "kind": kind,
                        "why": ("Touched 20-day avg in uptrend, closed green. " if kind == "pullback" else
                                f"Closed above 20-day high. ") + "; ".join(why) + "."})
            hist[sym] = bars
        time.sleep(0.3)
    ist = dt.timezone(dt.timedelta(hours=5, minutes=30))
    # price history for charted stocks (last 90 sessions)
    hrows = []
    for sym, bars in hist.items():
        closes = [b[4] for b in bars]
        for i in range(len(bars) - 90, len(bars)):
            hrows.append({"symbol": sym, "date": dt.datetime.fromtimestamp(bars[i][0], ist).strftime("%Y-%m-%d"),
                          "close": round(bars[i][4], 2), "sma20": round(sma_at(closes, i, 20), 2),
                          "sma50": round(sma_at(closes, i, 50), 2)})
    key = lambda x: (-x["score"], -(x["bt_avg_r"] or -9), x["stop_pct"])
    res = {"asof": dt.datetime.fromtimestamp(asof, ist).strftime("%Y-%m-%d") if asof else None,
           "generated": dt.datetime.now(ist).strftime("%Y-%m-%d %H:%M IST"),
           "capital": CAPITAL, "risk_per_trade": RISK, "nifty20": round(nifty20, 2),
           "rule_stats": {k: btstats(v) for k, v in allr.items()},
           "pullback": sorted(pull, key=key), "breakout": sorted(brk, key=key),
           "stocks": sorted(stocks, key=lambda x: x["symbol"]), "history": hrows, "errors": errors}
    json.dump(res, open(out, "w"), indent=1)
    print(f"asof {res['asof']}: {len(stocks)} stocks, {len(pull)} pullback, {len(brk)} breakout, {len(errors)} errors; rules {res['rule_stats']}")


def export(src="signals.json", outdir="out"):
    """Write dashboard files: {rows, meta} JSON with the screener's own code."""
    import os
    os.makedirs(outdir, exist_ok=True)
    d = json.load(open(src))
    code = open(os.path.abspath(__file__)).read()
    meta = [{"label": "screen.py", "value": code, "type": "code", "lang": "python"},
            {"label": "Input", "value": "Yahoo Finance daily prices (2 years) for Nifty 50 stocks and the ^NSEI index"},
            {"label": "Prices as of", "value": d["asof"]}]
    cols = ["symbol", "name", "kind", "score", "close", "chg", "entry", "stop", "target", "qty", "cost", "risk", "stop_pct", "rs20", "slope50", "volx", "bt_trades", "bt_wins", "bt_winrate", "bt_avg_r", "why"]
    for k in ("pullback", "breakout"):
        rows = [{c: r[c] for c in cols} for r in d[k]]
        json.dump({"rows": rows, "meta": meta}, open(f"{outdir}/{k}.json", "w"))
    stocks = [{c: r[c] for c in ("symbol", "name", "close", "chg", "sma20", "sma50", "trend", "rs20", "slope50", "volx")} for r in d["stocks"]]
    json.dump({"rows": stocks, "meta": meta}, open(f"{outdir}/nifty50.json", "w"))
    from collections import Counter
    t = Counter(s["trend"] for s in d["stocks"])
    run = [{"asof": d["asof"], "generated": d["generated"], "pullbacks": len(d["pullback"]),
            "breakouts": len(d["breakout"]), "uptrend": t.get("Up", 0), "downtrend": t.get("Down", 0),
            "mixed": t.get("Mixed", 0), "scanned": len(d["stocks"])}]
    rsx = d["rule_stats"]
    run[0].update({"nifty20": d["nifty20"], "pb_trades": rsx["pullback"]["bt_trades"], "pb_winrate": rsx["pullback"]["bt_winrate"],
                   "pb_avg_r": rsx["pullback"]["bt_avg_r"], "bo_trades": rsx["breakout"]["bt_trades"],
                   "bo_winrate": rsx["breakout"]["bt_winrate"], "bo_avg_r": rsx["breakout"]["bt_avg_r"]})
    json.dump({"rows": run, "meta": meta}, open(f"{outdir}/run.json", "w"))
    json.dump({"rows": d["history"], "meta": meta}, open(f"{outdir}/history.json", "w"))
    top = sorted(d["pullback"] + d["breakout"], key=lambda x: (-x["score"], -(x["bt_avg_r"] or -9), x["stop_pct"]))[:3]
    json.dump({"rows": [{c: r[c] for c in cols} for r in top], "meta": meta}, open(f"{outdir}/top.json", "w"))
    print("exported", outdir)


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "signals.json"
    main(out)
    export(out, "out")
