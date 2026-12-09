import os
import re
import urllib.request
import urllib.parse
from html import unescape

TOKEN = os.environ["TELEGRAM_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]

# Set to True once to verify Telegram delivery, then set back to False
SEND_TEST_PING = False

STORES = [
    ("Puma", "https://us.puma.com/us/en/sale/final-sale"),
    ("Puma", "https://us.puma.com/us/en/sale/all-sale"),
    ("Zara", "https://www.zara.com/ge/en/man-special-prices-l806.html"),
    ("Zara", "https://www.zara.com/us/en/man-special-prices-l806.html"),
    ("Nike", "https://www.nike.com/w/sale-3yaep"),
    ("Adidas", "https://adidas.ge/sale"),
]

SEEN_FILE = "seen.txt"
seen = set()
if os.path.exists(SEEN_FILE):
    with open(SEEN_FILE, "r", encoding="utf-8") as f:
        seen = set(line.strip() for line in f if line.strip())


def send_telegram(text):
    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
    data = urllib.parse.urlencode({
        "chat_id": CHAT_ID,
        "text": text,
        "disable_web_page_preview": False,
    }).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST")
    with urllib.request.urlopen(req, timeout=20) as resp:
        resp.read()


def clean_html_to_text(raw_html):
    text = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", raw_html, flags=re.S | re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    text = unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def find_high_discounts(text):
    hits = set()

    # 1. Direct percentage mentions like "70% off", "-75%", "80%"
    for m in re.findall(r"(\d{2,3})\s*%", text):
        pct = int(m)
        if 70 <= pct <= 99:
            hits.add(pct)

    # 2. Explicit "Previous price ... Current price ..." patterns (e.g., Zara)
    for old_str, new_str in re.findall(
        r"Previous price\s*([0-9]+(?:[.,][0-9]{1,2})?).*?Current price\s*([0-9]+(?:[.,][0-9]{1,2})?)",
        text,
        flags=re.I,
    ):
        try:
            old_p = float(old_str.replace(",", "."))
            new_p = float(new_str.replace(",", "."))
            if old_p > 0 and new_p < old_p:
                pct = round(((old_p - new_p) / old_p) * 100)
                if 70 <= pct <= 99:
                    hits.add(pct)
        except ValueError:
            pass

    return sorted(hits, reverse=True)


def main():
    if SEND_TEST_PING:
        send_telegram("✅ Deal Hunter test: Telegram connection is active!")

    new_seen = set(seen)
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Linux; Android 14; Mobile) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0.0.0 Mobile Safari/537.36"
        ),
        "Accept-Language": "en-US,en;q=0.9",
    }

    for brand, url in STORES:
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=20) as resp:
                html_bytes = resp.read()
            page_text = clean_html_to_text(html_bytes.decode("utf-8", errors="ignore"))
            discounts = find_high_discounts(page_text)

            for pct in discounts:
                alert_key = f"{url}#{pct}"
                if alert_key in seen:
                    continue
                msg = (
                    f"🔥 Up to {pct}% OFF detected on {brand}!\n\n"
                    f"🔗 {url}"
                )
                send_telegram(msg)
                new_seen.add(alert_key)
                print(f"Sent alert for {brand} ({pct}%)")
        except Exception as e:
            print(f"Could not read {brand} ({url}): {e}")

    with open(SEEN_FILE, "w", encoding="utf-8") as f:
        for item in sorted(new_seen)[-500:]:
            f.write(item + "\n")


if __name__ == "__main__":
    main()
