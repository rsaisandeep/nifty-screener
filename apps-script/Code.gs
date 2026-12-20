/**
 * Backend for the Nifty 50 swing screener page.
 * Paste this into your "Trading journal" Google Sheet: Extensions > Apps Script.
 *
 * Script properties (Project Settings > Script properties):
 *   PASSCODE      - any secret phrase; the page asks for it once per device
 *   GITHUB_TOKEN  - fine-grained GitHub token with "Actions: Read and write" on rsaisandeep/nifty-screener only
 *
 * Deploy > New deployment > Web app: Execute as "Me", Who has access "Anyone".
 * Nothing works without the passcode, so the public page can't read or change your trades.
 */
const REPO = 'rsaisandeep/nifty-screener';
const WORKFLOW = 'refresh.yml';
const TRADES = 'My trades';
const FIRST_ROW = 7, LAST_ROW = 106;          // data rows on the My trades tab (row 6 is the example)

function doGet(e) { return handle_(e.parameter || {}); }
function doPost(e) {
  let p = {};
  try { p = JSON.parse(e.postData.contents || '{}'); } catch (err) { return out_({ok: false, error: 'Bad request'}); }
  return handle_(p);
}

function handle_(p) {
  const pass = PropertiesService.getScriptProperties().getProperty('PASSCODE');
  if (!pass || String(p.key || '') !== pass) return out_({ok: false, error: 'Wrong or missing passcode'});
  try {
    switch (p.action) {
      case 'trades':  return out_({ok: true, trades: readTrades_(), summary: readSummary_()});
      case 'add':     return out_(addTrade_(p));
      case 'close':   return out_(closeTrade_(p));
      case 'delete':  return out_(deleteTrade_(p));
      case 'refresh': return out_(refresh_());
      case 'settings': return out_(saveSettings_(p));
      default:        return out_({ok: false, error: 'Unknown action'});
    }
  } catch (err) {
    return out_({ok: false, error: String(err && err.message || err)});
  }
}

function out_(obj) {
  return ContentService.createTextOutput(JSON.stringify(obj)).setMimeType(ContentService.MimeType.JSON);
}

function sheet_() {
  const sh = SpreadsheetApp.getActive().getSheetByName(TRADES);
  if (!sh) throw new Error('Tab "' + TRADES + '" not found');
  return sh;
}

function iso_(v) {
  if (v instanceof Date) return Utilities.formatDate(v, 'Asia/Kolkata', 'yyyy-MM-dd');
  return v === '' || v == null ? '' : String(v);
}
function n_(v) { return v === '' || v == null || isNaN(Number(v)) ? null : Number(v); }

function readTrades_() {
  const vals = sheet_().getRange(FIRST_ROW, 1, LAST_ROW - FIRST_ROW + 1, 17).getValues();
  const rows = [];
  vals.forEach((r, i) => {
    if (!String(r[1]).trim()) return;
    rows.push({
      row: FIRST_ROW + i, buy_date: iso_(r[0]), symbol: String(r[1]).trim().toUpperCase(), setup: r[2],
      buy_price: n_(r[3]), qty: n_(r[4]), stop: n_(r[5]), target: n_(r[6]), exit_date: iso_(r[7]), exit_price: n_(r[8]),
      sector: r[9], status: r[10], cost: n_(r[11]), risk: n_(r[12]), live: n_(r[13]), pnl: n_(r[14]), r: n_(r[15]), check: r[16]
    });
  });
  return rows;
}

function readSummary_() {
  const sh = SpreadsheetApp.getActive().getSheetByName('Summary');
  const v = sh.getRange('B4:B23').getValues().map((x) => x[0]);
  return {
    capital: n_(v[0]), max_risk: n_(v[1]), pause_at: n_(v[2]), max_open: n_(v[3]),
    open: n_(v[8]), open_check: v[9], same_sector: n_(v[10]), closed: n_(v[11]), wins: n_(v[12]),
    hit_rate: n_(v[13]), vs_breakeven: v[14], realised: n_(v[15]), open_pnl: n_(v[16]), account: n_(v[17]),
    loss_check: v[18], avg_r: n_(v[19])
  };
}

function addTrade_(p) {
  const sym = String(p.symbol || '').trim().toUpperCase();
  const buy = n_(p.buy_price), qty = n_(p.qty), stop = n_(p.stop), tgt = n_(p.target);
  if (!/^[A-Z0-9&\-]{1,20}$/.test(sym)) return {ok: false, error: 'Enter an NSE symbol like NTPC'};
  if (!buy || !qty || !stop) return {ok: false, error: 'Buy price, quantity and stop-loss are required'};
  if (stop >= buy) return {ok: false, error: 'Stop-loss must be below the buy price'};
  const lock = LockService.getScriptLock(); lock.waitLock(10000);
  try {
    const sh = sheet_();
    const syms = sh.getRange(FIRST_ROW, 2, LAST_ROW - FIRST_ROW + 1, 1).getValues();
    const idx = syms.findIndex((r) => !String(r[0]).trim());
    if (idx < 0) return {ok: false, error: 'Journal is full (100 trades). Add rows in the sheet.'};
    const row = FIRST_ROW + idx;
    const date = p.buy_date ? new Date(p.buy_date + 'T00:00:00+05:30') : new Date();
    sh.getRange(row, 1, 1, 9).setValues([[date, sym, p.setup || 'Other', buy, qty, stop, tgt || '', '', '']]);
    SpreadsheetApp.flush();
    return {ok: true, row: row};
  } finally { lock.releaseLock(); }
}

function rowCheck_(sh, row, sym) {
  row = Number(row);
  if (!(row >= FIRST_ROW && row <= LAST_ROW)) throw new Error('Bad row');
  if (String(sh.getRange(row, 2).getValue()).trim().toUpperCase() !== String(sym || '').toUpperCase()) throw new Error('Trade has changed; reload the page');
  return row;
}

function closeTrade_(p) {
  const exit = n_(p.exit_price);
  if (!exit) return {ok: false, error: 'Enter the price you sold at'};
  const sh = sheet_(); const row = rowCheck_(sh, p.row, p.symbol);
  const date = p.exit_date ? new Date(p.exit_date + 'T00:00:00+05:30') : new Date();
  sh.getRange(row, 8, 1, 2).setValues([[date, exit]]);
  SpreadsheetApp.flush();
  return {ok: true};
}

function deleteTrade_(p) {
  const sh = sheet_(); const row = rowCheck_(sh, p.row, p.symbol);
  sh.getRange(row, 1, 1, 9).clearContent();
  SpreadsheetApp.flush();
  return {ok: true};
}

function refresh_() {
  const token = PropertiesService.getScriptProperties().getProperty('GITHUB_TOKEN');
  if (!token) return {ok: false, error: 'GITHUB_TOKEN is not set in Script properties'};
  const res = UrlFetchApp.fetch('https://api.github.com/repos/' + REPO + '/actions/workflows/' + WORKFLOW + '/dispatches', {
    method: 'post', contentType: 'application/json', muteHttpExceptions: true,
    headers: {Authorization: 'Bearer ' + token, Accept: 'application/vnd.github+json', 'X-GitHub-Api-Version': '2022-11-28'},
    payload: JSON.stringify({ref: 'main'})
  });
  const code = res.getResponseCode();
  if (code === 204) return {ok: true, started: new Date().toISOString()};
  return {ok: false, error: 'GitHub said ' + code + ': ' + res.getContentText().slice(0, 200)};
}

function saveSettings_(p) {
  const cap = n_(p.capital), risk = n_(p.max_risk), open = n_(p.max_open), pause = n_(p.pause_at);
  if (!(cap > 0) || !(risk > 0) || !(open >= 1)) return {ok: false, error: 'Invalid settings'};
  SpreadsheetApp.getActive().getSheetByName('Summary').getRange('B4:B7').setValues([[cap], [risk], [pause || cap * 0.1], [open]]);
  return {ok: true};
}

/** Run this once from the editor (select testSetup, press Run) to grant permissions and check the setup. */
function testSetup() {
  const props = PropertiesService.getScriptProperties();
  Logger.log('PASSCODE set: ' + !!props.getProperty('PASSCODE'));
  Logger.log('GITHUB_TOKEN set: ' + !!props.getProperty('GITHUB_TOKEN'));
  Logger.log('Trades found: ' + readTrades_().length);
  Logger.log(JSON.stringify(readSummary_()));
}
