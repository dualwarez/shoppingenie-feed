#!/usr/bin/env python3
"""Fetch deals from shoppingenie.in (direct, no API key) -> deals.json"""
import json, re, sys, time, urllib.request, datetime

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"
BS = chr(92)


def fetch(url):
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-IN,en;q=0.9",
    })
    with urllib.request.urlopen(req, timeout=40) as r:
        return r.read().decode("utf-8", "ignore")


def parse_array(text, key):
    i = text.find('"%s":' % key)
    if i < 0:
        return None
    start = text.find('[', i)
    if start < 0:
        return None
    depth = 0
    instr = False
    esc = False
    for p in range(start, len(text)):
        c = text[p]
        if instr:
            if esc:
                esc = False
            elif c == BS:
                esc = True
            elif c == '"':
                instr = False
            continue
        if c == '"':
            instr = True
        elif c == '[':
            depth += 1
        elif c == ']':
            depth -= 1
            if depth == 0:
                try:
                    return json.loads(text[start:p + 1])
                except Exception:
                    return None
    return None


def extract(html):
    # Next.js RSC payload escapes quotes as \" inside push chunks
    variants = [html]
    try:
        variants.append(html.replace(BS + '"', '"').replace(BS + BS, BS))
    except Exception:
        pass
    for t in variants:
        deals = parse_array(t, 'initialDeals')
        if deals:
            return deals
    return []


def normalize(d):
    link = d.get("link") or ""
    site = (d.get("site") or "").lower()
    store = {"amazon": "Amazon", "flipkart": "Flipkart", "myntra": "Myntra"}.get(site, d.get("site") or "Store")
    price = float(d.get("price") or 0)
    reg = float(d.get("regularPrice") or 0)
    mrp = float(d.get("mrp") or 0)
    if reg > price > 0:
        mrp = reg
    drop = d.get("dropPercentage")
    if not drop and mrp > price > 0:
        drop = round((1 - price / mrp) * 100)
    return {
        "title": (d.get("title") or "").strip(),
        "price": price,
        "regular_price": mrp,
        "deal_url": link,
        "image_url": d.get("image") or "",
        "category": d.get("category") or "General",
        "store": store,
        "source_id": d.get("uniqueKey") or (link[-24:] if link else d.get("title") or ""),
        "discount_pct": int(drop or 0),
        "is_lowest": bool(d.get("isLowestPrice")),
        "worth_score": round(float(d.get("worthScore") or 0), 1),
        "deal_status": d.get("dealStatus") or "",
        "timestamp": d.get("timestamp") or 0,
    }


def main():
    out = {"fetched_at": datetime.datetime.utcnow().isoformat() + "Z", "source": "shoppingenie.in", "deals": []}
    errs = []
    for url in ["https://shoppingenie.in/", "https://shoppingenie.in/deals"]:
        try:
            html = fetch(url)
            raw = extract(html)
            print(url, "html", len(html), "raw deals", len(raw))
            for d in raw:
                n = normalize(d)
                if n["title"] and n["price"] > 0 and n["deal_url"]:
                    out["deals"].append(n)
        except Exception as e:
            errs.append("%s: %s" % (url, e))
    seen = set()
    uniq = []
    for d in out["deals"]:
        k = d["source_id"] or d["deal_url"]
        if k in seen:
            continue
        seen.add(k)
        uniq.append(d)
    out["deals"] = uniq
    if errs:
        out["errors"] = errs
    with open("deals.json", "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1, ensure_ascii=False)
    print("TOTAL", len(uniq), "errors", errs)
    return 0 if uniq else 1


if __name__ == "__main__":
    sys.exit(main())
