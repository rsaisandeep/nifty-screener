"""Builds docs/data.json for the GitHub Pages screener: screener results + your trades from trades.csv."""
import csv, json, os, datetime as dt
import screen

CAPITAL, RISK, PAUSE_AT, MAX_OPEN = screen.CAPITAL, screen.RISK, 500, 2
SECTORS = {"ADANIENT":"Metals & Mining","ADANIPORTS":"Services","APOLLOHOSP":"Healthcare","ASIANPAINT":"Consumer Durables","AXISBANK":"Financial Services","BSE":"Financial Services","BAJAJ-AUTO":"Automobile","BAJFINANCE":"Financial Services","BAJAJFINSV":"Financial Services","BEL":"Capital Goods","BHARTIARTL":"Telecommunication","CIPLA":"Healthcare","COALINDIA":"Oil, Gas & Fuels","DRREDDY":"Healthcare","EICHERMOT":"Automobile","ETERNAL":"Consumer Services","GRASIM":"Construction Materials","HCLTECH":"Information Technology","HDFCBANK":"Financial Services","HDFCLIFE":"Financial Services","HINDALCO":"Metals & Mining","HINDUNILVR":"FMCG","ICICIBANK":"Financial Services","ITC":"FMCG","INFY":"Information Technology","INDIGO":"Services","JSWSTEEL":"Metals & Mining","JIOFIN":"Financial Services","KOTAKBANK":"Financial Services","LT":"Construction","M&M":"Automobile","MARUTI":"Automobile","MAXHEALTH":"Healthcare","NTPC":"Power","NESTLEIND":"FMCG","ONGC":"Oil, Gas & Fuels","POWERGRID":"Power","RELIANCE":"Oil, Gas & Fuels","SBILIFE":"Financial Services","SHRIRAMFIN":"Financial Services","SBIN":"Financial Services","SUNPHARMA":"Healthcare","TCS":"Information Technology","TATACONSUM":"FMCG","TMPV":"Automobile","TATASTEEL":"Metals & Mining","TECHM":"Information Technology","TITAN":"Consumer Durables","TRENT":"Consumer Services","ULTRACEMCO":"Construction Materials"}
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))

def num(x):
    x = (x or "").strip().replace(",", "").replace("₹", "")
    return float(x) if x else None

def trades():
    rows, out = [], []
    if os.path.exists("trades.csv"):
        rows = [r for r in csv.DictReader(open("trades.csv", encoding="utf-8")) if (r.get("symbol") or "").strip() and not r["symbol"].strip().startswith("#")]
    for r in rows:
        sym = r["symbol"].strip().upper()
        buy, qty, stop, tgt, ex = num(r.get("buy_price")), num(r.get("qty")), num(r.get("stop")), num(r.get("target")), num(r.get("exit_price"))
        t = {"symbol": sym, "buy_date": (r.get("buy_date") or "").strip(), "buy_price": buy, "qty": qty, "stop": stop, "target": tgt,
             "exit_date": (r.get("exit_date") or "").strip(), "exit_price": ex, "sector": SECTORS.get(sym, "Unknown"),
             "status": "Closed" if ex is not None else "Open", "last": None, "pnl": None, "r": None, "alert": ""}
        if None in (buy, qty, stop):
            t["alert"] = "Fill in buy_price, qty and stop"; out.append(t); continue
        risk = (buy - stop) * qty
        t["risk"] = round(risk, 2); t["cost"] = round(buy * qty, 2)
        if t["status"] == "Closed":
            t["pnl"] = round((ex - buy) * qty, 2)
        else:
            try:
                bars = screen.history(sym)
                since = [b for b in bars if t["buy_date"] and dt.datetime.fromtimestamp(b[0], IST).strftime("%Y-%m-%d") >= t["buy_date"]] or bars[-1:]
                last = bars[-1][4]; t["last"] = round(last, 2); t["pnl"] = round((last - buy) * qty, 2)
                lo, hi = min(b[3] for b in since), max(b[2] for b in since)
                if lo <= stop: t["alert"] = "Stop-loss hit: should be sold (check Groww)"
                elif tgt and hi >= tgt: t["alert"] = "Target reached: sell or raise stop to buy price"
                elif last <= stop * 1.01: t["alert"] = "Within 1% of stop-loss"
                else: t["alert"] = "Holding: stop-loss in place"
            except Exception as e:
                t["alert"] = f"No price data ({e.__class__.__name__})"
        if t["pnl"] is not None and risk > 0: t["r"] = round(t["pnl"] / risk, 2)
        if risk > RISK: t["alert"] = (t["alert"] + "; " if t["alert"] else "") + f"risk ₹{risk:.0f} is above ₹{RISK}"
        out.append(t)
    openn = [t for t in out if t["status"] == "Open"]
    secs = [t["sector"] for t in openn]
    for t in openn:
        if t["sector"] != "Unknown" and secs.count(t["sector"]) > 1:
            t["alert"] += "; same sector as another open trade"
    closed = [t for t in out if t["status"] == "Closed" and t["pnl"] is not None]
    wins = sum(1 for t in closed if t["pnl"] > 0)
    realised = round(sum(t["pnl"] for t in closed), 2)
    summ = {"open": len(openn), "max_open": MAX_OPEN, "closed": len(closed), "wins": wins,
            "hit_rate": round(100 * wins / len(closed), 1) if closed else None,
            "realised": realised, "open_pnl": round(sum(t["pnl"] or 0 for t in openn), 2),
            "account": round(CAPITAL + realised, 2), "pause_at": PAUSE_AT, "paused": realised <= -PAUSE_AT,
            "avg_r": round(sum(t["r"] for t in closed if t["r"] is not None) / len(closed), 2) if closed else None}
    return out, summ

if __name__ == "__main__":
    screen.main("signals.json")
    d = json.load(open("signals.json"))
    for lst in (d["stocks"], d["pullback"], d["breakout"]):
        for x in lst: x["sector"] = SECTORS.get(x["symbol"], "Unknown")
    d["top"] = sorted(d["pullback"] + d["breakout"], key=lambda x: (-x["score"], -(x["bt_avg_r"] or -9), x["stop_pct"]))[:3]
    d["trades"], d["trade_summary"] = trades()
    d["capital"], d["risk_per_trade"] = CAPITAL, RISK
    os.makedirs("docs", exist_ok=True)
    json.dump(d, open("docs/data.json", "w"), separators=(",", ":"))
    print("wrote docs/data.json;", len(d["trades"]), "trades")
