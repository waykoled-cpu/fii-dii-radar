import json
import time
import urllib.request
import http.cookiejar
from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))

def make_opener():
    cj = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
    opener.addheaders = [
        ("User-Agent", "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"),
        ("Accept", "application/json,text/plain,*/*"),
        ("Accept-Language", "en-US,en;q=0.9"),
        ("Referer", "https://www.nseindia.com/option-chain"),
    ]
    return opener

def fetch_symbol(opener, symbol):
    url = f"https://www.nseindia.com/api/option-chain-indices?symbol={symbol}"
    with opener.open(url, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))

def parse_chain(raw, symbol, step=50):
    records = raw.get("records", {})
    cmp_val = records.get("underlyingValue", 0)
    expiries = records.get("expiryDates", [])
    nearest_exp = expiries[0] if expiries else ""
    atm = round(cmp_val / step) * step if cmp_val else 0

    rows = []
    for item in records.get("data", []):
        if item.get("expiryDate") != nearest_exp:
            continue
        strike = item.get("strikePrice", 0)
        if abs(strike - atm) > step * 10:
            continue
        pe = item.get("PE", {}) or {}
        ce = item.get("CE", {}) or {}
        rows.append([
            int(pe.get("changeinOpenInterest", 0) or 0),
            int(pe.get("openInterest", 0) or 0),
            int(strike),
            int(ce.get("openInterest", 0) or 0),
            int(ce.get("changeinOpenInterest", 0) or 0),
        ])

    rows.sort(key=lambda r: r[2])
    return {
        "symbol": symbol,
        "cmp": cmp_val,
        "atm": atm,
        "expiry": nearest_exp,
        "rows": rows,
    }

def main():
    opener = make_opener()
    # आधी मुख्य पेज उघडून कुकी घ्या
    try:
        opener.open("https://www.nseindia.com", timeout=15).read()
        time.sleep(1.5)
    except Exception as e:
        print("Cookie warmup warning:", e)

    out = {
        "updated_at": datetime.now(IST).strftime("%Y-%m-%d %H:%M IST"),
        "indices": {},
    }

    for sym, step in [("NIFTY", 50), ("BANKNIFTY", 100)]:
        try:
            raw = fetch_symbol(opener, sym)
            out["indices"][sym] = parse_chain(raw, sym, step=step)
            print(f"{sym}: OK ({len(out['indices'][sym]['rows'])} strikes)")
            time.sleep(1.5)
        except Exception as e:
            print(f"{sym} failed:", e)

    if out["indices"]:
        with open("option_chain.json", "w", encoding="utf-8") as f:
            json.dump(out, f, indent=2)
        print("Saved option_chain.json")
    else:
        print("No option chain data fetched; keeping previous file if any.")

if __name__ == "__main__":
    main()
