#!/usr/bin/env python3
"""Post new ShoppinGenie deals from deals.json to Telegram channel @dhan2deal."""
import json, os, sys, time, urllib.parse, urllib.request

TOKEN = os.environ.get("BOT_TOKEN", "").strip()
CHAT = os.environ.get("CHAT_ID", "@dhan2deal")
AFF_TAG = "dualwarez-21"
VIGLINK_KEY = "a7e37b5f6ff1de9cb410158b1013e54a"
MAX_PER_RUN = 25
STATE_FILE = "state.json"


def tg(method, payload):
    url = "https://api.telegram.org/bot%s/%s" % (TOKEN, method)
    data = urllib.parse.urlencode({k: v for k, v in payload.items() if v is not None}).encode()
    req = urllib.request.Request(url, data=data)
    try:
        with urllib.request.urlopen(req, timeout=40) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        return {"ok": False, "error": e.read().decode()[:300]}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def aff_url(deal_url):
    u = urllib.parse.urlsplit(deal_url)
    q = [(k, v) for (k, v) in urllib.parse.parse_qsl(u.query, keep_blank_values=True) if k != "tag"]
    q.append(("tag", AFF_TAG))
    return urllib.parse.urlunsplit((u.scheme, u.netloc, u.path, urllib.parse.urlencode(q), ""))


def viglink(url):
    return "https://redirect.viglink.com?u=%s&key=%s&prodOvrd=RAC&opt=false" % (urllib.parse.quote(url, safe=""), VIGLINK_KEY)


def tiny(url):
    enc = urllib.parse.quote(url, safe="")
    candidates = [
        ("https://tinyurl.com/api-create.php?url=" + enc, ("https://tinyurl.com/",)),
        ("https://is.gd/create.php?format=simple&url=" + enc, ("https://is.gd/",)),
        ("https://v.gd/create.php?format=simple&url=" + enc, ("https://v.gd/",)),
        ("https://clck.ru/--?url=" + enc, ("https://clck.ru/",)),
    ]
    for api, prefixes in candidates:
        try:
            req = urllib.request.Request(api, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=15) as r:
                out = r.read().decode().strip()
            if out.startswith(prefixes):
                return out
        except Exception:
            pass
    return url


def more_url(title, store):
    kw = " ".join(title.split()[:5])
    if store == "Flipkart":
        raw = "https://www.flipkart.com/search?q=" + urllib.parse.quote_plus(kw)
    elif store == "Myntra":
        raw = "https://www.myntra.com/search?rawQuery=" + urllib.parse.quote_plus(kw)
    else:
        raw = "https://www.amazon.in/s?k=%s&tag=%s" % (urllib.parse.quote_plus(kw), AFF_TAG)
    return tiny(viglink(raw))


def build_caption(d):
    price = float(d.get("price") or 0)
    reg = float(d.get("regular_price") or 0)
    disc = float(d.get("discount_pct") or 0)
    label = "Loot 🔥" if disc >= 50 else "Deal ⚡"
    line1 = "%s ₹%s (final) | Regular: %s" % (label, format(int(round(price)), ","), format(int(round(reg)), ","))
    return "%s\n%s\n\n%s\n\nmore : %s" % (
        line1, d["title"], tiny(aff_url(d["deal_url"])), more_url(d["title"], d.get("store", "")))


def main():
    if not TOKEN:
        print("NO BOT_TOKEN; skipping posting")
        return 0
    with open("deals.json", encoding="utf-8") as f:
        feed = json.load(f)
    try:
        with open(STATE_FILE, encoding="utf-8") as f:
            state = json.load(f)
    except Exception:
        state = {"seen": []}
    seen = list(state.get("seen", []))
    seen_set = set(seen)
    fresh = [d for d in feed.get("deals", []) if d.get("source_id") not in seen_set
             and (d.get("deal_status") or "ACTIVE") == "ACTIVE" and d.get("price", 0) > 0]
    fresh.sort(key=lambda d: d.get("timestamp") or 0, reverse=True)
    posted = 0
    for d in fresh[:MAX_PER_RUN]:
        cap = build_caption(d)
        ok = False
        if d.get("image_url"):
            # Use sendMessage with preview so image appears compact (small thumbnail like old format) instead of large expanded sendPhoto card
            r = tg("sendMessage", {"chat_id": CHAT, "text": d["image_url"] + "

" + cap, "disable_web_page_preview": "false"})
            ok = bool(r.get("ok"))
            if not ok:
                print("sendPhoto failed:", r.get("error") or r.get("description"))
        if not ok:
            r = tg("sendMessage", {"chat_id": CHAT, "text": cap, "disable_web_page_preview": "false"})
            ok = bool(r.get("ok"))
            if not ok:
                print("sendMessage failed:", r.get("error") or r.get("description"))
        if ok:
            seen.append(d["source_id"])
            posted += 1
            print("POSTED", d["source_id"], "|", d["title"][:60], d["price"])
            time.sleep(2)
        else:
            break
    state["seen"] = seen[-4000:]
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f)
    print("posted this run:", posted, "pending:", max(0, len(fresh) - posted))
    return 0


if __name__ == "__main__":
    sys.exit(main())
