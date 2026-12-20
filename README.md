# Nifty 50 swing screener

Free, self-hosted screener: trend-pullback and 20-day-breakout setups on Nifty 50 stocks, sized for ₹5,000 capital and ₹100 maximum risk per trade, with a two-year backtest, charts, and your own trades stored in a private Google Sheet.

**Page:** https://rsaisandeep.github.io/nifty-screener/

- **Refresh:** tap **↻ Refresh prices** on the page (needs the Google Sheet connected), or GitHub **Actions → Refresh screener → Run workflow**. Takes about 5 minutes. Best after 4 PM IST on trading days.
- **Trades:** add, close and delete trades on the page. They are saved in your "Trading journal" Google Sheet through the Apps Script in `apps-script/Code.gs`, and nothing loads without your passcode.

The page itself is public (market data only). Prices come from Yahoo Finance's unofficial endpoint and can occasionally fail; refresh again if so.

Rule-based screen, not investment advice.
