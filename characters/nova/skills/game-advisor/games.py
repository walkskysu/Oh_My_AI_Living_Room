#!/usr/bin/env python3
"""Nova's game helper: Steam store search, game details and current deals.

Standard library only (Python 3.8+ on Linux / macOS / Windows).

  python games.py search 黑神话 [--cc cn] [--limit 8]
  python games.py info 2358720 [1426210 ...] [--cc cn]      (Steam app ids, or a name: the first search hit)
  python games.py deals [--cc cn] [--limit 15]              (Steam store: specials, top sellers, new releases)

--cc is the store region for prices (cn, us, jp, hk, gb, de ...). Prices are the store's current
price for that region; Steam only. Console (Switch / PlayStation / Xbox) prices and reviews are not
covered: look those up on the web.

Every command prints one JSON object on its last line ({"ok": true, ...} or {"ok": false, "error": ...}).
"""
import argparse
import html
import json
import re
import sys
import urllib.parse
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"}
STORE = "https://store.steampowered.com"


def get_json(url, timeout=20):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def lang_for(cc):
    return {"cn": "schinese", "tw": "tchinese", "hk": "tchinese", "jp": "japanese", "kr": "koreana"}.get(cc, "english")


def money(cents, currency):
    if cents is None:
        return None
    return f"{cents / 100:.2f} {currency}".replace(".00 ", " ")


def search(term, cc, limit):
    q = urllib.parse.urlencode({"term": term, "l": lang_for(cc), "cc": cc})
    d = get_json(f"{STORE}/api/storesearch/?{q}")
    out = []
    for it in d.get("items", [])[:limit]:
        p = it.get("price") or {}
        plat = [k for k, v in (it.get("platforms") or {}).items() if v]
        out.append({
            "appid": it.get("id"), "name": it.get("name"),
            "price": money(p.get("final"), p.get("currency")) if p else "免费或未定价",
            "original_price": money(p.get("initial"), p.get("currency")) if p and p.get("initial") != p.get("final") else None,
            "metascore": it.get("metascore") or None, "platforms": plat,
            "controller_support": it.get("controller_support"),
            "url": f"{STORE}/app/{it.get('id')}/",
        })
    return out


def strip_html(s, n=400):
    s = re.sub(r"<br\s*/?>", "\n", s or "")
    s = html.unescape(re.sub(r"<[^>]+>", "", s)).strip()
    return s[:n] + ("…" if len(s) > n else "")


def info(appid, cc):
    q = urllib.parse.urlencode({"appids": appid, "cc": cc, "l": lang_for(cc)})
    d = get_json(f"{STORE}/api/appdetails?{q}").get(str(appid)) or {}
    if not d.get("success"):
        return {"appid": appid, "error": "Steam 没有返回这个游戏的信息（可能已下架、锁区或需要年龄验证），请联网查"}
    g = d["data"]
    p = g.get("price_overview") or {}
    langs = strip_html(g.get("supported_languages", ""), 2000)
    return {
        "appid": appid, "name": g.get("name"), "type": g.get("type"),
        "is_free": g.get("is_free"),
        "price": p.get("final_formatted") or ("免费" if g.get("is_free") else None),
        "original_price": p.get("initial_formatted") if p.get("discount_percent") else None,
        "discount_percent": p.get("discount_percent") or 0,
        "release_date": (g.get("release_date") or {}).get("date"),
        "coming_soon": (g.get("release_date") or {}).get("coming_soon"),
        "developers": g.get("developers"), "publishers": g.get("publishers"),
        "genres": [x.get("description") for x in g.get("genres", [])],
        "categories": [x.get("description") for x in g.get("categories", [])][:12],
        "platforms": [k for k, v in (g.get("platforms") or {}).items() if v],
        "metacritic": (g.get("metacritic") or {}).get("score"),
        "steam_recommendations": (g.get("recommendations") or {}).get("total"),
        "required_age": g.get("required_age"),
        "controller_support": g.get("controller_support"),
        "chinese": ("简体中文" in langs or "Simplified Chinese" in langs),
        "short_description": strip_html(g.get("short_description"), 300),
        "pc_requirements_min": strip_html((g.get("pc_requirements") or {}).get("minimum") if isinstance(g.get("pc_requirements"), dict) else "", 500),
        "dlc_count": len(g.get("dlc") or []),
        "url": f"{STORE}/app/{appid}/",
    }


def deals(cc, limit):
    d = get_json(f"{STORE}/api/featuredcategories?" + urllib.parse.urlencode({"cc": cc, "l": lang_for(cc)}))
    out = {}
    for key in ("specials", "top_sellers", "new_releases"):
        items, seen = [], set()
        for it in (d.get(key) or {}).get("items", []):
            if it.get("id") in seen:
                continue
            seen.add(it.get("id"))
            items.append({
                "appid": it.get("id"), "name": it.get("name"),
                "price": money(it.get("final_price"), it.get("currency")),
                "original_price": money(it.get("original_price"), it.get("currency")) if it.get("discounted") else None,
                "discount_percent": it.get("discount_percent") or 0,
                "url": f"{STORE}/app/{it.get('id')}/",
            })
            if len(items) >= limit:
                break
        out[key] = items
    return out


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("search", help="按名字搜 Steam 游戏")
    p.add_argument("term", nargs="+"); p.add_argument("--cc", default="cn"); p.add_argument("--limit", type=int, default=8)
    p = sub.add_parser("info", help="游戏详情：价格、折扣、类型、平台、中文、评分")
    p.add_argument("games", nargs="+"); p.add_argument("--cc", default="cn")
    p = sub.add_parser("deals", help="Steam 当前特惠、热销、新品")
    p.add_argument("--cc", default="cn"); p.add_argument("--limit", type=int, default=15)
    a = ap.parse_args()
    cc = a.cc.lower()
    try:
        if a.cmd == "search":
            res = {"ok": True, "cc": cc, "results": search(" ".join(a.term), cc, a.limit)}
        elif a.cmd == "info":
            games = []
            for g in a.games:
                if g.isdigit():
                    games.append(info(int(g), cc))
                    continue
                hits = search(g, cc, 1)
                games.append(info(hits[0]["appid"], cc) if hits else {"query": g, "error": "Steam 上没搜到"})
            res = {"ok": True, "cc": cc, "games": games}
        else:
            res = {"ok": True, "cc": cc, **deals(cc, a.limit)}
    except Exception as e:  # network errors, Steam changes
        res = {"ok": False, "error": f"{type(e).__name__}: {e}", "hint": "Steam 商店连不上时改用 WebSearch 查"}
    print(json.dumps(res, ensure_ascii=False))


if __name__ == "__main__":
    main()
