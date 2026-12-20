# Nifty 50 swing screener

A free, self-updating version of the screener: trend-pullback and 20-day-breakout setups on Nifty 50 stocks, sized for ₹5,000 capital and ₹100 maximum risk per trade, with a two-year backtest, charts and your own trades.

**Page:** https://rsaisandeep.github.io/nifty-screener/

## Refresh it (manual)
1. Open the repo's **Actions** tab (works in the GitHub phone app too).
2. Pick **Refresh screener** → **Run workflow** → **Run workflow**.
3. Wait about 5 minutes, then reload the page. Best after 4 PM IST on a trading day.

## Update your trades
Edit `trades.csv` (pencil icon on GitHub) and commit. One line per trade:

```
symbol,buy_date,buy_price,qty,stop,target,exit_date,exit_price
NTPC,2026-12-21,323.20,10,313.97,341.64,,
```

Leave `exit_date` and `exit_price` empty while the trade is open; fill them in when you sell. Saving the file refreshes the page automatically.

**This repository and page are public.** Anyone with the link can see your trades. Prices come from Yahoo Finance's unofficial endpoint and may occasionally fail; run the workflow again if so.

Rule-based screen, not investment advice.
