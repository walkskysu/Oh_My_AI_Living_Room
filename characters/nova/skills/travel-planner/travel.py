#!/usr/bin/env python3
"""Nova's travel helper: places, weather for the trip dates, exchange rates and a trip budget.

Standard library only (Python 3.8+ on Linux / macOS / Windows). Data: Open-Meteo (geocoding,
forecast, historical archive; no key) and open.er-api.com (daily exchange rates; no key).

  python travel.py place 京都 [--limit 3]
  python travel.py weather 京都 --start 2026-12-20 --end 2026-12-24
        Days within the next 16 use the forecast; later days use the same dates of the last
        3 years (typical weather, marked "climate"). Without dates: the next 7 days.
  python travel.py fx 10000 JPY CNY
  python travel.py budget --to CNY --people 2 "机票 3600" "酒店 600*4" "JR Pass 50000 JPY *2" "餐饮 8000 JPY *5"
        Item: "<名称> <金额>[ <币种>][*<次数>]". Amount without a currency is in --to. Amounts are for
        the whole group; --people only adds a per-person figure.

Every command prints one JSON object on its last line ({"ok": true, ...} or {"ok": false, "error": ...}).
"""
import argparse
import datetime as dt
import json
import re
import sys
import urllib.parse
import urllib.request

UA = {"User-Agent": "living-room-travel/1.0"}
WMO = {0: "晴", 1: "大致晴", 2: "多云", 3: "阴", 45: "雾", 48: "冻雾", 51: "小毛毛雨", 53: "毛毛雨", 55: "大毛毛雨",
       56: "冻毛毛雨", 57: "冻毛毛雨", 61: "小雨", 63: "中雨", 65: "大雨", 66: "冻雨", 67: "冻雨", 71: "小雪", 73: "中雪",
       75: "大雪", 77: "雪粒", 80: "阵雨", 81: "阵雨", 82: "强阵雨", 85: "阵雪", 86: "强阵雪", 95: "雷阵雨", 96: "雷阵雨伴冰雹",
       99: "强雷阵雨伴冰雹"}


def get_json(url, timeout=25):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def places(name, limit=3):
    lang = "zh" if re.search(r"[一-鿿]", name) else "en"
    q = urllib.parse.urlencode({"name": name, "count": limit, "language": lang, "format": "json"})
    res = get_json(f"https://geocoding-api.open-meteo.com/v1/search?{q}").get("results") or []
    return [{"name": r.get("name"), "country": r.get("country"), "region": r.get("admin1"),
             "lat": r.get("latitude"), "lon": r.get("longitude"), "timezone": r.get("timezone"),
             "population": r.get("population"), "elevation": r.get("elevation")} for r in res]


def parse_date(s):
    return dt.date.fromisoformat(s)


def daily(url_base, lat, lon, start, end, fields):
    q = urllib.parse.urlencode({"latitude": lat, "longitude": lon, "start_date": start.isoformat(),
                                "end_date": end.isoformat(), "daily": ",".join(fields), "timezone": "auto"})
    return get_json(f"{url_base}?{q}").get("daily") or {}


def weather(name, start, end):
    ps = places(name, 1)
    if not ps:
        raise ValueError(f"找不到地点：{name}（试试英文名或加上国家，如 Kyoto）")
    p = ps[0]
    today = dt.date.today()
    start = start or today
    end = end or (start + dt.timedelta(days=6))
    if end < start:
        raise ValueError("--end 早于 --start")
    if (end - start).days > 30:
        raise ValueError("一次最多查 31 天")
    days = []
    horizon = today + dt.timedelta(days=15)
    # forecast part
    if start <= horizon and end >= today:
        s, e = max(start, today), min(end, horizon)
        d = daily("https://api.open-meteo.com/v1/forecast", p["lat"], p["lon"], s, e,
                  ["weather_code", "temperature_2m_max", "temperature_2m_min", "precipitation_probability_max",
                   "precipitation_sum", "wind_speed_10m_max", "uv_index_max", "sunrise", "sunset"])
        for i, t in enumerate(d.get("time", [])):
            days.append({"date": t, "source": "forecast", "weather": WMO.get(d["weather_code"][i], d["weather_code"][i]),
                         "t_max": d["temperature_2m_max"][i], "t_min": d["temperature_2m_min"][i],
                         "rain_prob_pct": d["precipitation_probability_max"][i], "rain_mm": d["precipitation_sum"][i],
                         "wind_max_kmh": d["wind_speed_10m_max"][i], "uv_max": d["uv_index_max"][i],
                         "sunrise": (d["sunrise"][i] or "")[-5:], "sunset": (d["sunset"][i] or "")[-5:]})
    # beyond the forecast (or in the past): the same calendar days of the last 3 years
    rest = [start + dt.timedelta(days=i) for i in range((end - start).days + 1)]
    rest = [x for x in rest if x > horizon or x < today]
    if rest:
        acc = {x: [] for x in rest}
        for back in (1, 2, 3):
            def shift(x, y=back):
                try:
                    return x.replace(year=x.year - y)
                except ValueError:  # 29 Feb
                    return x.replace(year=x.year - y, day=28)
            s, e = shift(rest[0]), shift(rest[-1])
            if e >= today - dt.timedelta(days=5):
                continue
            d = daily("https://archive-api.open-meteo.com/v1/archive", p["lat"], p["lon"], s, e,
                      ["weather_code", "temperature_2m_max", "temperature_2m_min", "precipitation_sum"])
            by = {t: i for i, t in enumerate(d.get("time", []))}
            for x in rest:
                i = by.get(shift(x).isoformat())
                if i is not None and d["temperature_2m_max"][i] is not None:
                    acc[x].append((d["temperature_2m_max"][i], d["temperature_2m_min"][i], d["precipitation_sum"][i] or 0, d["weather_code"][i]))
        for x in rest:
            v = acc[x]
            if not v:
                days.append({"date": x.isoformat(), "source": "climate", "error": "没有历史数据"})
                continue
            n = len(v)
            days.append({"date": x.isoformat(), "source": "climate", "years": n,
                         "t_max": round(sum(a[0] for a in v) / n, 1), "t_min": round(sum(a[1] for a in v) / n, 1),
                         "rain_mm_avg": round(sum(a[2] for a in v) / n, 1),
                         "rainy_years": sum(1 for a in v if a[2] >= 1),
                         "weather_past_years": [WMO.get(a[3], a[3]) for a in v]})
        days.sort(key=lambda r: r["date"])
    tmax = [r["t_max"] for r in days if r.get("t_max") is not None]
    tmin = [r["t_min"] for r in days if r.get("t_min") is not None]
    summary = {"t_max_range": [min(tmax), max(tmax)] if tmax else None, "t_min_range": [min(tmin), max(tmin)] if tmin else None}
    return {"place": p, "days": days, "summary": summary,
            "note": "forecast = Open-Meteo 预报；climate = 过去几年同日的实际天气平均，只代表一般情况"}


_rates = {}


def rate(frm, to):
    frm, to = frm.upper(), to.upper()
    if frm == to:
        return 1.0, None
    if frm not in _rates:
        d = get_json(f"https://open.er-api.com/v6/latest/{frm}")
        if d.get("result") != "success":
            raise ValueError(f"汇率接口不认识货币 {frm}")
        _rates[frm] = d
    d = _rates[frm]
    if to not in d["rates"]:
        raise ValueError(f"汇率接口不认识货币 {to}")
    return d["rates"][to], d.get("time_last_update_utc")


ITEM = re.compile(r"^(?P<name>.+?)\s+(?P<amt>[\d,]+(?:\.\d+)?)\s*(?P<cur>[A-Za-z]{3})?\s*(?:[*x×]\s*(?P<n>\d+(?:\.\d+)?))?$")


def budget(items, to, people):
    rows, total, updated = [], 0.0, None
    for raw in items:
        m = ITEM.match(raw.strip())
        if not m:
            raise ValueError(f"看不懂这一项：{raw!r}（写成 \"名称 金额[ 币种][*次数]\"，如 \"酒店 600*4\"）")
        amt = float(m["amt"].replace(",", "")); cur = (m["cur"] or to).upper(); n = float(m["n"] or 1)
        r, up = rate(cur, to); updated = up or updated
        sub = amt * n * r
        total += sub
        rows.append({"item": m["name"].strip(), "amount": amt, "currency": cur, "times": n, "rate": round(r, 6), "subtotal": round(sub, 2)})
    md = [f"| 项目 | 金额 | 次数 | 小计（{to}） |", "|---|---:|---:|---:|"]
    for r in rows:
        md.append(f"| {r['item']} | {r['amount']:g} {r['currency']} | {r['times']:g} | {r['subtotal']:,.0f} |")
    md.append(f"| **合计** | | | **{total:,.0f}** |")
    if people > 1:
        md.append(f"| 人均（{people} 人） | | | {total / people:,.0f} |")
    return {"currency": to, "items": rows, "total": round(total, 2),
            "per_person": round(total / people, 2) if people else None, "rates_updated": updated, "table_md": "\n".join(md)}


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("place", help="查地点：国家、经纬度、时区")
    p.add_argument("name", nargs="+"); p.add_argument("--limit", type=int, default=3)
    p = sub.add_parser("weather", help="旅行日期的天气（预报或历年同期）")
    p.add_argument("name", nargs="+"); p.add_argument("--start"); p.add_argument("--end")
    p = sub.add_parser("fx", help="汇率换算")
    p.add_argument("amount", type=float); p.add_argument("frm"); p.add_argument("to")
    p = sub.add_parser("budget", help="旅行预算合计（自动换算币种）")
    p.add_argument("items", nargs="+"); p.add_argument("--to", default="CNY"); p.add_argument("--people", type=int, default=1)
    a = ap.parse_args()
    try:
        if a.cmd == "place":
            res = {"ok": True, "results": places(" ".join(a.name), a.limit)}
        elif a.cmd == "weather":
            res = {"ok": True, **weather(" ".join(a.name), a.start and parse_date(a.start), a.end and parse_date(a.end))}
        elif a.cmd == "fx":
            r, up = rate(a.frm, a.to)
            res = {"ok": True, "amount": a.amount, "from": a.frm.upper(), "to": a.to.upper(), "rate": r,
                   "result": round(a.amount * r, 2), "rates_updated": up}
        else:
            res = {"ok": True, **budget(a.items, a.to.upper(), max(1, a.people))}
    except Exception as e:
        res = {"ok": False, "error": f"{type(e).__name__}: {e}"}
    print(json.dumps(res, ensure_ascii=False))


if __name__ == "__main__":
    main()
