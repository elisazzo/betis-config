import os, re, subprocess, sys
from bs4 import BeautifulSoup

URL = "https://en.realbetisbalompie.es/tickets"
MATCHES = {
    "208764": "Real Betis v Arsenal (20 Jan)",
    "24703": "Real Betis v Alaves (4 Jan)",
    "24724": "Real Betis v Deportivo (17 Jan)",
}
ARSENAL_URL = "https://en.realbetisbalompie.es/tipos-entradas/208764/2027"
TOPIC = os.environ["NTFY_TOPIC"]
STATE = ".state"
os.makedirs(STATE, exist_ok=True)


def notify(key, title, body, tags, click=None):
    marker = os.path.join(STATE, re.sub(r"[^a-z0-9]+", "-", key.lower()))
    if os.path.exists(marker):
        print("already alerted:", key)
        return
    subprocess.run(
        ["curl", "-fsS", "-o", "/dev/null",
         "-H", "Priority: urgent", "-H", f"Tags: {tags}",
         "-H", f"Title: {title}", "-H", f"Click: {click or URL}",
         "-d", body, f"https://ntfy.sh/{TOPIC}"],
        check=True)
    open(marker, "w").close()


r = subprocess.run(
    ["curl", "-sL", "-A", "Mozilla/5.0", "-w", "\n%{http_code}", URL],
    capture_output=True, text=True)
html, _, code = r.stdout.rpartition("\n")
print("HTTP", code)
blocked = code != "200" or re.search(r"just a moment|captcha|access denied|cf-chl", html, re.I)
if blocked:
    notify("blocked", "Ticket watcher BLOCKED",
           f"The Betis site returned HTTP {code} or a challenge page. The watcher cannot see the tickets page.",
           "warning")
    sys.exit(1)

soup = BeautifulSoup(html, "html.parser")
for mid, name in MATCHES.items():
    row = soup.find(id=f"match_{mid}")
    a = row.select_one(".btn-wrapper a") if row else None
    label = a.get_text(strip=True).lower() if a else ""
    print(mid, name, "->", label or "MISSING")
    if not row:
        notify(f"missing-{mid}", f"{name}: row missing",
               "The match row disappeared from the tickets page. It may have been removed or the layout changed.",
               "question")
    elif label and label != "notify me":
        notify(f"{mid}-{label}", f"TICKETS: {name}",
               f"The ticket button changed from 'notify me' to '{label}'. Tap to open the tickets page.",
               "rotating_light,soccer")


# Arsenal detail page: alert if the "notify me" button changes or disappears
r = subprocess.run(
    ["curl", "-sL", "-A", "Mozilla/5.0", "-w", "\n%{http_code}", ARSENAL_URL],
    capture_output=True, text=True)
html, _, code = r.stdout.rpartition("\n")
print("Arsenal page HTTP", code)
if code != "200" or re.search(r"just a moment|captcha|access denied|cf-chl", html, re.I):
    notify("blocked-arsenal-page", "Ticket watcher BLOCKED",
           f"The Arsenal tickets page returned HTTP {code} or a challenge page.", "warning")
    sys.exit(1)
labels = sorted({" ".join(a.get_text().split()).lower()
                 for a in BeautifulSoup(html, "html.parser").select("a.buy-tickets")})
print("Arsenal page buttons ->", labels or "NONE")
if labels != ["notify me"]:
    key = "arsenal-page-" + ("-".join(labels) or "none")
    notify(key, "ARSENAL TICKETS - CHECK NOW",
           f"The Arsenal page button changed from 'notify me' to: {', '.join(labels) or 'no button found'}. Tap to open.",
           "rotating_light,soccer", ARSENAL_URL)
