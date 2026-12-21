"""Schedule (or test) Amsterdam 26 push reminders via the OneSignal REST API.

Run from GitHub Actions: Actions -> "Push reminders" -> Run workflow.
Needs repo secret ONESIGNAL_REST_API_KEY.

Modes
  test      send one notification now
  schedule  sync OneSignal with REMINDERS below: queue anything missing and
            cancel queued reminders that are no longer in the list (or whose
            time/wording changed). Safe to re-run after every plan change.
  list      show what is currently queued, change nothing
"""
import datetime as dt
import json, os, sys, uuid, urllib.request, urllib.error

APP_ID = "df492573-d259-4878-bea6-eeb053d06fa2"
URL = "https://vanessavanacker.github.io/vv-amsterdam-26/"
# Everyone on the trip: tagged with the trip, or with any of the group's names
GROUP = ["VV", "Lydia", "Dipali", "Samir", "Kara"]
FILTER = [{"field": "tag", "key": "trip", "relation": "=", "value": "ams26"}]
for _n in GROUP:
    FILTER += [{"operator": "OR"}, {"field": "tag", "key": "who", "relation": "=", "value": _n}]
AUD = "ams26-aud3"  # bump when the audience rules change, so queued reminders are re-sent with them
API = "https://api.onesignal.com"
CET = dt.timezone(dt.timedelta(hours=1))  # Amsterdam in December

# (Amsterdam local time, title, message[, only these names])
REMINDERS = [
    ("2026-12-11 15:00", "T-minus 10 days",
     "De Kas, Kusama, a mountain of rijsttafel and a door with no sign. Start stretching. Last ideas? Add or ♥ them in the app."),
    ("2026-12-14 15:00", "One week. Pack accordingly",
     "Amsterdam in December: 41–46°F (5–8°C) and rain with opinions. Bring a real coat and shoes that respect cobblestones."),
    ("2026-12-18 15:00", "Three sleeps",
     "Tables locked: De Kas, Kusama, Blauw, Stoop & Stoop. One rule: bikes always have right of way. Even when they're wrong."),
    ("2026-12-20 15:00", "Tomorrow. Actually tomorrow.",
     "Passport, charger, stretchy trousers for the rijsttafel. Schiphol's passport line tests patience. See you at the Mandarin."),
    ("2026-12-21 14:00", "Welkom in Amsterdam",
     "Drop the bags, not the pace: P.C. Hooftstraat at 15:30, Loewe at 16:30, De Kas at 19:30. Jet lag is a state of mind."),
    ("2026-12-21 18:45", "Greenhouse o'clock",
     "De Kas at 19:30. Taxi out of the Mandarin by 19:10, the vegetables won't wait."),
    ("2026-12-22 08:30", "Tuesday, fully loaded",
     "Kusama 10:00, brunch at Ted’s 12:00, Bijenkorf 14:30, Blauw 18:00, lights cruise 21:00, then a speakeasy. Hydrate accordingly."),
    ("2026-12-22 09:40", "Dots incoming",
     "Kusama at 10:00, entry by 10:15. It's next door, so 'traffic' is not an excuse."),
    ("2026-12-22 15:00", "Psst. Door 74.",
     "Speakeasies don't do walk-ins. Text +31 6 3404 5122 for a table around 21:00."),
    ("2026-12-22 17:30", "Rijsttafel roll call",
     "Blauw at 18:00, table for 4, out by 20:00. There will be many small bowls. Pace yourselves."),
    ("2026-12-22 20:15", "All aboard at 21:00",
     "Stromma cruise from Leidsebosje 2, Leidseplein. Taxi from Blauw is about 10 minutes — boats don't do Amsterdam time."),
    ("2026-12-23 09:30", "Last day, make it count",
     "Slow morning, Stoop & Stoop for lunch, then dinner across the IJ at Cornerstore. Ferry selfie optional."),
    ("2026-12-23 12:00", "Stamppot is calling",
     "Stoop & Stoop at 12:30, table for 6. Lange Leidsedwarsstraat 82, about 10 minutes by taxi."),
    ("2026-12-23 16:00", "Safe travels, you two",
     "Dipali & Samir: flight at 19:30, leave the centre by 16:45. It was a pleasure doing Amsterdam with you.", ["Dipali", "Samir"]),
    ("2026-12-23 17:45", "Northbound",
     "Cornerstore at 19:00, Papaverweg 11 in Noord. Taxi is 15 minutes, the ferry is the scenic route.", ["VV", "Lydia", "Kara"]),
    # Only VV & Lydia
    ("2026-12-24 07:45", "Road trip day",
     "Taxi to Schiphol by 08:15, Sixt pick-up at 09:00 (Schiphol Plaza). Licences and passports, both of you.", ["VV", "Lydia"]),
    ("2026-12-27 09:30", "Westward, ho",
     "Leave Roeselare by 10:00. Sixt return at Schiphol by 14:00, KLM to JFK at 17:15. Tot ziens, Europe.", ["VV", "Lydia"]),
]


def call(key, method, path, payload=None):
    req = urllib.request.Request(API + path, method=method,
                                 data=json.dumps(payload).encode() if payload is not None else None,
                                 headers={"Content-Type": "application/json", "Authorization": "Key " + key})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        return {"http_error": e.code, "body": e.read().decode()[:500]}


def epoch(local):
    return int(dt.datetime.strptime(local, "%Y-%m-%d %H:%M").replace(tzinfo=CET).timestamp())


def fingerprint(t, heading, body, salt=""):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"{AUD}|{t}|{heading}|{body}|{salt}"))


def queued(key):
    """Reminders already queued in OneSignal and not yet sent or cancelled."""
    now, out, offset = int(dt.datetime.now(dt.timezone.utc).timestamp()), [], 0
    while True:
        page = call(key, "GET", f"/notifications?app_id={APP_ID}&limit=50&offset={offset}&kind=1")
        if "http_error" in page:
            sys.exit(f"Could not list notifications: {page}")
        items = page.get("notifications", [])
        for n in items:
            if n.get("canceled") or n.get("completed_at") or (n.get("send_after") or 0) <= now:
                continue
            out.append(n)
        offset += len(items)
        if not items or offset >= page.get("total_count", 0):
            return out


def audience(who):
    if not who:
        return FILTER
    f = []
    for i, name in enumerate(who):
        if i:
            f.append({"operator": "OR"})
        f.append({"field": "tag", "key": "who", "relation": "=", "value": name})
    return f


def send(key, heading, body, t=None, who=None, name=None, salt=""):
    payload = {"app_id": APP_ID, "target_channel": "push", "filters": audience(who),
               "headings": {"en": heading}, "contents": {"en": body}, "url": URL, "name": name or AUD}
    if t:
        payload["send_after"] = t + ":00 GMT+0100"
        payload["idempotency_key"] = fingerprint(t, heading, body, salt)
    out = call(key, "POST", "/notifications?c=push", payload)
    ok = "errors" not in out and "http_error" not in out
    if not ok and who and "not subscribed" in str(out.get("errors")):
        print(f"  {'waiting' if t else 'not sent'} {t or 'now':>16}  {heading:<28} no phone with reminders on is set to {' or '.join(who)}")
        return bool(t)
    if ok and t:
        chk = call(key, "GET", f"/notifications/{out.get('id', '')}?app_id={APP_ID}")
        if chk.get("canceled") or chk.get("send_after") != epoch(t) or chk.get("headings", {}).get("en") != heading:
            print(f"  NOT QUEUED {t:>16}  {heading:<28} OneSignal accepted the call but the read-back shows "
                  f"canceled={chk.get('canceled')}, send_after={chk.get('send_after')} (wanted {epoch(t)})")
            return False
    print(f"  {'queued' if t else 'sent  '} {t or 'now':>16}  {heading:<28} {'' if ok else out}")
    return ok


def main():
    key = os.environ.get("ONESIGNAL_REST_API_KEY")
    if not key:
        sys.exit("Missing ONESIGNAL_REST_API_KEY secret")
    mode = (sys.argv[1] if len(sys.argv) > 1 else "test").lower()

    if mode == "nudge":
        to = [n.strip() for n in os.environ.get("NUDGE_TO", "").split(",") if n.strip()]
        title, msg = os.environ.get("NUDGE_TITLE", "").strip(), os.environ.get("NUDGE_MESSAGE", "").strip()
        at = os.environ.get("NUDGE_AT", "").strip() or None  # "YYYY-MM-DD HH:MM" Amsterdam time
        if not (title and msg):
            sys.exit("nudge needs title and message")
        # salt with the run id: a cancelled nudge requeued later must get a fresh idempotency key
        sys.exit(0 if send(key, title, msg, t=at, who=to or None, name="ams26-nudge",
                           salt=os.environ.get("GITHUB_RUN_ID", "")) else 1)

    if mode == "who":
        page = call(key, "GET", f"/players?app_id={APP_ID}&limit=300")
        if "http_error" in page:
            sys.exit(f"players lookup failed: {page}")
        now = dt.datetime.now().timestamp()
        for pl in sorted(page.get("players", []), key=lambda x: -(x.get("last_active") or 0)):
            tags = pl.get("tags") or {}
            last = dt.datetime.fromtimestamp(pl.get("last_active") or 0, CET).strftime("%b %d")
            stale = "INVALID" if pl.get("invalid_identifier") else ("quiet" if now - (pl.get("last_active") or 0) > 7 * 86400 else "active")
            print(f"  device {pl.get('id','')[:8]}  who={tags.get('who','-'):<7} trip={tags.get('trip','-'):<6} "
                  f"mode={tags.get('mode','-'):<12} last seen {last}  {stale}")
        sys.exit(0)

    if mode == "test":
        sys.exit(0 if send(key, "Amsterdam 26 test", "Reminders are working. See you on Dec 21!") else 1)

    have = queued(key)
    if mode == "sent":
        page = call(key, "GET", f"/notifications?app_id={APP_ID}&limit=20&offset=0&kind=1")
        for n in page.get("notifications", []):
            if n.get("completed_at") and not n.get("canceled"):
                when = dt.datetime.fromtimestamp(n["completed_at"], CET).strftime("%Y-%m-%d %H:%M")
                print(f"  sent {when}  {n.get('headings', {}).get('en', ''):<30} delivered {n.get('successful', 0)}, failed {n.get('failed', 0)}, errored {n.get('errored', 0)}")
        return

    if mode == "list":
        for n in sorted(have, key=lambda n: n.get("send_after", 0)):
            when = dt.datetime.fromtimestamp(n["send_after"], CET).strftime("%Y-%m-%d %H:%M")
            print(f"  {when}  {n.get('headings', {}).get('en', '')}  ({n['id']})")
        print(f"{len(have)} queued")
        return

    now = int(dt.datetime.now(dt.timezone.utc).timestamp())
    want = {(epoch(r[0]), r[1], r[2]): r for r in REMINDERS if epoch(r[0]) > now}
    ok = True
    print("Cancelling reminders that are no longer in the plan:")
    for n in have:
        if n.get("name") == "ams26-nudge":
            continue  # one-off nudges are not managed by the sync
        k = (n.get("send_after"), n.get("headings", {}).get("en"), n.get("contents", {}).get("en"))
        if k in want and n.get("name") == AUD:
            del want[k]  # already queued exactly as planned
            continue
        r = call(key, "DELETE", f"/notifications/{n['id']}?app_id={APP_ID}")
        ok &= "http_error" not in r
        print(f"  cancelled  {k[1]}  ({n['id']}) {'' if 'http_error' not in r else r}")
    print("Queueing new or changed reminders:")
    for _, r in sorted(want.items()):
        ok &= send(key, r[1], r[2], r[0], r[3] if len(r) > 3 else None)
    if not want:
        print("  nothing new")
    print("Verifying against OneSignal:")
    seen = {}
    for n in queued(key):
        if n.get("name") == "ams26-nudge":
            continue
        k = (n.get("send_after"), n.get("headings", {}).get("en"), n.get("contents", {}).get("en"))
        seen[k] = seen.get(k, 0) + 1
    plan = {(epoch(r[0]), r[1], r[2]) for r in REMINDERS if epoch(r[0]) > now}
    bad = False
    for k in sorted(plan):
        if seen.get(k, 0) != 1:
            bad = True
            print(f"  WRONG: '{k[1]}' is queued {seen.get(k, 0)} times, expected 1")
    for k in sorted(set(seen) - plan):
        bad = True
        print(f"  WRONG: '{k[1]}' is queued but not in the plan")
    if bad:
        sys.exit("Queue does not match the plan")
    print(f"  verified: all {len(plan)} future reminders queued exactly once, nothing extra")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
