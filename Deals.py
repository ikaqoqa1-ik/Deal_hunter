import os
import re
import urllib.request
import xml.etree.ElementTree as ET
import json
import urllib.parse

TOKEN = os.environ["TELEGRAM_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]

# Clothing & Tech/Electronics deal feeds
FEEDS = [
    ("Tech", "https://www.reddit.com/r/buildapcsales/new/.rss"),
    ("Tech", "https://slickdeals.net/newsearch.php?mode=frontpage&searcharea=deals&searchin=first&rss=1&q=electronics"),
    ("Clothing", "https://www.reddit.com/r/frugalmalefashion/new/.rss"),
    ("Clothing", "https://slickdeals.net/newsearch.php?mode=frontpage&searcharea=deals&searchin=first&rss=1&q=apparel"),
]

SEEN_FILE = "seen.txt"
seen = set()
if os.path.exists(SEEN_FILE):
    with open(SEEN_FILE, "r") as f:
        seen = set(line.strip() for line in f)

def send_telegram(text):
    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
    data = urllib.parse.urlencode({
        "chat_id": CHAT_ID,
        "text": text,
        "disable_web_page_preview": False
    }).encode("utf-8")
    urllib.request.urlopen(url, data=data)

def check_discount(title):
    # Matches patterns like "70% off", "75%", "80% discount", "90% OFF"
    matches = re.findall(r'(\d{2,3})\s*%', title)
    for m in matches:
        pct = int(m)
        if 70 <= pct <= 99:
            return pct
    return None

new_seen = set(seen)

for category, feed_url in FEEDS:
    try:
        req = urllib.request.Request(feed_url, headers={"User-Agent": "Mozilla/5.0"})
        xml_data = urllib.request.urlopen(req, timeout=15).read()
        root = ET.fromstring(xml_data)
        
        # Handle both Atom (Reddit) and RSS (Slickdeals) formats
        entries = root.findall("{http://www.w3.org/2005/Atom}entry") or root.findall(".//item")
        
        for entry in entries[:15]:
            title_el = entry.find("{http://www.w3.org/2005/Atom}title")
            if title_el is None:
                title_el = entry.find("title")
            
            link_el = entry.find("{http://www.w3.org/2005/Atom}link")
            if link_el is not None:
                link = link_el.attrib.get("href", "")
            else:
                link_el = entry.find("link")
                link = link_el.text if link_el is not None else ""

            if title_el is None or not link or link in seen:
                continue

            title = title_el.text.strip()
            discount = check_discount(title)
            
            if discount:
                msg = f"🔥 {discount}% OFF [{category}]\n\n{title}\n\n🔗 {link}"
                send_telegram(msg)
                new_seen.add(link)
    except Exception as e:
        print(f"Error reading {feed_url}: {e}")

with open(SEEN_FILE, "w") as f:
    for item in list(new_seen)[-500:]:
        f.write(item + "\n")
