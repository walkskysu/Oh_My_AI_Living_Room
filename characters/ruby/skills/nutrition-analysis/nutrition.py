#!/usr/bin/env python3
"""Ruby's nutrition helper: food lookup, meal totals, daily needs, food-photo description.

Standard library only (Python 3.8+ on Linux / macOS / Windows).

  python nutrition.py lookup 鸡胸 [番茄 ...]
  python nutrition.py calc "米饭 150g" "番茄炒蛋 200g" "鸡蛋 x2" ["自定义菜 120g =180/12/9/10"]
  python nutrition.py needs --sex f --age 26 --height 163 --weight 52 --activity moderate --goal cut
  python nutrition.py describe --image inputs/lunch.jpg      (Qwen3-VL on ComfyUI; for harnesses that cannot see images)

Items for calc:
  "<食物> <克数>g" | "<食物> <克数>" | "<食物> x<份数>" (uses the typical portion in the table)
  An item not in the table can carry its own per-100g values: "<名称> <克数>g =kcal/蛋白质/脂肪/碳水[/膳食纤维[/钠mg]]"

Values are typical per-100g figures (edible part, cooked where the name says so), compiled from
the China Food Composition Tables and USDA FoodData Central. Real dishes vary with recipe and oil:
treat results as estimates (about ±20%).

Every command prints one JSON object on its last line ({"ok": true, ...} or {"ok": false, "error": ...}).
"""
import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_URL = "http://127.0.0.1:8188"

# name: (kcal, protein g, fat g, carbs g, fibre g, sodium mg, typical portion g, portion label, aliases)
FOODS = {
    # ---- staples
    "米饭": (116, 2.6, 0.3, 25.9, 0.3, 2, 150, "一碗", "白米饭 大米饭 饭"),
    "糙米饭": (111, 2.6, 0.9, 23.0, 1.8, 5, 150, "一碗", "糙米"),
    "白粥": (46, 1.1, 0.3, 9.9, 0.1, 2, 250, "一碗", "大米粥 稀饭 粥"),
    "小米粥": (46, 1.4, 0.7, 8.4, 0.3, 4, 250, "一碗", ""),
    "馒头": (223, 7.0, 1.1, 47.0, 1.3, 165, 100, "一个", "白馒头"),
    "面条": (110, 3.9, 0.4, 24.0, 0.8, 30, 250, "一碗（煮熟）", "煮面条 挂面"),
    "意大利面": (158, 5.8, 0.9, 31.0, 1.8, 5, 200, "一盘（煮熟）", "意面 通心粉"),
    "全麦面包": (246, 13.0, 3.4, 41.0, 7.0, 450, 35, "一片", "全麦吐司"),
    "白面包": (266, 8.9, 3.3, 49.0, 2.7, 490, 35, "一片", "吐司 面包"),
    "燕麦片": (389, 16.9, 6.9, 66.0, 10.6, 2, 40, "一份（干）", "燕麦 麦片"),
    "玉米": (112, 4.0, 1.2, 22.8, 2.9, 1, 200, "一根（可食约 100g 以上）", "鲜玉米 甜玉米"),
    "红薯": (86, 1.6, 0.1, 20.1, 3.0, 36, 200, "一个", "地瓜 番薯 蒸红薯"),
    "土豆": (87, 1.9, 0.1, 20.1, 1.8, 5, 150, "一个", "马铃薯 蒸土豆"),
    "饺子": (220, 9.0, 10.0, 24.0, 1.2, 450, 25, "一个", "水饺 猪肉饺子"),
    "肉包子": (227, 7.6, 7.8, 32.0, 1.2, 420, 100, "一个", "包子"),
    "油条": (386, 6.9, 17.6, 51.0, 0.9, 585, 60, "一根", ""),
    # ---- protein foods
    "鸡胸肉": (165, 31.0, 3.6, 0.0, 0.0, 74, 120, "一块", "鸡胸 鸡脯肉"),
    "鸡腿": (215, 24.0, 13.0, 0.0, 0.0, 90, 100, "一只（去骨）", "鸡腿肉"),
    "鸡蛋": (155, 12.6, 10.6, 1.1, 0.0, 124, 50, "一个", "水煮蛋 煮鸡蛋 蛋"),
    "蛋白": (52, 11.0, 0.2, 0.7, 0.0, 166, 33, "一个蛋的蛋白", "鸡蛋白 蛋清"),
    "瘦牛肉": (200, 27.0, 10.0, 0.0, 0.0, 60, 120, "一份", "牛肉 牛排 酱牛肉"),
    "猪里脊": (143, 26.0, 3.5, 0.0, 0.0, 55, 120, "一份", "瘦猪肉 里脊"),
    "五花肉": (395, 14.0, 37.0, 0.0, 0.0, 60, 100, "一份", "猪五花"),
    "三文鱼": (208, 20.0, 13.0, 0.0, 0.0, 59, 120, "一块", "鲑鱼"),
    "鳕鱼": (82, 18.0, 0.7, 0.0, 0.0, 54, 120, "一块", "白鱼"),
    "虾": (99, 24.0, 0.3, 0.2, 0.0, 111, 100, "约 8 只虾仁", "虾仁 白灼虾"),
    "金枪鱼罐头": (116, 26.0, 1.0, 0.0, 0.0, 340, 100, "一罐（水浸，沥干）", "金枪鱼 吞拿鱼"),
    "豆腐": (81, 8.1, 3.7, 4.2, 0.4, 7, 150, "一份", "北豆腐 嫩豆腐"),
    "豆浆": (31, 3.0, 1.6, 1.2, 0.3, 3, 250, "一杯（无糖）", "无糖豆浆"),
    "牛奶": (65, 3.2, 3.6, 4.8, 0.0, 40, 250, "一盒", "全脂牛奶 纯牛奶"),
    "脱脂牛奶": (34, 3.4, 0.1, 5.0, 0.0, 42, 250, "一盒", "低脂牛奶"),
    "原味酸奶": (61, 3.5, 3.3, 4.7, 0.0, 46, 150, "一杯", "无糖酸奶"),
    "风味酸奶": (86, 2.5, 2.7, 13.0, 0.0, 40, 150, "一杯（含糖）", "酸奶 含糖酸奶"),
    "希腊酸奶": (59, 10.3, 0.4, 3.6, 0.0, 36, 150, "一杯（无糖脱脂）", ""),
    "乳清蛋白粉": (380, 78.0, 5.0, 8.0, 0.0, 200, 30, "一勺", "蛋白粉 乳清"),
    # ---- vegetables (plain)
    "西兰花": (34, 2.8, 0.4, 6.6, 2.6, 33, 150, "一份", "西蓝花 花椰菜"),
    "菠菜": (23, 2.9, 0.4, 3.6, 2.2, 79, 150, "一份", ""),
    "番茄": (18, 0.9, 0.2, 3.9, 1.2, 5, 150, "一个", "西红柿"),
    "黄瓜": (16, 0.7, 0.1, 3.6, 0.5, 2, 200, "一根", "青瓜"),
    "生菜": (15, 1.4, 0.2, 2.9, 1.3, 28, 100, "一份", "罗马生菜 沙拉菜"),
    "胡萝卜": (41, 0.9, 0.2, 9.6, 2.8, 69, 100, "一根", "红萝卜"),
    "白菜": (13, 1.5, 0.2, 2.2, 1.0, 9, 150, "一份", "大白菜 小白菜 青菜"),
    "蘑菇": (22, 3.1, 0.3, 3.3, 1.0, 5, 100, "一份", "香菇 口蘑 菌菇"),
    "青椒": (20, 0.9, 0.2, 4.6, 1.7, 3, 100, "一个", "甜椒 彩椒"),
    "洋葱": (40, 1.1, 0.1, 9.3, 1.7, 4, 100, "半个", ""),
    "南瓜": (26, 1.0, 0.1, 6.5, 0.5, 1, 150, "一份", ""),
    "牛油果": (160, 2.0, 14.7, 8.5, 6.7, 7, 100, "半个多（可食部）", "鳄梨"),
    # ---- fruit
    "苹果": (52, 0.3, 0.2, 13.8, 2.4, 1, 180, "一个（可食部）", ""),
    "香蕉": (89, 1.1, 0.3, 22.8, 2.6, 1, 100, "一根（去皮）", ""),
    "橙子": (47, 0.9, 0.1, 11.8, 2.4, 0, 150, "一个（去皮）", "橙 橘子"),
    "葡萄": (69, 0.7, 0.2, 18.1, 0.9, 2, 100, "一小串", ""),
    "草莓": (32, 0.7, 0.3, 7.7, 2.0, 1, 150, "约 10 颗", ""),
    "蓝莓": (57, 0.7, 0.3, 14.5, 2.4, 1, 100, "一小盒", ""),
    "西瓜": (30, 0.6, 0.2, 7.6, 0.4, 1, 300, "一块（可食部）", ""),
    "猕猴桃": (61, 1.1, 0.5, 14.7, 3.0, 3, 80, "一个", "奇异果"),
    "芒果": (60, 0.8, 0.4, 15.0, 1.6, 1, 200, "一个（可食部）", ""),
    # ---- nuts, oils, sauces
    "花生": (567, 25.8, 49.2, 16.1, 8.5, 18, 25, "一小把", "花生米"),
    "杏仁": (579, 21.0, 50.0, 21.6, 12.5, 1, 25, "一小把（约 20 粒）", "巴旦木"),
    "核桃": (654, 15.2, 65.2, 13.7, 6.7, 2, 25, "约 4 个核桃仁", ""),
    "食用油": (884, 0.0, 100.0, 0.0, 0.0, 0, 10, "一汤匙", "橄榄油 花生油 植物油 油"),
    "花生酱": (588, 25.0, 50.0, 20.0, 6.0, 430, 16, "一汤匙", ""),
    "沙拉酱": (370, 1.0, 35.0, 15.0, 0.0, 950, 20, "一份", "千岛酱 蛋黄酱"),
    # ---- home-style dishes (with typical oil and salt)
    "番茄炒蛋": (95, 5.0, 6.5, 4.5, 0.6, 300, 200, "一盘", "西红柿炒鸡蛋 番茄炒鸡蛋"),
    "青椒肉丝": (150, 9.0, 11.0, 4.0, 1.0, 420, 200, "一盘", ""),
    "宫保鸡丁": (197, 13.0, 13.0, 8.0, 1.2, 600, 200, "一盘", ""),
    "鱼香肉丝": (170, 8.0, 12.0, 8.0, 1.2, 620, 200, "一盘", ""),
    "红烧肉": (420, 10.0, 39.0, 6.0, 0.0, 600, 150, "一份", ""),
    "麻婆豆腐": (125, 7.0, 9.0, 4.0, 0.5, 650, 200, "一盘", ""),
    "清炒西兰花": (60, 3.0, 3.8, 5.0, 2.4, 250, 200, "一盘", "炒西兰花"),
    "炒青菜": (55, 2.0, 4.0, 3.5, 1.5, 250, 200, "一盘", "清炒时蔬 蒜蓉青菜"),
    "清蒸鱼": (110, 18.0, 4.0, 1.0, 0.0, 350, 200, "一份（可食部）", "清蒸鲈鱼"),
    "蛋炒饭": (190, 5.5, 7.0, 26.0, 0.5, 350, 300, "一盘", "炒饭"),
    "牛肉面": (100, 5.0, 3.0, 13.0, 0.5, 350, 500, "一碗（含汤）", "拉面"),
    "麻辣烫": (90, 4.0, 5.0, 7.0, 1.0, 500, 500, "一碗", "冒菜"),
    "炸鸡": (280, 18.0, 18.0, 10.0, 0.4, 550, 150, "一份", "炸鸡块 鸡块"),
    "牛肉汉堡": (254, 13.0, 12.0, 24.0, 1.3, 500, 200, "一个", "汉堡"),
    "薯条": (312, 3.4, 15.0, 41.0, 3.8, 210, 110, "一份中薯", ""),
    "披萨": (266, 11.0, 10.0, 33.0, 2.3, 600, 110, "一块", "比萨"),
    "寿司": (145, 5.0, 1.5, 28.0, 0.5, 300, 30, "一个", ""),
    "蔬菜沙拉": (20, 1.2, 0.2, 3.5, 1.5, 20, 200, "一碗（不含酱）", "沙拉"),
    "蛋糕": (350, 5.0, 15.0, 50.0, 0.7, 300, 80, "一块", "奶油蛋糕"),
    "黑巧克力": (598, 7.8, 42.6, 45.9, 10.9, 20, 20, "两小块", "巧克力"),
    # ---- drinks
    "可乐": (42, 0.0, 0.0, 10.6, 0.0, 4, 330, "一罐", "汽水"),
    "奶茶": (70, 0.8, 2.5, 11.0, 0.0, 30, 500, "一杯（全糖）", "珍珠奶茶"),
    "橙汁": (45, 0.7, 0.2, 10.4, 0.2, 1, 250, "一杯", "果汁"),
    "运动饮料": (26, 0.0, 0.0, 6.4, 0.0, 40, 500, "一瓶", "电解质饮料"),
    "啤酒": (43, 0.5, 0.0, 3.6, 0.0, 4, 330, "一罐（热量主要来自酒精）", ""),
    "黑咖啡": (2, 0.1, 0.0, 0.0, 0.0, 2, 250, "一杯", "美式 咖啡"),
    "拿铁": (56, 3.0, 3.0, 4.5, 0.0, 40, 350, "一杯（全脂奶）", ""),
}
FIELDS = ("kcal", "protein", "fat", "carbs", "fiber", "sodium_mg")
ACTIVITY = {"sedentary": 1.2, "light": 1.375, "moderate": 1.55, "active": 1.725, "athlete": 1.9}


class Fail(Exception):
    pass


def emit(obj):
    print(json.dumps(obj, ensure_ascii=False))
    sys.stdout.flush()


def log(msg):
    print(msg, file=sys.stderr)
    sys.stderr.flush()


def r1(x):
    return round(x + 1e-9, 1)


# ---------------------------------------------------------------- food table
def candidates(q):
    """Foods matching q: exact name/alias first, then substring either way."""
    q = q.strip().lower()
    exact, part = [], []
    for name, row in FOODS.items():
        keys = [name.lower()] + row[8].lower().split()
        if q in keys:
            exact.append(name)
        elif any(q in k or (len(k) >= 2 and k in q) for k in keys):
            part.append(name)
    # a longer table name contained in the query ("番茄炒蛋" in "番茄炒蛋盖饭") beats a short one
    part.sort(key=lambda n: -max(len(k) for k in [n] + FOODS[n][8].split() if k.lower() in q or q in k.lower()))
    return exact + part


def food_info(name):
    row = FOODS[name]
    return {"name": name, "per100g": dict(zip(FIELDS, row[:6])), "portion": f"{row[7]}≈{row[6]}g",
            "aliases": row[8].split()}


def cmd_lookup(args):
    out = []
    for q in args.query:
        hits = candidates(q)
        out.append({"query": q, "matches": [food_info(n) for n in hits[:5]]})
    emit({"ok": True, "results": out,
          "note": "每 100g 可食部的常见值；表里没有的食物用 WebSearch 查营养成分后在 calc 里用 =kcal/蛋白/脂肪/碳水 自带数值"})


ITEM = re.compile(r"^(?P<name>.+?)\s*(?:(?P<g>\d+(?:\.\d+)?)\s*(?:g|克)?|[x×*](?P<n>\d+(?:\.\d+)?)|(?P<n2>\d+(?:\.\d+)?)\s*(?:个|份|碗|杯|片|根|只|盘|块|勺|把|罐|瓶))?\s*(?:=(?P<custom>[\d./]+))?$")


def parse_item(text):
    m = ITEM.match(text.strip())
    if not m:
        raise Fail(f"看不懂这一项：{text}（格式：\"米饭 150g\" / \"鸡蛋 x2\" / \"某菜 120g =180/12/9/10\"）")
    name = m.group("name").strip()
    custom = m.group("custom")
    if custom:
        vals = [float(v) for v in custom.split("/") if v]
        if len(vals) < 4:
            raise Fail(f"{text}：自定义数值至少要 kcal/蛋白质/脂肪/碳水 四个（每 100g）")
        per = dict(zip(FIELDS, (vals + [0, 0])[:6]))
        if m.group("g") is None:
            raise Fail(f"{text}：自定义食物要写克数")
        return {"name": name, "matched": None, "grams": float(m.group("g")), "per100g": per, "source": "自带数值"}
    hits = candidates(name)
    if not hits:
        raise Fail(f"表里没有「{name}」。可以换个常见叫法，或者查到每 100g 的营养后写成 \"{name} 克数g =kcal/蛋白质/脂肪/碳水\"")
    food = hits[0]
    row = FOODS[food]
    n = m.group("n") or m.group("n2")
    if m.group("g") is not None:
        grams = float(m.group("g"))
    elif n is not None:
        grams = float(n) * row[6]
    else:
        grams = float(row[6])
    return {"name": name, "matched": food, "grams": grams, "per100g": dict(zip(FIELDS, row[:6])), "source": "内置表"}


def cmd_calc(args):
    items, total, warnings = [], dict.fromkeys(FIELDS, 0.0), []
    for text in args.items:
        it = parse_item(text)
        m = it["matched"]
        if m and m != it["name"] and it["name"] not in FOODS[m][8].split():
            warnings.append(f"「{it['name']}」按「{m}」计算；如果不是同一种食物，或是组合菜（盖饭、套餐），请拆开写或自带数值")
        f = it["grams"] / 100
        vals = {k: r1(it["per100g"][k] * f) for k in FIELDS}
        for k in FIELDS:
            total[k] += it["per100g"][k] * f
        items.append({"item": it["name"], "matched": it["matched"], "grams": r1(it["grams"]), "source": it["source"], **vals})
    total = {k: r1(v) for k, v in total.items()}
    macro_kcal = total["protein"] * 4 + total["carbs"] * 4 + total["fat"] * 9
    ratio = {k: (round(total[k] * m / macro_kcal * 100) if macro_kcal else 0) for k, m in (("protein", 4), ("fat", 9), ("carbs", 4))}
    lines = ["| 食物 | 份量 | 热量 kcal | 蛋白质 g | 脂肪 g | 碳水 g | 膳食纤维 g | 钠 mg |", "|---|---|---|---|---|---|---|---|"]
    for i in items:
        label = i["item"] if not i["matched"] or i["matched"] == i["item"] else f"{i['item']}（按{i['matched']}）"
        lines.append(f"| {label} | {i['grams']:g}g | {i['kcal']:g} | {i['protein']:g} | {i['fat']:g} | {i['carbs']:g} | {i['fiber']:g} | {i['sodium_mg']:g} |")
    t = total
    lines.append(f"| **合计** | | **{t['kcal']:g}** | **{t['protein']:g}** | **{t['fat']:g}** | **{t['carbs']:g}** | **{t['fiber']:g}** | **{t['sodium_mg']:g}** |")
    emit({"ok": True, "items": items, "total": total,
          "energy_ratio_pct": ratio,
          "table_md": "\n".join(lines),
          "warnings": warnings,
          "note": "估算值（±20% 左右）；菜的油盐按家常做法计，外卖和餐馆通常更油更咸"})


def cmd_needs(args):
    if args.sex not in ("f", "m"):
        raise Fail("--sex 只能是 f 或 m")
    bmr = 10 * args.weight + 6.25 * args.height - 5 * args.age + (5 if args.sex == "m" else -161)
    try:
        factor = float(args.activity)
    except ValueError:
        if args.activity not in ACTIVITY:
            raise Fail(f"--activity 用 {' / '.join(ACTIVITY)} 或直接给系数（如 1.5）")
        factor = ACTIVITY[args.activity]
    tdee = bmr * factor
    goal = {"cut": (-0.18, (1.8, 2.2), 0.25), "maintain": (0.0, (1.4, 1.8), 0.28), "bulk": (0.10, (1.6, 2.0), 0.25)}
    if args.goal not in goal:
        raise Fail("--goal 用 cut（减脂）/ maintain（维持）/ bulk（增肌）")
    adj, (plo, phi), fat_pct = goal[args.goal]
    target = tdee * (1 + adj)
    floor = bmr if args.goal == "cut" else 0
    target = max(target, floor)
    protein = (args.weight * plo, args.weight * phi)
    fat = target * fat_pct / 9
    carbs = (target - (protein[0] + protein[1]) / 2 * 4 - fat * 9) / 4
    bmi = args.weight / (args.height / 100) ** 2
    emit({
        "ok": True,
        "bmi": r1(bmi),
        "bmi_note": "中国成人标准：<18.5 偏瘦，18.5–23.9 正常，24–27.9 超重，≥28 肥胖（肌肉多的人 BMI 会偏高）",
        "bmr_kcal": round(bmr),
        "tdee_kcal": round(tdee),
        "activity_factor": factor,
        "goal": args.goal,
        "target_kcal": round(target),
        "protein_g": [round(protein[0]), round(protein[1])],
        "fat_g": round(fat),
        "carbs_g": round(carbs),
        "fiber_g": "25–30",
        "water_ml": round(args.weight * 35),
        "method": "Mifflin-St Jeor 基础代谢 × 活动系数；减脂约 −18%（不低于基础代谢），增肌约 +10%",
    })


# ---------------------------------------------------------------- photo description via ComfyUI (Qwen3-VL)
ASK = ("You are a nutritionist. List every food and drink visible in this photo. For each item give: its likely name "
       "(Chinese dish name if it is Chinese food), cooking method, and an estimated weight in grams of the edible part, "
       "judging portion size from the plate, bowl, cutlery or hands in the picture. Mention visible oil, sauce, "
       "fried coating, sugar or skin. If there is a nutrition facts label or packaging text, transcribe it exactly. "
       "Answer as a list, one item per line: name | cooking method | estimated grams | notes.")


class Comfy:
    def __init__(self, url):
        self.url = url.rstrip("/")
        self.client_id = uuid.uuid4().hex

    def _req(self, method, path, data=None, headers=None, timeout=60):
        req = urllib.request.Request(self.url + path, data=data, method=method, headers=headers or {})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            raise Fail(f"HTTP {e.code} {path}: {e.read().decode('utf-8', 'replace')[:1500]}")
        except (urllib.error.URLError, OSError) as e:
            raise Fail(f"连不上 ComfyUI（{self.url}）：{e}。请确认 ComfyUI 已启动，或在客厅设置里修改 ComfyUI 地址。")

    def get_json(self, path):
        return json.loads(self._req("GET", path))

    def upload(self, path):
        if not os.path.isfile(path):
            raise Fail(f"找不到图片：{path}")
        boundary = "----ruby" + uuid.uuid4().hex
        name = f"ruby_{uuid.uuid4().hex[:8]}_{os.path.basename(path)}"
        with open(path, "rb") as f:
            content = f.read()
        body = (f'--{boundary}\r\nContent-Disposition: form-data; name="overwrite"\r\n\r\ntrue\r\n'
                f'--{boundary}\r\nContent-Disposition: form-data; name="image"; filename="{name}"\r\n'
                f"Content-Type: application/octet-stream\r\n\r\n").encode("utf-8") + content + f"\r\n--{boundary}--\r\n".encode()
        res = json.loads(self._req("POST", "/upload/image", body, {"Content-Type": f"multipart/form-data; boundary={boundary}"}, timeout=300))
        sub = res.get("subfolder") or ""
        return f"{sub}/{res['name']}" if sub else res["name"]

    def run(self, prompt, timeout):
        res = json.loads(self._req("POST", "/prompt", json.dumps({"prompt": prompt, "client_id": self.client_id}).encode(),
                                   {"Content-Type": "application/json"}))
        if res.get("node_errors"):
            raise Fail("工作流校验失败：" + json.dumps(res["node_errors"], ensure_ascii=False)[:1500])
        pid, start = res["prompt_id"], time.time()
        log(f"[nutrition] 已提交识图任务 {pid}")
        while True:
            h = self.get_json(f"/history/{pid}")
            if pid in h:
                status = h[pid].get("status", {})
                if status.get("status_str") == "error":
                    msg = next((m for k, m in status.get("messages", []) if k == "execution_error"), {})
                    raise Fail(f"ComfyUI 执行出错（{msg.get('node_type')}）：{msg.get('exception_message', '').strip()}")
                if status.get("completed", True):
                    return h[pid]
            if time.time() - start > timeout:
                raise Fail(f"等待超时（{timeout}s），ComfyUI 可能正忙；稍后再试一次。")
            time.sleep(2)


def cmd_describe(args):
    with open(os.path.join(HERE, "workflows", "describe.json"), encoding="utf-8") as f:
        wf = json.load(f)
    comfy = Comfy(args.url)
    wf["7"]["inputs"]["image"] = comfy.upload(args.image)
    n = wf["18"]["inputs"]
    n["preset_prompt"] = "🖼️ Detailed Description"
    n["custom_prompt"] = args.ask or ASK
    n["max_tokens"] = 1024
    n["temperature"] = 0.3
    entry = comfy.run(wf, args.timeout)
    t = entry.get("outputs", {}).get("13", {}).get("text")
    text = t[0] if isinstance(t, list) and t else t
    if not text:
        raise Fail("没有拿到识图结果：" + json.dumps(entry.get("outputs", {}), ensure_ascii=False)[:800])
    emit({"ok": True, "text": text, "note": "这是视觉模型的描述，名称和克数可能有误；用 calc 计算前先结合常识核对"})


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("lookup", help="查食物每 100g 的营养")
    p.add_argument("query", nargs="+")
    p = sub.add_parser("calc", help="算一餐 / 一天的营养合计")
    p.add_argument("items", nargs="+")
    p = sub.add_parser("needs", help="算每日热量和三大营养素需要量")
    p.add_argument("--sex", required=True, help="f / m")
    p.add_argument("--age", type=float, required=True)
    p.add_argument("--height", type=float, required=True, help="cm")
    p.add_argument("--weight", type=float, required=True, help="kg")
    p.add_argument("--activity", default="moderate", help="sedentary / light / moderate / active / athlete 或系数")
    p.add_argument("--goal", default="maintain", help="cut / maintain / bulk")
    p = sub.add_parser("describe", help="用 ComfyUI 的 Qwen3-VL 识别食物照片（看不到图片的 harness 用）")
    p.add_argument("--image", required=True)
    p.add_argument("--ask", help="自定义提问（英文效果更好）")
    p.add_argument("--url", default=os.environ.get("COMFYUI_URL") or DEFAULT_URL)
    p.add_argument("--timeout", type=int, default=540)
    args = ap.parse_args()
    try:
        {"lookup": cmd_lookup, "calc": cmd_calc, "needs": cmd_needs, "describe": cmd_describe}[args.cmd](args)
    except Fail as e:
        emit({"ok": False, "error": str(e)})
        sys.exit(1)
    except KeyboardInterrupt:
        emit({"ok": False, "error": "已中断"})
        sys.exit(130)


if __name__ == "__main__":
    main()
