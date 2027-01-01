#!/usr/bin/env python3
"""
Phone OSINT Tool — Advanced Lookup and Enrichment
Author: Threat Intel Analyst

Features:
 - Numverify (location, carrier, line type)
 - Hiya + Twilio lookup (owner name)
 - WhatsApp / Telegram link OSINT with URL display (+ included)
 - Single or bulk mode
 - Sorted output by region
"""

import os
import re
import csv
import asyncio
import aiohttp
import requests
import phonenumbers
from phonenumbers import geocoder, carrier
from collections import defaultdict

# ==============================================================
# 🔐 API KEYS (EDIT HERE)
# ==============================================================

NUMVERIFY_API_KEY = ""
HIYA_API_KEY = ""
TWILIO_SID = ""
TWILIO_AUTH_TOKEN = ""

# ==============================================================
# 🌍 OSINT LINK CHECK HELPERS (Telegram / WhatsApp)
# ==============================================================

USER_AGENT = "Mozilla/5.0 (compatible; PhoneOSINT/2.0; +https://example.com)"

async def fetch(session, url):
    """Fetch a page safely and return (status, final_url, text)."""
    try:
        async with session.get(url, timeout=10, allow_redirects=True) as resp:
            text = await resp.text()
            return resp.status, str(resp.url), text
    except Exception:
        return None, None, None

async def check_links(phone_number):
    """
    Check wa.me and t.me (+number) links asynchronously.
    Returns a dictionary with both URLs and statuses.
    """
    num = re.sub(r"[^\d\+]", "", phone_number)
    clean_num = num if num.startswith("+") else f"+{num}"

    # Always include '+' in displayed URLs
    wa_url = f"https://wa.me/{clean_num}"
    tg_urls = [f"https://t.me/{clean_num}", f"https://t.me/+{clean_num.lstrip('+')}"]

    async with aiohttp.ClientSession(headers={"User-Agent": USER_AGENT}) as session:
        # WhatsApp check
        wa_status, wa_final, wa_text = await fetch(session, wa_url)
        wa_result = "❌ Not Found"
        if wa_status and "whatsapp" in (wa_text or "").lower():
            wa_result = "✅ Likely Active"
        elif wa_status and wa_status < 400:
            wa_result = "⚠️ Possibly Active"

        # Telegram check
        tg_result = "❌ Not Found"
        tg_valid_url = None
        for tg_url in tg_urls:
            tg_status, tg_final, tg_text = await fetch(session, tg_url)
            if tg_status and ("telegram" in (tg_text or "").lower() or "tgme" in (tg_final or "").lower()):
                tg_result = "✅ Public/Invite Link Found"
                tg_valid_url = tg_url
                break

    return {
        "whatsapp": wa_result,
        "whatsapp_url": wa_url,
        "telegram": tg_result,
        "telegram_url": tg_valid_url or tg_urls[-1],
    }

# ==============================================================
# 📡 API DATA ENRICHMENT (Numverify / Hiya / Twilio)
# ==============================================================

def get_numverify_data(phone_number):
    url = (
        f"http://apilayer.net/api/validate?"
        f"access_key={NUMVERIFY_API_KEY}&number={phone_number}&country_code=&format=1"
    )
    try:
        r = requests.get(url, timeout=10)
        d = r.json()
        if not d.get("valid"):
            return None
        return {
            "country": d.get("country_name", "Unknown"),
            "location": d.get("location", "Unknown"),
            "carrier": d.get("carrier", "Unknown"),
            "line_type": d.get("line_type", "Unknown"),
        }
    except Exception as e:
        return {"error": str(e)}

def get_hiya_data(phone_number):
    if not HIYA_API_KEY or "YOUR_HIYA_API_KEY" in HIYA_API_KEY:
        return None
    url = f"https://api.hiya.com/v1/phone/lookup?number={phone_number}"
    headers = {
        "Authorization": f"Bearer {HIYA_API_KEY}",
        "User-Agent": "PhoneOSINT/1.0",
        "Accept": "application/json",
    }
    try:
        r = requests.get(url, headers=headers, timeout=10)
        if r.status_code == 200:
            d = r.json()
            return d.get("caller_name") or d.get("data", {}).get("name")
    except Exception:
        pass
    return None

def get_twilio_data(phone_number):
    if not TWILIO_SID or "YOUR_TWILIO_SID" in TWILIO_SID:
        return None
    url = f"https://lookups.twilio.com/v1/PhoneNumbers/{phone_number}?Type=caller-name"
    try:
        r = requests.get(url, auth=(TWILIO_SID, TWILIO_AUTH_TOKEN), timeout=10)
        if r.status_code == 200:
            d = r.json()
            info = d.get("caller_name")
            if isinstance(info, dict):
                return info.get("caller_name")
    except Exception:
        pass
    return None

def find_number_info(phone_number):
    try:
        parsed = phonenumbers.parse(phone_number)
    except Exception:
        return {"error": "Invalid number"}

    region = geocoder.description_for_number(parsed, "en")
    service_provider = carrier.name_for_number(parsed, "en")

    data = get_numverify_data(phone_number)
    if not data:
        return {"error": "Invalid or unreachable number"}

    owner = get_hiya_data(phone_number) or get_twilio_data(phone_number)

    return {
        "number": phone_number,
        "country": data.get("country", "Unknown"),
        "region": data.get("location", region or "Unknown"),
        "carrier": data.get("carrier", service_provider or "Unknown"),
        "line_type": data.get("line_type", "Unknown"),
        "owner": owner or "Not Found",
    }

# ==============================================================
# 🧠 PROCESS & OUTPUT
# ==============================================================

async def enrich_with_links(info):
    """Combine static lookup with web link checks."""
    links = await check_links(info["number"])
    info.update(links)
    return info

def print_pretty(info):
    print("=" * 75)
    print(f"📞 Number: {info['number']}")
    print(f"🌍 Country: {info['country']}")
    print(f"🏙️  Region: {info['region']}")
    print(f"📡 Carrier: {info['carrier']}")
    print(f"🔌 Line Type: {info['line_type']}")
    print(f"👤 Owner: {info['owner']}")
    print(f"💬 WhatsApp: {info.get('whatsapp', 'N/A')}")
    print(f"    🔗 {info.get('whatsapp_url', 'N/A')}")
    print(f"📲 Telegram: {info.get('telegram', 'N/A')}")
    print(f"    🔗 {info.get('telegram_url', 'N/A')}")
    print("=" * 75 + "\n")

def process_numbers(numbers):
    results = defaultdict(list)
    for n in numbers:
        info = find_number_info(n.strip())
        if "error" not in info:
            results[info["region"]].append(info)
    return results

# ==============================================================
# 🚀 MAIN
# ==============================================================

def main():
    print("\n📱 Phone OSINT Tool — Advanced Lookup + WhatsApp/Telegram Check (with URLs)\n")
    print("1️⃣  Single Number Lookup")
    print("2️⃣  Bulk Lookup from File\n")

    choice = input("Select option (1 or 2): ").strip()

    if choice == "1":
        num = input("\nEnter phone number (e.g. +918912345678): ").strip()
        info = find_number_info(num)
        if "error" in info:
            print(f"❌ {info['error']}")
            return
        enriched = asyncio.run(enrich_with_links(info))
        print_pretty(enriched)

    elif choice == "2":
        path = input("\nEnter file path: ").strip()
        if not os.path.exists(path):
            print("❌ File not found.")
            return
        with open(path) as f:
            numbers = [x.strip() for x in f if x.strip()]
        results = process_numbers(numbers)
        print("\n🔎 Fetching WhatsApp / Telegram links...\n")
        tasks = []
        for region, infos in results.items():
            for info in infos:
                tasks.append(enrich_with_links(info))
        enriched = asyncio.run(asyncio.gather(*tasks))
        for info in enriched:
            print_pretty(info)
    else:
        print("❌ Invalid choice.")

if __name__ == "__main__":
    main()
