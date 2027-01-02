#!/usr/bin/env python3
"""
NumIntel - Phone number lookup and enrichment
Single or bulk lookup (parallel, resumable), cache, history, filters,
CSV / Excel / HTML / PDF reports. Run with --help for command-line mode.

Kali setup:
  sudo apt install python3-phonenumbers python3-requests python3-openpyxl python3-reportlab python3-tk zenity
"""

import os
import signal
import sys


try:
    import termios
    TERMINAL_STATE = termios.tcgetattr(0)
except Exception:  # no terminal (or not Linux/macOS)
    termios = TERMINAL_STATE = None


def _quit(signum=None, frame=None):
    """Ctrl+C: leave quietly, with no traceback."""
    if TERMINAL_STATE:
        # Turn typing echo back on if we stopped at a hidden key prompt
        try:
            termios.tcsetattr(0, termios.TCSADRAIN, TERMINAL_STATE)
        except termios.error:
            pass
    os.write(1, b"\n\n[NumIntel] Stopped. Goodbye!\n")
    os._exit(130)


# Installed before the other imports so an early Ctrl+C is quiet too
signal.signal(signal.SIGINT, _quit)

import argparse
import csv
import glob
import hashlib
import html
import json
import re
import shlex
import shutil
import sqlite3
import subprocess
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from getpass import getpass

try:
    import phonenumbers
    import requests
    from phonenumbers import carrier, geocoder, timezone
except ImportError as e:
    sys.exit(
        f"Missing module: {e.name}\n\n"
        "This usually means NumIntel is being run directly with a plain\n"
        "'python' or 'python3' that doesn't have the required packages.\n\n"
        "Recommended: install it properly instead, so every package is set up:\n"
        "  git clone https://github.com/YR-h4cker/NumIntel.git\n"
        "  cd NumIntel && sh install.sh\n"
        "Then run it with the command it installs:  numintel\n\n"
        "If you specifically want to run this file directly, install the\n"
        "packages for THIS SAME python first:\n"
        f"  {sys.executable} -m pip install -r requirements.txt --break-system-packages\n"
        "(On Debian/Ubuntu/Kali, 'sudo apt install python3-phonenumbers\n"
        "python3-requests python3-openpyxl python3-reportlab' also works for\n"
        "the first two modules, but apt won't have every package NumIntel needs.)"
    )

CONFIG_PATH = os.path.expanduser("~/.config/numintel/config.json")
REPORT_DIR = os.path.expanduser("~/NumIntel_reports")
DB_PATH = os.path.expanduser("~/.local/share/numintel/data.db")
CACHE_DAYS, WORKERS = 30, 5
os.umask(0o077)  # new files are readable by you only
DEFAULTS = {"NUMVERIFY_API_KEY": "", "TWILIO_SID": "",
            "TWILIO_AUTH_TOKEN": "", "DEFAULT_COUNTRY": "IN"}
STATE_DEFAULTS = {"BANNER_INDEX": 0}  # remembered, but not shown in Settings
FIELDS = ["number", "status", "international", "national", "country", "region",
          "carrier", "line_type", "time_zone", "local_time", "data_source",
          "whatsapp_url", "telegram_url", "note"]
NUMBER_TYPES = {0: "Landline", 1: "Mobile", 2: "Landline or mobile", 3: "Toll free",
                4: "Premium rate", 5: "Shared cost", 6: "VoIP", 7: "Personal",
                8: "Pager", 9: "UAN", 10: "Voicemail"}


# ---------------------------------------------------------------- colors

USE_COLOR = sys.stdout.isatty()


def color(text, code):
    return f"\033[{code}m{text}\033[0m" if USE_COLOR else str(text)


def cyan(t): return color(t, "96")
def green(t): return color(t, "92")
def yellow(t): return color(t, "93")
def red(t): return color(t, "91")
def bold(t): return color(t, "1")


BANNER_TAGLINES = [
    "Investigate. Enrich. Analyze.",
    "Phone Number OSINT Tool",
    "Look deeper. Decide smarter.",
    "Numbers in. Intelligence out.",
    "Location. Carrier. Line type.",
    "Single number or bulk file.",
    "Built for Linux investigators.",
]
BANNER_FONTS = ["standard", "slant", "small", "big", "doom", "larry3d", "banner3-D"]


def render_banner(index):
    """ASCII art NumIntel banner; index picks the look, wraps after 7."""
    index %= len(BANNER_FONTS)
    tagline = BANNER_TAGLINES[index]
    try:
        import pyfiglet
        art = pyfiglet.figlet_format("NumIntel", font=BANNER_FONTS[index])
    except ImportError:
        art = r"""
  _   _                 ___       _       _
 | \ | |_   _ _ __ ___ |_ _|_ __ | |_ ___| |
 |  \| | | | | '_ ` _ \ | || '_ \| __/ _ \ |
 | |\  | |_| | | | | | || || | | | ||  __/ |
 |_| \_|\__,_|_| |_| |_|___|_| |_|\__\___|_|
"""
    print(cyan(art))
    width = max((len(ln) for ln in art.splitlines()), default=44) or 44
    print(bold(tagline.center(width)))
    print(cyan("=" * width) + "\n")


def banner(config=None):
    render_banner(config["BANNER_INDEX"] if config else 0)


# ---------------------------------------------------------------- settings

def load_config():
    config = dict(DEFAULTS, **STATE_DEFAULTS)
    keep = set(DEFAULTS) | set(STATE_DEFAULTS)
    try:
        with open(CONFIG_PATH, encoding="utf-8") as f:
            saved = json.load(f)
        config.update({k: v for k, v in saved.items() if k in keep})
    except FileNotFoundError:
        pass
    except (OSError, ValueError):
        print(yellow("Settings file is unreadable, using defaults."))
    return config


def save_config(config):
    os.makedirs(os.path.dirname(CONFIG_PATH), exist_ok=True)
    fd = os.open(CONFIG_PATH, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2)


def masked_input(prompt):
    """Like getpass, but show one * for every character typed or pasted."""
    if not TERMINAL_STATE or not sys.stdin.isatty():
        return getpass(prompt)
    old = termios.tcgetattr(0)
    new = termios.tcgetattr(0)
    new[3] &= ~(termios.ECHO | termios.ICANON)  # Ctrl+C still works
    new[6][termios.VMIN], new[6][termios.VTIME] = 1, 0
    chars = []
    try:
        termios.tcsetattr(0, termios.TCSADRAIN, new)
        print(prompt, end="", flush=True)
        while True:
            chunk = os.read(0, 1024).decode("utf-8", "ignore")
            # Drop arrow keys and paste markers
            for c in re.sub(r"\x1b\[[0-9;]*[A-Za-z~]", "", chunk):
                if c in "\r\n\x04":
                    return "".join(chars)
                if c in "\x7f\b":  # Backspace
                    if chars:
                        chars.pop()
                        print("\b \b", end="")
                elif c == "\x15":  # Ctrl+U clears the line
                    print("\b \b" * len(chars), end="")
                    chars.clear()
                elif c.isprintable():
                    chars.append(c)
                    print("*", end="")
            sys.stdout.flush()
    finally:
        termios.tcsetattr(0, termios.TCSADRAIN, old)
        print()


def settings_menu(config):
    print(bold("\nSettings") + "  (Enter = keep current, '-' = clear)")
    print("API keys show as ***** while you type or paste.\n")
    for key in DEFAULTS:
        if key == "DEFAULT_COUNTRY":
            value = input(f"{key} [{config[key]}]: ").strip().upper()
            if value and value not in phonenumbers.SUPPORTED_REGIONS:
                print(red("Unknown country code, not changed."))
                continue
        else:
            saved = config[key]
            tail = f", ends in {saved[-4:]}" if len(saved) >= 8 else ""
            state = green(f"saved{tail}") if saved else yellow("empty")
            value = masked_input(f"{key} ({state}): ").strip()
        if value:
            config[key] = "" if value == "-" else value
    save_config(config)
    print(green(f"\nSaved to {CONFIG_PATH}"))


# ---------------------------------------------------------------- file picker

def pick_file():
    """Open a file window. Fall back to typing (with Tab completion)."""
    has_display = os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")
    if has_display:
        if shutil.which("zenity"):
            result = subprocess.run(
                ["zenity", "--file-selection", "--title=NumIntel - Select number list",
                 "--file-filter=Number lists | *.txt *.csv",
                 "--file-filter=All files | *"],
                capture_output=True, text=True)
            if result.returncode in (0, 1):  # 1 = user pressed Cancel
                return result.stdout.rstrip("\n")
        try:
            import tkinter
            from tkinter import filedialog
            root = tkinter.Tk()
            root.withdraw()
            path = filedialog.askopenfilename(
                title="NumIntel - Select number list",
                filetypes=[("Number lists", "*.txt *.csv"), ("All files", "*")])
            root.destroy()
            return path or ""
        except Exception:
            pass

    print(yellow("No file window available. Type the path (Tab completes)."))
    try:
        import readline

        def complete(text, state):
            matches = glob.glob(os.path.expanduser(text) + "*")
            matches = [m + "/" if os.path.isdir(m) else m for m in matches]
            return matches[state] if state < len(matches) else None

        readline.set_completer_delims("\t\n")
        readline.set_completer(complete)
        readline.parse_and_bind("tab: complete")
    except ImportError:
        pass
    return os.path.expanduser(input("File path: ").strip().strip("'\""))


# ---------------------------------------------------------------- lookup

def clean_number(raw, country):
    """Return the number in +E.164 form, or None if it is not valid."""
    text = re.sub(r"[^\d+]", "", raw)
    if text.startswith("00"):
        text = "+" + text[2:]
    try:
        parsed = phonenumbers.parse(text, country)
    except phonenumbers.NumberParseException:
        return None
    if not phonenumbers.is_valid_number(parsed):
        return None
    return phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)


PAUSE_UNTIL = 0.0


def http_get(url, **kwargs):
    """GET that makes all workers wait when a service says 'too many requests'."""
    global PAUSE_UNTIL
    for attempt in range(4):
        time.sleep(max(0, PAUSE_UNTIL - time.time()))
        r = requests.get(url, timeout=10, **kwargs)
        limited = r.status_code == 429
        if not limited and "apilayer" in url:
            try:
                limited = r.json().get("error", {}).get("code") == 106
            except (ValueError, AttributeError):
                pass
        if not limited:
            break
        PAUSE_UNTIL = time.time() + 2 ** attempt
    return r


def numverify(number, key):
    """Return (data, note)."""
    if not key:
        return {}, "Numverify key not set (offline data only)"
    try:
        d = http_get("http://apilayer.net/api/validate",
                         params={"access_key": key, "number": number.lstrip("+"),
                                 "format": 1}).json()
    except (requests.RequestException, ValueError):
        # The error text can contain the API key, so it is not shown
        return {}, "Numverify request failed (offline data only)"
    if d.get("success") is False:
        info = d.get("error", {}).get("info", "unknown error")
        return {}, f"Numverify: {info}"
    if not d.get("valid"):
        return {}, "Numverify says the number is not valid"
    return d, ""


def why_failed(error):
    """Short reason for a failed request, without showing any keys."""
    response = getattr(error, "response", None)
    if response is None:
        return type(error).__name__
    meaning = {401: "wrong SID or token", 403: "account has no access",
               404: "address or number not found", 429: "too many requests"}
    code = response.status_code
    return f"HTTP {code}, {meaning.get(code, 'request rejected')}"


def twilio_get(number, config, fields=None):
    r = http_get(f"https://lookups.twilio.com/v2/PhoneNumbers/{number}",
                     params={"Fields": fields} if fields else None,
                     auth=(config["TWILIO_SID"], config["TWILIO_AUTH_TOKEN"]))
    r.raise_for_status()
    return r.json()


def twilio_line(number, config):
    """Return (data, note) from Twilio Line Type Intelligence."""
    if not (config["TWILIO_SID"] and config["TWILIO_AUTH_TOKEN"]):
        return {}, ""
    try:
        d = twilio_get(number, config, "line_type_intelligence")
        info = d.get("line_type_intelligence") or {}
    except (requests.RequestException, ValueError) as e:
        return {}, f"Twilio failed ({why_failed(e)})"
    if info.get("error_code"):
        return {}, f"Twilio error {info['error_code']}"
    return info, ""


def local_time(zone):
    try:
        from zoneinfo import ZoneInfo
        # Old zone name that some Linux systems no longer ship
        zone = {"Asia/Calcutta": "Asia/Kolkata"}.get(zone, zone)
        return f"{datetime.now(ZoneInfo(zone)):%d %b, %H:%M}"
    except Exception:
        return "Unknown"


def lookup(number, config):
    parsed = phonenumbers.parse(number)
    data, note = numverify(number, config["NUMVERIFY_API_KEY"])
    line, twilio_note = twilio_line(number, config)
    zones = timezone.time_zones_for_number(parsed)
    one_zone = zones[0] if len(zones) == 1 and zones[0] != "Etc/Unknown" else None
    sources = ["Offline"] + (["Numverify"] if data else []) + (["Twilio"] if line else [])
    return {
        "number": number,
        "status": "OK",
        "international": phonenumbers.format_number(
            parsed, phonenumbers.PhoneNumberFormat.INTERNATIONAL),
        "national": phonenumbers.format_number(
            parsed, phonenumbers.PhoneNumberFormat.NATIONAL),
        "country": data.get("country_name")
                   or geocoder.country_name_for_number(parsed, "en") or "Unknown",
        "region": data.get("location")
                  or geocoder.description_for_number(parsed, "en") or "Unknown",
        "carrier": line.get("carrier_name") or data.get("carrier")
                   or carrier.name_for_number(parsed, "en") or "Unknown",
        "line_type": line.get("type") or data.get("line_type")
                     or NUMBER_TYPES.get(phonenumbers.number_type(parsed), "Unknown"),
        "time_zone": ", ".join(zones[:3]),
        "local_time": local_time(one_zone) if one_zone else "Several time zones",
        "data_source": ", ".join(sources),
        "whatsapp_url": f"https://wa.me/{number.lstrip('+')}",
        "telegram_url": f"https://t.me/{number}",
        "note": "; ".join(n for n in (note, twilio_note) if n),
        # Cache only paid answers where every enabled service succeeded
        "cacheable": bool(data or line)
                     and not (config["NUMVERIFY_API_KEY"] and not data)
                     and not twilio_note,
    }


def test_keys(config):
    print(bold("\nChecking API keys...\n"))
    if config["NUMVERIFY_API_KEY"]:
        _, note = numverify("+14158586273", config["NUMVERIFY_API_KEY"])
        print(red(f"✗ {note}") if note else green("✓ Numverify works"))
    else:
        print(yellow("- Numverify: no key saved"))
    if config["TWILIO_SID"] and config["TWILIO_AUTH_TOKEN"]:
        try:
            twilio_get("+14158586273", config)  # basic lookup, no paid fields
            print(green("✓ Twilio login works"))
        except (requests.RequestException, ValueError) as e:
            print(red(f"✗ Twilio: {why_failed(e)}"))
    else:
        print(yellow("- Twilio: SID or token not saved"))


# ---------------------------------------------------------------- storage

def database():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    db = sqlite3.connect(DB_PATH)
    db.execute("PRAGMA secure_delete = ON")
    db.executescript("""
        CREATE TABLE IF NOT EXISTS cache(key TEXT PRIMARY KEY, saved REAL, data TEXT);
        CREATE TABLE IF NOT EXISTS history(saved REAL, number TEXT, data TEXT);
        CREATE TABLE IF NOT EXISTS job(id TEXT, number TEXT, data TEXT,
                                       PRIMARY KEY(id, number));
    """)
    return db


def cache_key(number, config):
    return (f"{number}|{bool(config['NUMVERIFY_API_KEY'])}"
            f"|{bool(config['TWILIO_SID'])}")


def from_cache(db, number, config):
    row = db.execute("SELECT data FROM cache WHERE key=? AND saved>?",
                     (cache_key(number, config),
                      time.time() - CACHE_DAYS * 86400)).fetchone()
    if not row:
        return None
    info = json.loads(row[0])
    zone = info["time_zone"]
    if "," not in zone and info["local_time"] != "Several time zones":
        info["local_time"] = local_time(zone)
    info["data_source"] += " (cached)"
    return info


def remember(db, info, config):
    data = json.dumps(info)
    with db:
        if info.get("cacheable") and "(cached)" not in info["data_source"]:
            db.execute("REPLACE INTO cache VALUES(?,?,?)",
                       (cache_key(info["number"], config), time.time(), data))
        db.execute("INSERT INTO history VALUES(?,?,?)",
                   (time.time(), info["number"], data))


def history_menu(config):
    db = database()
    term = input("\nSearch number, country or carrier (Enter = latest, "
                 "'clear' = delete all): ").strip()
    if term.lower() == "clear":
        if input("Delete history, cache and unfinished runs? [y/N]: ").lower() == "y":
            with db:
                for table in ("history", "cache", "job"):
                    db.execute(f"DELETE FROM {table}")
            print(green("Deleted. Exported reports are not removed."))
        return
    shown = 0
    for saved, data in db.execute("SELECT saved, data FROM history ORDER BY saved DESC"):
        d = json.loads(data)
        line = f"{d['number']}  {d['country']}  {d['carrier']}  {d['line_type']}"
        if term.lower() in line.lower():
            print(f"{datetime.fromtimestamp(saved):%d-%m-%Y %H:%M}  {line}")
            shown += 1
            if shown == 20:
                break
    if not shown:
        print(yellow("Nothing found."))


# ---------------------------------------------------------------- output

def show(info):
    print(cyan("=" * 60))
    print(f"📞 Number    : {bold(info['number'])}")
    for icon, label, key in (("🌍", "Country", "country"), ("🏙 ", "Region", "region"),
                             ("📡", "Carrier", "carrier"), ("🔌", "Line Type", "line_type"),
                             ("🔢", "National", "national"), ("🕒", "Time zone", "time_zone"),
                             ("⌚", "Local time", "local_time"), ("🗂 ", "Source", "data_source")):
        print(f"{icon} {label:<10}: {info[key]}")
    print(f"💬 WhatsApp  : {info['whatsapp_url']}")
    print(f"📲 Telegram  : {info['telegram_url']}")
    print(yellow("   (open the links to check manually)"))
    if info["note"]:
        print(yellow(f"⚠  {info['note']}"))


def progress(done, total):
    filled = 30 * done // total
    bar = "█" * filled + "░" * (30 - filled)
    print(f"\r{cyan(bar)} {done}/{total}", end="", flush=True)


def safe_cell(value):
    """Stop spreadsheet apps from running text as a formula."""
    text = str(value)
    return "'" + text if re.match(r"[=@\t\r]|[+-](?!\d)", text) else text


def write_html(path, rows, good):
    esc = lambda v: html.escape(str(v))
    charts = ""
    for title, key in (("Countries", "country"), ("Carriers", "carrier"),
                       ("Line types", "line_type")):
        charts += f"<h2>{title}</h2>"
        for name, count in Counter(r[key] for r in good).most_common(8):
            charts += (f"<div class=bar><span>{esc(name)}</span><i style='width:"
                       f"{300 * count // len(good)}px'></i> {count}</div>")
    head = "".join(f"<th>{f}</th>" for f in FIELDS)
    body = "".join("<tr>" + "".join(f"<td>{esc(r.get(f, ''))}</td>" for f in FIELDS)
                   + "</tr>" for r in rows)
    with open(path, "w", encoding="utf-8") as f:
        f.write(f"""<!doctype html><meta charset="utf-8"><title>NumIntel report</title>
<style>body{{font-family:sans-serif;margin:24px}}.bar span{{display:inline-block;width:220px}}
.bar i{{display:inline-block;height:12px;background:#0a8f9c}}.wrap{{overflow:auto}}
table{{border-collapse:collapse;font-size:13px}}td,th{{border:1px solid #ccc;padding:4px 8px}}
</style><h1>NumIntel report</h1><p>{datetime.now():%d-%m-%Y %H:%M} &middot;
{len(good)} done, {len(rows) - len(good)} failed</p>{charts}
<h2>Results</h2><div class=wrap><table><tr>{head}</tr>{body}</table></div>""")


def write_pdf(path, rows, good):
    from reportlab.graphics.charts.barcharts import HorizontalBarChart
    from reportlab.graphics.shapes import Drawing
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Table

    styles = getSampleStyleSheet()
    cell = lambda v: Paragraph(html.escape(str(v)), styles["BodyText"])
    story = [Paragraph("NumIntel report", styles["Title"]),
             Paragraph(f"{datetime.now():%d-%m-%Y %H:%M} - {len(good)} done, "
                       f"{len(rows) - len(good)} failed", styles["BodyText"])]
    for title, key in (("Countries", "country"), ("Carriers", "carrier"),
                       ("Line types", "line_type")):
        top = Counter(r[key] for r in good).most_common(6)[::-1]
        if not top:
            continue
        drawing = Drawing(600, 130)
        chart = HorizontalBarChart()
        chart.x, chart.y, chart.width, chart.height = 180, 10, 380, 110
        chart.data = [[c for _, c in top]]
        chart.categoryAxis.categoryNames = [str(n)[:30] for n, _ in top]
        chart.valueAxis.valueMin = 0
        chart.bars[0].fillColor = colors.teal
        drawing.add(chart)
        story += [Paragraph(title, styles["Heading2"]), drawing]
    columns = ["number", "status", "country", "region", "carrier", "line_type", "note"]
    table = Table([columns] + [[cell(r.get(c, "")) for c in columns] for r in rows],
                  colWidths=[100, 45, 80, 100, 100, 85, 260], repeatRows=1)
    table.setStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ("VALIGN", (0, 0), (-1, -1), "TOP")])
    story += [Paragraph("Results", styles["Heading2"]), table]
    SimpleDocTemplate(path, pagesize=landscape(A4), leftMargin=30,
                      rightMargin=30).build(story)


def write_xlsx(path, table):
    from openpyxl import Workbook
    from openpyxl.styles import Font
    book = Workbook()
    sheet = book.active
    sheet.title = "NumIntel"
    sheet.append(FIELDS)
    for row in table:
        sheet.append(row)
    for c in sheet[1]:
        c.font = Font(bold=True)
    for column in sheet.columns:
        sheet.column_dimensions[column[0].column_letter].width = 22
    book.save(path)


def write_csv(path, table):
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        csv.writer(f).writerows([FIELDS] + table)


def export(rows, formats=None):
    if formats is None:
        answer = input("\nSave as csv, xlsx, html, pdf (comma separated), "
                       "'all', or Enter = no: ")
        formats = answer.lower().replace(" ", "")
    wanted = ["csv", "xlsx", "html", "pdf"] if formats == "all" else [
        x for x in formats.split(",") if x]
    if not wanted:
        return
    os.makedirs(REPORT_DIR, exist_ok=True)
    base = os.path.join(REPORT_DIR, f"NumIntel_{datetime.now():%Y%m%d_%H%M%S_%f}")
    table = [[safe_cell(r.get(f, "")) for f in FIELDS] for r in rows]
    good = [r for r in rows if r.get("status") == "OK"]
    for kind in wanted:
        path = f"{base}.{kind}"
        try:
            if kind == "csv":
                write_csv(path, table)
            elif kind == "xlsx":
                write_xlsx(path, table)
            elif kind == "html":
                write_html(path, rows, good)
            elif kind == "pdf":
                write_pdf(path, rows, good)
            else:
                print(red(f"Unknown format: {kind}"))
                continue
            print(green(f"Saved {path}"))
        except ImportError as e:
            print(yellow(f"{kind} needs the missing module '{e.name}'."))
        except OSError as e:
            print(red(f"Could not save {kind}: {e.strerror}"))


def apply_filter(rows, country="", carrier_name=""):
    return [r for r in rows if country.lower() in r["country"].lower()
            and carrier_name.lower() in r["carrier"].lower()]


# ---------------------------------------------------------------- modes

def dropped_path(text):
    """A file dragged onto the terminal arrives quoted or escaped."""
    try:
        parts = shlex.split(text)
    except ValueError:
        parts = []
    for candidate in [text.strip()] + (parts if len(parts) == 1 else []):
        path = os.path.expanduser(candidate)
        if os.path.isfile(path):
            return path
    return None


def single(config, raw=None, formats=None, fresh=False):
    if raw is None:
        raw = input("\nEnter phone number (e.g. +918912345678): ").strip()
    number = clean_number(raw, config["DEFAULT_COUNTRY"])
    if not number:
        print(red("❌ Invalid number."))
        return
    db = database()
    info = (not fresh and from_cache(db, number, config)) or lookup(number, config)
    remember(db, info, config)
    show(info)
    export([info], formats)


def read_numbers(path, country):
    """Return (unique valid numbers, failed rows, duplicate count)."""
    numbers, failed, duplicates = {}, [], 0
    with open(path, encoding="utf-8-sig", errors="replace") as f:
        for line in f:
            # In CSV files, use the first column that looks like a phone number
            fields = [x.strip().strip('"') for x in re.split(r"[,;\t]", line)]
            raw = next((x for x in fields if len(re.sub(r"\D", "", x)) >= 7), "")
            if not raw:
                if any(c.isdigit() for c in line):
                    failed.append({"number": line.strip(), "status": "FAILED",
                                   "note": "No phone number found"})
                continue
            number = clean_number(raw, country)
            if not number:
                failed.append({"number": raw, "status": "FAILED",
                               "note": "Invalid number"})
            elif number in numbers:
                duplicates += 1
            else:
                numbers[number] = None
    return list(numbers), failed, duplicates


def bulk(config, path=None, args=None):
    if path is None:
        print("\nSelect your number list...")
        path = pick_file()
    if not path:
        print(yellow("No file selected."))
        return
    path = dropped_path(path)
    if not path:
        print(red("❌ File not found."))
        return
    try:
        numbers, failed, duplicates = read_numbers(path, config["DEFAULT_COUNTRY"])
    except OSError as e:
        print(red(f"❌ Cannot read file: {e.strerror}"))
        return
    print(f"\n📄 {os.path.basename(path)}: {len(numbers)} valid, "
          f"{duplicates} duplicates removed, {len(failed)} invalid")

    db = database()
    job = hashlib.sha256("|".join(sorted(numbers)).encode()).hexdigest()
    done = {n: json.loads(d) for n, d in
            db.execute("SELECT number, data FROM job WHERE id=?", (job,))}
    if done:
        if args:
            resume = not args.fresh
        else:
            resume = input(f"Unfinished run found ({len(done)} done). "
                           "Continue it? [Y/n]: ").strip().lower() != "n"
        if not resume:
            done = {}
            with db:
                db.execute("DELETE FROM job WHERE id=?", (job,))

    def finished(info):
        done[info["number"]] = info
        remember(db, info, config)
        with db:
            db.execute("REPLACE INTO job VALUES(?,?,?)",
                       (job, info["number"], json.dumps(info)))
        progress(len(done), len(numbers))

    todo = []
    for number in numbers:
        if number in done:
            continue
        cached = None if (args and args.fresh) else from_cache(db, number, config)
        if cached:
            finished(cached)
        else:
            todo.append(number)
    errors = []
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        futures = {pool.submit(lookup, n, config): n for n in todo}
        for future in as_completed(futures):
            try:
                finished(future.result())
            except Exception as e:
                errors.append({"number": futures[future], "status": "FAILED",
                               "note": f"Lookup error ({type(e).__name__})"})
    print("\n")
    if not errors:  # keep the run only if something is left to retry
        with db:
            db.execute("DELETE FROM job WHERE id=?", (job,))
    failed += errors

    results = sorted(done.values(), key=lambda r: (r["country"], r["region"]))
    if args:
        country, name = args.country, args.carrier
    else:
        country = input("Filter by country (Enter = all): ").strip()
        name = input("Filter by carrier (Enter = all): ").strip()
    results = apply_filter(results, country, name)
    for info in results:
        show(info)
    if country or name:
        failed_shown = []  # filtered reports hold matching results only
    else:
        failed_shown = failed
    print(bold(f"\nSummary: {green(f'{len(results)} shown')}, "
               f"{red(f'{len(failed)} failed')}, {duplicates} duplicates"))
    if results:
        statistics(results)
    for row in failed:
        print(red(f"  ✗ {row['number'][:40]!r}: {row['note']}"))
    if results or failed_shown:
        export(results + failed_shown, args.export if args else None)


def statistics(results):
    for title, key in (("Countries", "country"), ("Carriers", "carrier"),
                       ("Line types", "line_type")):
        print(bold(f"\n{title}"))
        for name, count in Counter(r[key] for r in results).most_common(5):
            print(f"  {name[:28]:<28} {count:>4}  {cyan('▇' * (20 * count // len(results)))}")


def parse_args():
    parser = argparse.ArgumentParser(prog="numintel",
                                     description="No options opens the menu.")
    source = parser.add_mutually_exclusive_group()
    source.add_argument("-n", "--number", help="look up one number")
    source.add_argument("-f", "--file", help="bulk lookup from a .txt or .csv file")
    parser.add_argument("--export", default="", help="csv,xlsx,html,pdf or all")
    parser.add_argument("--country", default="", help="filter bulk results")
    parser.add_argument("--carrier", default="", help="filter bulk results")
    parser.add_argument("--fresh", action="store_true",
                        help="ignore cache and unfinished runs (may cost credits)")
    return parser.parse_args()


def main():
    args = parse_args()
    config = load_config()
    if args.number:
        single(config, args.number, args.export, args.fresh)
        return
    if args.file:
        bulk(config, args.file, args)
        return
    banner(config)
    actions = {"1": single, "2": bulk, "3": settings_menu, "4": test_keys,
               "5": history_menu}
    labels = ["Single number lookup", "Bulk lookup from file", "Settings (API keys)",
              "Test API keys", "History"]
    while True:
        print()
        for key, label in enumerate(labels, 1):
            print(bold(f"  [{key}] ") + label)
        print(bold("  [0] ") + "Exit")
        print("  Tip: drag a number list here and press Enter, "
              "or type 'banner' for a new look")
        choice = input(cyan("\nNumIntel > ")).strip()
        if choice == "0":
            print("Goodbye!")
            return
        if choice.lower() == "banner":
            config["BANNER_INDEX"] = (config["BANNER_INDEX"] + 1) % len(BANNER_FONTS)
            save_config(config)
            render_banner(config["BANNER_INDEX"])
        elif choice in actions:
            actions[choice](config)
        elif dropped_path(choice):
            bulk(config, dropped_path(choice))
        else:
            print(red("❌ Invalid choice."))


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):  # EOFError = Ctrl+D
        _quit()
