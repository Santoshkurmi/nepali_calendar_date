import requests
import base64
import json
from Crypto.Cipher import AES
from Crypto.Util.Padding import unpad

# 🔧 Config
FROM_DATE = "2083-01-01"
TO_DATE = "2084-01-01"
KEY = "9E4mk3Woz7tN8Ic9LRZYG5ipy7971B62egK199a0d+c="

# 👉 Step 1: Derive key (direct base64 decode → 32 bytes for AES-256)
key = base64.b64decode(KEY)

# 👉 Step 2: API call
url = f"https://api.nepalipatro.com.np/calendars?start_date={FROM_DATE}&end_date={TO_DATE}&calendar_type=BS"
response = requests.get(url)

# 👉 Step 3: Unwrap Laravel encrypted payload (base64 → JSON with iv/value/mac)
payload = json.loads(base64.b64decode(response.text.strip()))
iv = base64.b64decode(payload['iv'])
ciphertext = base64.b64decode(payload['value'])

# 👉 Step 4: Decrypt (AES-256-CBC + PKCS7 unpad)
cipher = AES.new(key, AES.MODE_CBC, iv)
decrypted = unpad(cipher.decrypt(ciphertext), AES.block_size)

# 👉 Step 5: Parse decrypted JSON
raw_data = json.loads(decrypted.decode('utf-8'))
events_by_year = raw_data["data"]["events"]

# 👉 Step 6: Transform to simplified format
result = {}

for year, months in events_by_year.items():
    for month, days in months.items():
        for day_obj in days:
            bs_key = f"{year}-{month}-{day_obj['day']}"
            ad_date = day_obj["ad"]

            week_day = day_obj.get("week_day")

            # Parse events from jds field and check holiday
            event_names = []
            is_holiday = week_day == 6  # Saturday is always holiday

            for event in day_obj.get("events", []):
                # Parse jds first to check if it's a "Public Holiday" event
                jds_str = event.get("jds", "")
                en_name = ""
                ne_name = ""
                if jds_str:
                    try:
                        jds = json.loads(jds_str)
                        ne_name = jds.get("ne", "").strip()
                        en_name = jds.get("en", "").strip()
                    except (json.JSONDecodeError, TypeError):
                        pass

                # Skip "Public Holiday" events only on Sundays (week_day=0)
                if en_name == "Public Holiday" and week_day == 0:
                    continue

                # Track if this event causes a holiday
                event_is_holiday = event.get("holiday_status") == 1
                if event_is_holiday:
                    is_holiday = True

                if ne_name or en_name:
                    event_names.append({
                        "ne": ne_name,
                        "en": en_name,
                        "_holiday": event_is_holiday  # temp flag for sorting
                    })

            # Sort holiday-causing events first, then remove temp flag
            event_names.sort(key=lambda e: not e["_holiday"])
            for e in event_names:
                del e["_holiday"]

            DAY_NAMES = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]

            result[bs_key] = {
                "ad": ad_date,
                "week": DAY_NAMES[week_day],
                "is_holiday": is_holiday,
                "events": event_names
            }

# 👉 Step 7: Save to data.json
with open("data.json", "w", encoding="utf-8") as f:
    json.dump(result, f, indent=2, ensure_ascii=False)

print(f"Data saved to data.json ({len(result)} days)")
