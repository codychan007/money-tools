"""
雙週市場快訊圖卡（2026-12 起每期都用）：content/updates/<期數>.cards.json → 文章頁最頂嘅 8-bit 圖卡。

  python scripts/market_cards.py            檢查所有圖卡資料檔
build.py 生成網站時都會檢查，有錯就停，唔會上線。

資料檔寫法、字數上限、可用插圖：睇「如何更新內容.md」第 5 節。
顏色：綠 = 升，紅 = 跌（Cody 2026-12-12 決定）。
"""
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIR = ROOT / "content" / "updates"
CJK = re.compile(r"[㐀-鿿]")
INK, SHU, UP, DOWN = "#231F1C", "#B5361F", "#3F7A4A", "#C2462B"
GOLD, NAVY, STEEL, PALE = "#D9A22B", "#3B3F5C", "#857B70", "#EAE0CB"

# ---------------- 8-bit 插圖 ----------------
# 小角色同 assets/js/mascot.js 一樣；改樣要兩邊一齊改
ROWS = ["....HHHHHH....", "...HHHHHHHH...", "..HHSSSSSSHH..", "..HSSSSSSSSH..", "..SSESSSSESS..", "..SSSSSSSSSS..", "..SSSSSSSSSS..",
        "...SSSSSSSS...", "....WWRRWW....", "..BBWWRRWWBB..", ".BBBBWRRWBBBB.", ".SBBBBRRBBBBS.", "..BBBBBBBBBB..", "..KKKK..KKKK.."]
COL = {"H": "#2B2420", "S": "#F6D9B8", "E": INK, "W": "#FFFFFF", "R": SHU, "B": NAVY, "K": INK,
       "G": UP, "D": DOWN, "Y": GOLD, "T": STEEL, "P": PALE, "L": "#8BB8D6"}


def sprite(rows, x=0, y=0):
    return [(x + i, y + j, 1, 1, COL[c]) for j, r in enumerate(rows) for i, c in enumerate(r) if c in COL]


def helper(mood="ok", x=0, y=0, rows=14):
    """小角色；rows 細過 14 = 淨係畫上半身（例如坐喺車入面）"""
    out = sprite(ROWS[:rows], x, y)
    if mood == "happy":
        out += [(x + 4, y + 4, 1, 1, COL["S"]), (x + 9, y + 4, 1, 1, COL["S"]), (x + 4, y + 4.4, 1, .4, INK), (x + 9, y + 4.4, 1, .4, INK),
                (x + 5, y + 6, 4, 1, SHU), (x + 6, y + 7, 2, .5, SHU)]
    elif mood == "ok":
        out += [(x + 5.5, y + 6.25, 3, .5, INK)]
    else:
        out += [(x + 6, y + 6, 2, .5, INK), (x + 5, y + 6.5, 1, .5, INK), (x + 8, y + 6.5, 1, .5, INK),
                (x + 3.5, y + 3.2, 1.5, .4, INK), (x + 9, y + 3.2, 1.5, .4, INK), (x + 12, y + 2, .8, 1.6, COL["L"])]
    return out


def arrow(up, x, y):
    rows = ["...GG...", "..GGGG..", ".GGGGGG.", "GGGGGGGG", "...GG...", "...GG...", "...GG...", "...GG..."]
    if not up:
        rows = [r.replace("G", "D") for r in reversed(rows)]
    return sprite(rows, x, y)


def candles(x, y, seq):
    """陰陽燭：(距離頂, 高, 升?)"""
    out = []
    for i, (top, h, up) in enumerate(seq):
        c, cx = UP if up else DOWN, x + i * 4
        out += [(cx + 1, y + top - 1, 1, h + 2, c), (cx, y + top, 3, h, c)]
    return out


def ground():
    return [(0, 22, 48, 1, INK), (0, 23, 48, 1, PALE)]


def art_coaster():
    # 過山車：先落（紅）後上（綠）
    ys = [9, 9, 9, 9, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 19, 20, 20, 20, 20, 19, 19, 18, 17, 16, 15, 14, 13, 13, 12, 12, 11, 11, 11, 11, 11,
          11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11]
    out = [(x, y + 1, .6, 21 - y, "#CBBFA8") for x, y in enumerate(ys) if x % 3 == 1]
    out += [(x, y, 1, 1.4, DOWN if x < 18 else UP) for x, y in enumerate(ys)]
    car = helper("happy", 32, -2, 9) + [(31, 7, 16, 3, SHU), (31, 7, 16, .8, GOLD), (33, 9.6, 3, 1.4, INK), (42, 9.6, 3, 1.4, INK)]
    return out + car


def art_candles():
    return ground() + candles(2, 2, [(1, 5, False), (4, 6, False), (9, 7, False), (12, 5, True), (9, 5, True), (6, 5, True), (4, 5, True)]) + helper("worried", 32, 8)


def chip_rects():
    chip = [(4, 4, 16, 16, NAVY), (6, 6, 12, 12, INK)]
    for i in range(4):
        chip += [(5.5 + i * 4, 2, 1.5, 2, GOLD), (5.5 + i * 4, 20, 1.5, 2, GOLD), (2, 5.5 + i * 4, 2, 1.5, GOLD), (20, 5.5 + i * 4, 2, 1.5, GOLD)]
    return chip + sprite([".YY..Y", "Y..Y.Y", "YYYY.Y", "Y..Y.Y", "Y..Y.Y"], 9, 9.5)


def art_chip():
    return ground() + chip_rects() + helper("happy", 22.5, 8) + arrow(True, 38, 6)


def art_chipdown():
    return ground() + chip_rects() + helper("worried", 22.5, 8) + arrow(False, 38, 6)


def art_lift():
    # 三個人一齊托住個跌緊嘅市
    block = [(6, 0, 36, 8, "#FFFFFF"), (6, 0, 36, .8, INK), (6, 7.2, 36, .8, INK), (6, 0, .8, 8, INK), (41.2, 0, .8, 8, INK)]
    block += [(9 + i * 3, 1.8 + min(i, 5) * .8 - max(0, i - 6) * .9, 3, 1, DOWN if i < 6 else UP) for i in range(10)]
    people = []
    for x in (2, 17, 32):
        people += [(x + 1, 8, 1.4, 11, COL["S"]), (x + 11.6, 8, 1.4, 11, COL["S"])] + helper("ok", x, 8)
    return ground() + block + people


def art_up():
    return ground() + candles(3, 2, [(13, 5, True), (10, 5, True), (8, 5, True), (5, 5, True), (2, 5, True)]) + helper("happy", 25, 8) + arrow(True, 39, 4)


def art_down():
    return ground() + candles(3, 2, [(2, 5, False), (5, 5, False), (8, 5, False), (10, 5, False), (13, 5, False)]) + helper("worried", 25, 8) + arrow(False, 39, 4)


def art_bank():
    b = [(4 + i, 7 - i * .5, 20 - i * 2, .6, STEEL) for i in range(10)] + [(3, 7.5, 22, 2, STEEL), (3, 19, 22, 3, STEEL)]
    b += [(5 + i * 5, 9.5, 3, 9.5, "#CBBFA8") for i in range(4)]
    return ground() + b + helper("ok", 28, 8)


def art_bankup():
    up = [(x - 1.5, y, w, h, GOLD) for x, y, w, h, _ in arrow(True, 40, 6)]
    b = [(1 + i, 7 - i * .5, 20 - i * 2, .6, STEEL) for i in range(10)] + [(0, 7.5, 22, 2, STEEL), (0, 19, 22, 3, STEEL)]
    return ground() + b + [(2 + i * 5, 9.5, 3, 9.5, "#CBBFA8") for i in range(4)] + helper("ok", 23, 8) + up


def barrel(x=4, y=4, h=18):
    k = h / 18
    return [(x + 1, y, 14, h, NAVY)] + [(x, y + t * k, 16, 1.5 * k, INK) for t in (0, 6, 12)] + sprite(["..Y..", ".YYY.", "YYYYY", "YYYYY"], x + 5.5, y + 1.8)


def art_oil():
    return ground() + barrel() + helper("ok", 27, 8)


def art_oilup():
    return ground() + barrel() + helper("ok", 22.5, 8) + arrow(True, 38, 6)


def art_oildown():
    return ground() + barrel() + helper("happy", 22.5, 8) + arrow(False, 38, 6)


def art_split():
    # 業績兩極：左邊開心升，右邊擔心跌
    return ground() + arrow(True, 1, 8) + helper("happy", 9, 8) + [(23.6, 2, .8, 20, STEEL)] + helper("worried", 25, 8) + arrow(False, 39.5, 8)


def art_vote():
    # 投票箱
    box = [(5, 10, 18, 12, SHU), (4, 8.5, 20, 2, INK), (10, 9, 8, .8, "#FFFFFF"), (11, 1, 6, 8, "#FFFFFF"), (11, 1, 6, .6, INK), (11, 1, .6, 8, INK), (16.4, 1, .6, 8, INK)]
    box += [(12.5, 4.5, 1, 1, UP), (13.3, 5.4, 1, 1, UP), (14.1, 4, 1, 1.4, UP), (14.9, 2.8, 1, 1.4, UP), (9, 14, 10, 4, GOLD)]
    return ground() + box + helper("ok", 29, 8)


def art_seesaw():
    # 蹺蹺板：AI 晶片跌落嚟，油桶升上去
    plank = [(2 + i * 2, 17.5 - i * .42, 2, 1.4, STEEL) for i in range(22)]
    chip = [(5, 7.5, 9, 9, NAVY), (6.3, 8.8, 6.4, 6.4, INK)] + [(5.8 + i * 2.6, 6.5, 1, 1, GOLD) for i in range(3)] + [(4, 8.6 + i * 2.6, 1, 1, GOLD) for i in range(3)] + [(14, 8.6 + i * 2.6, 1, 1, GOLD) for i in range(3)]
    chip += [(7.2, 10.4, .8, 3.4, GOLD), (9.2, 10.4, .8, 3.4, GOLD), (8, 9.7, 1.2, .8, GOLD), (8, 11.6, 1.2, .8, GOLD), (11, 9.7, .8, 4.1, GOLD)]
    oil = [(35, -1.5, 9, 10.5, NAVY), (34.4, -1.5, 10.2, 1, INK), (34.4, 3.2, 10.2, 1, INK), (34.4, 7.8, 10.2, 1, INK), (39, 4.6, 1, 1, GOLD), (38.3, 5.5, 2.4, 1.6, GOLD)]
    base = [(22 - i, 14.6 + i * 1.5, 3 + i * 2, 1.5, INK) for i in range(5)]
    return ground() + plank + chip + oil + base + arrow(False, 17, 1) + arrow(True, 25, 1)


ART = {"coaster": art_coaster, "candles": art_candles, "chip": art_chip, "chipdown": art_chipdown, "lift": art_lift,
       "up": art_up, "down": art_down, "bank": art_bank, "bankup": art_bankup, "oil": art_oil, "oilup": art_oilup, "oildown": art_oildown,
       "split": art_split, "vote": art_vote, "seesaw": art_seesaw}

WEATHER = {
    "sunny": (["......Y......", "..Y.......Y..", "....YYYYY....", "...YYYYYYY...", "Y..YYYYYYY..Y", "...YYYYYYY...", "....YYYYY....", "..Y.......Y..", "......Y......"],
              ("樂觀", "Bright")),
    "cloudy": ([".......YYY...", "......YYYYY..", "...TTTYYYYY..", "..TTTTTYYYY..", ".TTTTTTTTT...", "TTTTTTTTTTTT.", "TTTTTTTTTTTT.", ".TTTTTTTTTT..", "............."],
               ("基本", "Base")),
    "rainy": ([".....TTTT....", "...TTTTTTTT..", ".TTTTTTTTTTT.", "TTTTTTTTTTTTT", ".TTTTTTTTTTT.", ".............", "..L...L...L..", ".L...L...L...", "............."],
              ("悲觀", "Stormy")),
}


def svg(rects, w, h, cls="", top=0):
    r = "".join(f'<rect x="{round(x, 2)}" y="{round(y, 2)}" width="{round(a, 2)}" height="{round(b, 2)}" fill="{c}"/>' for x, y, a, b, c in rects)
    return f'<svg class="{cls}" viewBox="0 {top} {w} {h}" shape-rendering="crispEdges" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">{r}</svg>'


# ---------------- 檢查 ----------------
LIMIT = {"title": (16, 48), "text": (66, 170), "note": (50, 150), "you": (45, 130), "label": (12, 30), "date": (10, 12), "item": (26, 60), "weather": (32, 95)}


def check(d, single=False):
    """回傳錯誤清單；字數上限係特登定低，費事又變返成版字"""
    err = []

    def bi(o, kind, where):
        if not isinstance(o, dict) or not o.get("zh") or not o.get("en"):
            return err.append(f"{where}：要有 zh 同 en")
        for lang, lim in zip(("zh", "en"), LIMIT[kind]):
            if len(o[lang]) > lim:
                err.append(f"{where}.{lang}：{len(o[lang])} 字，最多 {lim}")
        if CJK.search(o["en"]):
            err.append(f"{where}.en：有中文字")

    cards = d.get("cards") or []
    if not single and not 4 <= len(cards) <= 7:
        err.append("cards 要有 4 至 7 張")
    for n, c in enumerate(cards, 1):
        w, kind = f"第 {n} 張", c.get("type")
        if kind not in ("cover", "bars", "story", "next"):
            err.append(f"{w}：type 只可以係 cover／bars／story／next")
            continue
        bi(c.get("title"), "title", f"{w}.title")
        for k in ("text", "note", "you"):
            if c.get(k):
                bi(c[k], k, f"{w}.{k}")
        if kind in ("cover", "story") and c.get("art") not in ART:
            err.append(f"{w}：art 只可以係 {'／'.join(ART)}")
        if len(c.get("stats", [])) > 2:
            err.append(f"{w}：stats 最多 2 個")
        for s in c.get("stats", []):
            bi(s.get("label"), "label", f"{w}.stats.label")
            if s.get("dir") not in ("up", "down", "flat") or not s.get("value"):
                err.append(f"{w}：stats 要有 value 同 dir（up／down／flat）")
            elif (s["value"].startswith("+") and s["dir"] == "down") or (s["value"].startswith("-") and s["dir"] == "up"):
                err.append(f"{w}：{s['value']} 同 dir {s['dir']} 相反")
        if kind == "bars":
            if not 3 <= len(c.get("rows", [])) <= 10:
                err.append(f"{w}：rows 要有 3 至 10 行")
            for r in c.get("rows", []):
                bi(r.get("name"), "label", f"{w}.rows.name")
                if not isinstance(r.get("pct"), (int, float)):
                    err.append(f"{w}：rows.pct 要係數字")
        if kind == "next":
            for x in c.get("dates", []):
                bi(x.get("date"), "date", f"{w}.dates.date")
                bi(x.get("text"), "item", f"{w}.dates.text")
            # 當期 PDF 有寫三個情景先放；冇就唔好自己作
            if c.get("weather") and [x.get("kind") for x in c["weather"]] != list(WEATHER):
                err.append(f"{w}：weather 要齊 sunny、cloudy、rainy，次序唔好變")
            for x in c.get("weather", []):
                bi(x.get("text"), "weather", f"{w}.weather")
    return err


def load(post_id):
    f = DIR / f"{post_id}.cards.json"
    if not f.is_file():
        return None
    d = json.loads(f.read_text(encoding="utf-8"))
    err = check(d)
    if err:
        raise SystemExit(f"❌ 圖卡資料有問題：{f.name}\n  - " + "\n  - ".join(err))
    return d


# ---------------- 出 HTML ----------------
def render(d, lang):
    e, zh, i = html.escape, lang == "zh", 0 if lang == "zh" else 1
    L = lambda o: e(o[lang])  # noqa: E731
    out, total = [], len(d["cards"])
    for n, c in enumerate(d["cards"], 1):
        kind, b = c["type"], []
        if c.get("art"):
            b.append(f'<div class="mc-art">{svg(ART[c["art"]](), 48, 30, top=-6)}</div>')
        b.append(f'<div class="mc-body"><h2>{L(c["title"])}</h2>')
        if c.get("stats"):
            b.append('<div class="mc-stats">' + "".join(
                f'<div class="{s["dir"]}"><b>{e(s["value"] if zh else s.get("value_en", s["value"]))}</b><span>{L(s["label"])}</span></div>' for s in c["stats"]) + "</div>")
        if c.get("text"):
            b.append(f'<p>{L(c["text"])}</p>')
        if kind == "bars":
            top = max(abs(r["pct"]) for r in c["rows"]) or 1
            rows = ""
            for r in c["rows"]:
                v, cls = r["pct"], "up" if r["pct"] > 0 else "down" if r["pct"] < 0 else "flat"
                rows += (f'<li class="{cls}"><span>{L(r["name"])}</span><i><u style="width:{abs(v) / top * 50:.1f}%"></u></i>'
                         f'<b>{v:+.1f}%</b></li>')
            b.append(f'<ul class="mc-bars">{rows}</ul>')
        if c.get("dates"):
            b.append('<ul class="mc-dates">' + "".join(f'<li><b>{L(x["date"])}</b><span>{L(x["text"])}</span></li>' for x in c["dates"]) + "</ul>")
        if c.get("weather"):
            b.append('<div class="mc-weather">' + "".join(
                f'<div>{svg(sprite(WEATHER[x["kind"]][0]), 13, 9)}<b>{WEATHER[x["kind"]][1][i]}</b><span>{L(x["text"])}</span></div>' for x in c["weather"]) + "</div>")
        if c.get("note"):
            b.append(f'<p class="mc-note">{L(c["note"])}</p>')
        if c.get("you"):
            b.append(f'<div class="mascot-say">{svg(helper("ok"), 14, 14, "mascot mc-face")}'
                     f'<div class="say"><b>{"對你有咩影響？" if zh else "What it means for you"}</b><br>{L(c["you"])}</div></div>')
        out.append(f'<section class="mc mc-{kind}"><span class="mc-n">{n} / {total}</span>{"".join(b)}</div></section>')
    return f'<div class="market-cards">{"".join(out)}</div>'


# ---------------- 大事快訊卡 ----------------
# content/updates/<日期>.flash.json：一張 story 卡。新過最新一期快訊就放列表最頂；下一期出咗就按日期落返列表
def load_flash():
    out = []
    for f in sorted(DIR.glob("*.flash.json"), reverse=True):
        d = json.loads(f.read_text(encoding="utf-8"))
        err = check({"cards": [d.get("card") or {}]}, single=True)
        if d.get("date") != f.name.removesuffix(".flash.json"):
            err.append("date 要同檔名一樣")
        if err:
            raise SystemExit(f"❌ 大事快訊卡有問題：{f.name}\n  - " + "\n  - ".join(err))
        out.append(d)
    return out


def render_flash(d, lang):
    c, zh = d["card"], lang == "zh"
    card = re.sub(r'<span class="mc-n">.*?</span>', "", render({"cards": [c]}, lang))
    y, m, day = d["date"].split("-")
    when = f"{int(m)} 月 {int(day)} 日" if zh else f"{int(day)} {['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'][int(m) - 1]}"
    return (f'<details class="flash" id="flash-{d["date"]}"><summary><span class="flash-art">{svg(ART[c["art"]](), 48, 30, top=-6)}</span>'
            f'<span class="flash-txt"><small>{"大事快訊" if zh else "News flash"} · {when}</small><b>{html.escape(c["title"][lang])}</b>'
            f'<em class="flash-open">{"對你有咩影響？撳開睇 ↓" if zh else "What it means for you ↓"}</em><em class="flash-close">{"收埋 ↑" if zh else "Close ↑"}</em></span></summary>{card}</details>')


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    files = sorted(DIR.glob("*.cards.json"))
    for f in files:
        load(f.name.removesuffix(".cards.json"))
    print(f"✅ 市場快訊圖卡正常：{len(files)} 期，大事快訊 {len(load_flash())} 張")
