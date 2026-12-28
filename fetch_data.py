import json
import csv
import io
from datetime import datetime, timedelta, timezone
import urllib.request

# भारतीय वेळ (IST)
IST = timezone(timedelta(hours=5, minutes=30))

def fetch_nse_csv(date_obj):
    date_str = date_obj.strftime("%d%m%Y")
    url = f"https://archives.nseindia.com/content/nsccl/fao_participant_oi_{date_str}.csv"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "text/csv,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Referer": "https://www.nseindia.com/"
    }
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=15) as response:
            if response.status == 200:
                return response.read().decode("utf-8"), date_obj.strftime("%Y-%m-%d"), url
    except Exception as e:
        print(f"{date_str} साठी डेटा मिळाला नाही: {e}")
    return None, None, url

def parse_oi_csv(csv_text):
    lines = [line.strip() for line in csv_text.splitlines() if line.strip()]
    # हेडर ओळ शोधा ('Client Type' असलेली)
    start_idx = 0
    for i, line in enumerate(lines):
        if "Client Type" in line:
            start_idx = i
            break

    reader = csv.DictReader(io.StringIO("\n".join(lines[start_idx:])))
    result = {}
    for row in reader:
        # की आणि व्हॅल्यूमधील जास्तीच्या स्पेसेस काढा
        clean_row = {k.strip(): v.strip() for k, v in row.items() if k}
        client_type = clean_row.get("Client Type", "").strip()
        if client_type in ["Client", "DII", "FII", "Pro"]:
            try:
                fut_idx_net = int(clean_row["Future Index Long"]) - int(clean_row["Future Index Short"])
                opt_call_net = int(clean_row["Option Index Call Long"]) - int(clean_row["Option Index Call Short"])
                opt_put_net = int(clean_row["Option Index Put Long"]) - int(clean_row["Option Index Put Short"])
                fut_stk_net = int(clean_row["Future Stock Long"]) - int(clean_row["Future Stock Short"])
                result[client_type] = {
                    "Future_Index_Net": fut_idx_net,
                    "Option_Call_Net": opt_call_net,
                    "Option_Put_Net": opt_put_net,
                    "Future_Stock_Net": fut_stk_net
                }
            except (KeyError, ValueError) as err:
                print(f"पार्स एरर ({client_type}): {err}")
    return result

def main():
    today = datetime.now(IST)
    # मागील १० दिवसांतून शेवटचे २ उपलब्ध ट्रेडिंग दिवस शोधा (Today आणि Prev Day)
    found_days = []
    for offset in range(0, 10):
        d = today - timedelta(days=offset)
        if d.weekday() >= 5:  # शनिवार/रविवार वगळा
            continue
        csv_text, date_iso, url = fetch_nse_csv(d)
        if csv_text:
            parsed = parse_oi_csv(csv_text)
            if "FII" in parsed and "Client" in parsed:
                found_days.append({
                    "date": date_iso,
                    "source_url": url,
                    "data": parsed
                })
                if len(found_days) == 2:
                    break

    output = {
        "updated_at": today.strftime("%Y-%m-%d %H:%M IST"),
        "latest": found_days[0] if len(found_days) >= 1 else None,
        "previous": found_days[1] if len(found_days) >= 2 else None,
        "change": {}
    }

    if output["latest"] and output["previous"]:
        for p in ["FII", "Pro", "Client", "DII"]:
            if p in output["latest"]["data"] and p in output["previous"]["data"]:
                output["change"][p] = {
                    "Future_Index_Chg": output["latest"]["data"][p]["Future_Index_Net"] - output["previous"]["data"][p]["Future_Index_Net"],
                    "Option_Call_Chg": output["latest"]["data"][p]["Option_Call_Net"] - output["previous"]["data"][p]["Option_Call_Net"],
                    "Option_Put_Chg": output["latest"]["data"][p]["Option_Put_Net"] - output["previous"]["data"][p]["Option_Put_Net"],
                }

    with open("data.json", "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)
    print("data.json यशस्वीरित्या तयार झाली!")

if __name__ == "__main__":
    main()
