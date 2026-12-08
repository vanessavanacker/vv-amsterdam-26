"""Schedule (or test) Amsterdam 26 push reminders via the OneSignal REST API.

Run from GitHub Actions: Actions -> "Push reminders" -> Run workflow.
Needs repo secret ONESIGNAL_REST_API_KEY. Re-running is safe: each reminder
has a fixed idempotency key, so OneSignal won't create duplicates.
"""
import json, os, sys, uuid, urllib.request, urllib.error

APP_ID = "df492573-d259-4878-bea6-eeb053d06fa2"
URL = "https://vanessavanacker.github.io/vv-amsterdam-26/"
FILTER = [{"field": "tag", "key": "trip", "relation": "=", "value": "ams26"}]

# Amsterdam local times (CET, UTC+1 in December)
REMINDERS = [
    ("2026-12-21 14:00", "Welcome to Amsterdam", "Check in at the Mandarin, Hermès from 15:30, De Kas dinner 19:30."),
    ("2026-12-21 18:45", "De Kas at 19:30", "About 15 min by taxi. Leave the Mandarin by 19:10."),
    ("2026-12-22 08:30", "Today in Amsterdam", "Kusama 10:00, De Bijenkorf 14:30, Blauw 18:00, Light Festival, then Door 74."),
    ("2026-12-22 09:40", "Kusama at 10:00", "Stedelijk, next door. Entry window 10:00–10:15."),
    ("2026-12-22 15:00", "Book Door 74 for tonight", "Text +31 6 3404 5122 for a table after dinner (~21:00)."),
    ("2026-12-22 17:30", "Blauw at 18:00", "About 10 min by taxi. Table for 4 until 20:00."),
    ("2026-12-23 09:30", "Today in Amsterdam", "Free morning. Stoop & Stoop lunch, Cornerstore dinner in Noord."),
    ("2026-12-23 12:00", "Stoop & Stoop at 12:30", "Lange Leidsedwarsstraat 82, table for 6. About 10 min by taxi."),
]

def send(key, heading, body, send_after=None, idem=None):
    payload = {"app_id": APP_ID, "target_channel": "push", "filters": FILTER,
               "headings": {"en": heading}, "contents": {"en": body}, "url": URL}
    if send_after:
        payload["send_after"] = send_after + ":00 GMT+0100"
    if idem:
        payload["idempotency_key"] = idem
    req = urllib.request.Request("https://api.onesignal.com/notifications?c=push",
                                 data=json.dumps(payload).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "Authorization": "Key " + key})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            out = json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        out = {"http_error": e.code, "body": e.read().decode()[:500]}
    print(f"{send_after or 'now':>16}  {heading:<28} -> {out}")
    return "errors" not in out and "http_error" not in out

def main():
    key = os.environ.get("ONESIGNAL_REST_API_KEY")
    if not key:
        sys.exit("Missing ONESIGNAL_REST_API_KEY secret")
    mode = (sys.argv[1] if len(sys.argv) > 1 else "test").lower()
    if mode == "test":
        ok = send(key, "Amsterdam 26 test", "Reminders are working. See you on Dec 21!")
    else:
        ok = all([send(key, h, b, t, str(uuid.uuid5(uuid.NAMESPACE_URL, f"ams26|{t}|{h}"))) for t, h, b in REMINDERS])
    sys.exit(0 if ok else 1)

if __name__ == "__main__":
    main()
