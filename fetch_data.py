import json
import csv
import io
import os
from datetime import datetime, timedelta, timezone
import urllib.request

IST = timezone(timedelta(hours=5, minutes=30))
HISTORY_FILE = "history_30d.json"

def fetch_nse_csv(date_obj):
    date_str = date_obj.strftime("%d%m%Y")
    url = f"https://archives.nseindia.com/content/nsccl/fao_participant_oi_{date_str}.csv"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "text/csv,*/*;q=0.8",
        "Referer": "https://www.nseindia.com/"
    }
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            if resp.status == 200:
                return resp.read().decode("utf-8"), date_obj.strftime("%Y-%m-%d"), url
    except Exception:
        return None, None, url
    return None, None, url

def parse_oi_csv(csv_text):
    lines = [l.strip() for l in csv_text.splitlines() if l.strip()]
    start_idx = next((i for i, l in enumerate(lines) if "Client Type" in l), 0)
    reader = csv.DictReader(io.StringIO("\n".join(lines[start_idx:])))
    result = {}
    for row in reader:
        clean = {k.strip(): v.strip() for k, v in row.items() if k}
        ct = clean.get("Client Type", "")
        if ct in ["Client", "DII", "FII", "Pro"]:
            result[ct] = {
                "Future_Index_Net": int(clean["Future Index Long"]) - int(clean["Future Index Short"]),
                "Option_Call_Net": int(clean["Option Index Call Long"]) - int(clean["Option Index Call Short"]),
                "Option_Put_Net": int(clean["Option Index Put Long"]) - int(clean["Option Index Put Short"]),
                "Future_Stock_Net": int(clean["Future Stock Long"]) - int(clean["Future Stock Short"]),
            }
    return result

def main():
    history = []
    if os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                history = json.load(f)
        except Exception:
            history = []

    by_date = {item["date"]: item for item in history if "date" in item}
    today = datetime.now(IST)

    # मागील ६० दिवसांमधून उपलब्ध ट्रेडिंग दिवस गोळा करा (शनिवार/रविवार वगळून)
    for offset in range(0, 60):
        d = today - timedelta(days=offset)
        if d.weekday() >= 5:
            continue
        date_iso = d.strftime("%Y-%m-%d")
        if date_iso in by_date:
            continue
        csv_text, _, url = fetch_nse_csv(d)
        if csv_text:
            parsed = parse_oi_csv(csv_text)
            if "FII" in parsed and "Client" in parsed:
                by_date[date_iso] = {"date": date_iso, "source_url": url, "data": parsed}

    # तारखेनुसार क्रम लावून फक्त शेवटचे ३० ट्रेडिंग दिवस ठेवा (जुना दिवस आपोआप निघून जाईल)
    days_30 = [by_date[k] for k in sorted(by_date.keys())][-30:]

    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(days_30, f, indent=2, ensure_ascii=False)

    latest = days_30[-1] if days_30 else None
    prev = days_30[-2] if len(days_30) >= 2 else None
    change = {}
    if latest and prev:
        for p in ["FII", "Pro", "Client", "DII"]:
            if p in latest["data"] and p in prev["data"]:
                change[p] = {
                    "Future_Index_Chg": latest["data"][p]["Future_Index_Net"] - prev["data"][p]["Future_Index_Net"],
                    "Option_Call_Chg": latest["data"][p]["Option_Call_Net"] - prev["data"][p]["Option_Call_Net"],
                    "Option_Put_Chg": latest["data"][p]["Option_Put_Net"] - prev["data"][p]["Option_Put_Net"],
                }

    output = {
        "updated_at": today.strftime("%Y-%m-%d %H:%M IST"),
        "days_count": len(days_30),
        "latest": latest,
        "previous": prev,
        "change": change,
        "history_30d": days_30
    }
    with open("data.json", "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)

if __name__ == "__main__":
    main()
