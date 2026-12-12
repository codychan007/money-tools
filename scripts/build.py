"""
部署時執行：將網站生成到 dist/，令搜尋引擎同 AI 爬蟲唔使行 JavaScript 都讀到內容。

  python scripts/build.py          # 生成 dist/
  SITE_URL=https://example.com python scripts/build.py

做嘅嘢：
  - 中文頁喺根目錄，英文頁喺 en/（同一個結構），頁首有語言切換
  - 每頁加入靜態導覽列、頁尾、免責聲明、預約按鈕、理財體檢進度
  - 每頁加入 canonical、hreflang、Open Graph、favicon、結構化資料（JSON-LD）
  - 計算工具頁：將 {{TOKEN}} 換成強積金法定數字同計算例子，並加入常見問題
  - 保障資訊：2026-11 搬咗去姊妹網站「保障資訊通」（/insurance/ 用 _redirects 轉過去）
  - 市場解讀：每篇 PDF 生成獨立頁 /updates/<id>/ 同 /en/updates/<id>/
  - 生成 sitemap.xml、robots.txt

只用 Python 標準庫，Cloudflare Pages 可以直接執行。
"""
import datetime as dt
import html
import json
import math
import os
import re
import shutil
from pathlib import Path

import market_cards

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
SITE_URL = (os.environ.get("SITE_URL") or "https://codychan813.pages.dev").rstrip("/")
HKT = dt.timezone(dt.timedelta(hours=8))
TODAY = dt.datetime.now(HKT).date().isoformat()

BYLINE = "By Cody Chan"
IG = "codychan813"
IG_URL = f"https://www.instagram.com/{IG}/"

# 兩種語言嘅網站設定
SITE = {
    "zh": {"prefix": "", "html": "zh-HK", "locale": "zh_HK", "brand": "香港地一站式理財資訊通", "short": "理財資訊通",
           "switch": "EN", "switch_label": "English version", "menu": "開啟選單", "job": "保險理財顧問",
           "role_full": "・保險理財顧問", "role_short": "Cody・保險理財顧問"},
    "en": {"prefix": "/en", "html": "en", "locale": "en_HK", "brand": "HK Money Compass", "short": "HK Money Compass",
           "switch": "中文", "switch_label": "中文版", "menu": "Open menu", "job": "Insurance and financial planning consultant",
           "role_full": " · Insurance and financial planning", "role_short": "Insurance consultant"},
}
BRAND = SITE["zh"]["brand"]

# 導覽列（路徑唔包括 /en 前綴）。次序同「理財體檢」3 步一樣。
# 3 個計算工具唔放喺目錄欄（首頁同「理財體檢」已經帶得到），避免太多掣分心
# 目錄欄：理財體檢｜實用資訊欄（撳開先見資訊頁）｜預約傾談
# 中英頁首同頁尾都唔放「市場指數」／Market indices。/market/、/en/market/、數據同更新程式留低。
NAV_GROUP = ("實用資訊欄", "Useful info", [
    ("/tax/", "慳稅規劃", "Tax saver", "薪俸稅估算、扣稅三寶", "Salaries tax and top deductions"),
    ("/updates/", "市場解讀", "Market notes", "每兩星期講清楚市場", "Markets explained every two weeks"),
    ("/market/", "市場指數", "Market indices", "恒指、美股、利率、匯率", "Stocks, rates and FX, daily"),
    ("/deals/", "優惠福利", "Deals & benefits", "信用卡回贈、福利檢查", "Card rebates, benefits check"),
])
CHECKUP_PAGES = ("/health/", "/salary/", "/goal/", "/checkup/")   # 呢幾頁都標示「理財體檢」
FOOTER_LINKS = [
    # 第 2、3 步唔放喺頁尾：要由「理財體檢」逐步解鎖，避免跳步
    ("/health/", "理財體檢", "Check-up"),
    ("/tax/", "慳稅規劃", "Tax saver"), ("/updates/", "市場解讀", "Market notes"), ("/market/", "市場指數", "Market indices"),
    ("/deals/", "優惠福利", "Deals & benefits"), ("/book/", "預約傾談", "Book a chat"),
    ("/about/", "關於我", "About me"), ("/disclaimer/", "免責聲明及私隱政策", "Disclaimer & privacy"),
]
# 首頁「關於我」嘅頭像：放喺 assets/avatar.jpg（或 .png／.webp）
AVATAR_NAMES = ("avatar.jpg", "avatar.jpeg", "avatar.png", "avatar.webp")

# 理財體檢 3 步
JOURNEY = [("health", "健", "健康檢查", "Health check"), ("salary", "薪", "月薪分配", "Salary split"), ("goal", "標", "目標計算", "Goal planner")]

# 每頁用邊張分享圖、邊組常見問題
PAGE_OG = {"/": "home", "/salary/": "salary", "/goal/": "goal", "/health/": "health",
           "/updates/": "updates", "/market/": "market", "/deals/": "deals"}
PAGE_FAQ = {"/salary/": "salary", "/goal/": "goal", "/health/": "health"}
NOINDEX = {"/checkup/"}  # 個人總結頁，冇內容俾搜尋引擎

# 唔會複製到 dist 嘅嘢
EXCLUDE_TOP = {".git", ".github", ".claude", "dist", "scripts", "tests", "netlify.toml", "如何更新內容.md", "__pycache__"}

e = html.escape


def load(name):
    return json.loads((ROOT / "data" / name).read_text(encoding="utf-8"))


def money(x):
    return f"${round(x):,}"


def lang_of(path):
    return "en" if path == "/en/" or path.startswith("/en/") else "zh"


def base_path(path):
    """/en/goal/ → /goal/；中文路徑不變"""
    return path[3:] if lang_of(path) == "en" else path


def url_for(base, lang):
    return SITE[lang]["prefix"] + base


def L(obj, key, lang):
    """英文頁用 key_en，冇就用中文"""
    if lang == "en" and obj.get(f"{key}_en") not in (None, "", []):
        return obj[f"{key}_en"]
    return obj.get(key)


# ------------------------------------------------------------------
# 計算（同 assets/js/finance.js 一樣嘅公式，用嚟生成靜態例子）
# ------------------------------------------------------------------
def monthly_rate(r):
    return (1 + r) ** (1 / 12) - 1


def months_to_goal(target, savings, monthly, r):
    if savings >= target:
        return 0
    i = monthly_rate(r)
    if i == 0:
        return math.ceil((target - savings) / monthly) if monthly > 0 else None
    n = math.log((target * i + monthly) / (savings * i + monthly)) / math.log(1 + i)
    return math.ceil(round(n * 1e9) / 1e9)


def ym(months, lang="zh"):
    y, m = divmod(months, 12)
    if lang == "en":
        parts = ([f"{y} year{'s' if y > 1 else ''}"] if y else []) + ([f"{m} month{'s' if m > 1 else ''}"] if m else [])
        return " ".join(parts)
    return (f"{y} 年" if y else "") + (" " if y and m else "") + (f"{m} 個月" if m else "")


def tokens(lang):
    mpf = load("statutory.json")["mpf"]
    lo, hi, rate = mpf["minRelevantIncome"], mpf["maxRelevantIncome"], mpf["employeeRate"]
    sal = 18000
    ee = 0 if sal < lo else min(sal, hi) * rate
    take = sal - ee
    t = {
        "MPF_RATE": f"{rate * 100:g}%",
        "MPF_MIN": f"{lo:,}",
        "MPF_MAX": f"{hi:,}",
        "MPF_CAP": f"{hi * rate:,.0f}",
        "EX_SAL": f"{sal:,}",
        "EX_EE": money(ee),
        "EX_TAKE": money(take),
        "EX_NEEDS": money(take * 0.5),
        "EX_WANTS": money(take * 0.3),
        "EX_SAVE": money(take * 0.2),
        "EX_SAVE_YEAR": money(take * 0.2 * 12),
        # 常見問題用（會放入 JSON 字串，所以要 escape）
        "MPF_ASOF": json.dumps(mpf["asOf" if lang == "zh" else "asOf_en"], ensure_ascii=False)[1:-1],
        "MPF_NOTE": json.dumps(mpf.get("note" if lang == "zh" else "note_en", ""), ensure_ascii=False)[1:-1],
    }
    rows = []
    for r in (0.02, 0.04, 0.06, 0.08):
        n = months_to_goal(500000, 30000, 5000, r)
        rows.append(f"<tr><td>{r * 100:g}%</td><td>{ym(n, lang)}</td><td>{money(30000 + 5000 * n)}</td></tr>")
    t["GOAL_TABLE"] = "".join(rows)
    return t


# ------------------------------------------------------------------
# 共用版面
# ------------------------------------------------------------------
def seal(ch, cls=""):
    return f'<span class="seal{(" " + cls) if cls else ""}" aria-hidden="true">{e(ch)}</span>'


def header(path):
    lang = lang_of(path)
    S, base = SITE[lang], base_path(path)
    other = "en" if lang == "zh" else "zh"
    current = ' aria-current="page"'
    on = lambda h: (h == "/health/" and base in CHECKUP_PAGES) or h == base or (h != "/" and base.startswith(h))  # 文章頁都標示「市場解讀」
    pick = lambda zh, en: zh if lang == "zh" else en
    gname_zh, gname_en, items = NAV_GROUP
    # 「實用資訊欄」／Useful info 唔放市場指數（桌面下拉同手機選單同一個 HTML）
    items = [item for item in items if item[0] != "/market/"]
    group_on = any(on(h) for h, *_ in items)
    sublinks = "".join(
        f'<a href="{url_for(h, lang)}"{current if on(h) else ""}><b>{e(pick(zh, en))}</b><small>{e(pick(dzh, den))}</small></a>'
        for h, zh, en, dzh, den in items)
    book_current = current if on("/book/") else ""
    book_label = e(pick("預約傾談", "Book a chat"))
    book_href = url_for("/book/", lang)
    # 手機頂欄要見到同一個預約掣。選單入面嗰個喺窄屏收起，闊屏先用返選單嗰個。
    nav_book = f'<a href="{book_href}"{book_current} class="nav-book">{book_label}</a>'
    bar_book = f'<a href="{book_href}"{book_current} class="nav-book nav-book-bar">{book_label}</a>'
    links = (
        # 由計算機連結直接入嚟嘅人都知道有個主頁
        f'<a href="{url_for("/", lang)}"{current if base == "/" else ""}>{e(pick("首頁", "Home"))}</a>'
        f'<a href="{url_for("/health/", lang)}"{current if on("/health/") else ""}>{e(pick("理財體檢", "Check-up"))}</a>'
        f'<div class="nav-group{" is-current" if group_on else ""}">'
        f'<button class="nav-group-btn" type="button" aria-expanded="false" aria-controls="nav-sub">{e(pick(gname_zh, gname_en))}<span class="caret" aria-hidden="true"></span></button>'
        f'<div class="nav-sub" id="nav-sub">{sublinks}</div></div>'
        f'{nav_book}')
    return f"""
<header class="site-header">
  <div class="wrap wide">
    <div class="bar">
      <a class="brand" href="{url_for('/', lang)}">
        {seal("理", "sm brand-mark")}
        <span>{e(S["short"])}<br><small><span class="by-full">{BYLINE}<span class="by-role">{e(S["role_full"])}</span></span><span class="by-short">{e(S["role_short"])}</span></small></span>
      </a>
      <nav class="nav" id="site-nav">{links}</nav>
      <div class="head-tools">
        {bar_book}
        <a class="lang-switch" href="{url_for("/" if base == "/404.html" else base, other)}" hreflang="{SITE[other]['html']}" lang="{SITE[other]['html']}" aria-label="{e(S['switch_label'])}">{e(S["switch"])}</a>
        <button class="menu-btn" aria-label="{e(S['menu'])}" aria-expanded="false" aria-controls="site-nav">☰</button>
      </div>
    </div>
  </div>
</header>"""


FOOTER_LEGAL = {
    "zh": """<p><strong>免責聲明：</strong>本網站所有工具、文章及資料只作一般教育及參考用途，不構成任何投資、保險、稅務或法律建議，亦非任何產品之要約或招攬。
      工具所用回報率均為假設，並非保證；投資涉及風險，過往表現不代表將來。作任何財務決定前，請按個人情況尋求合適專業意見。
      市場數據及優惠資料整理自所列來源，可能有延遲或已有變動，請以官方最新公布為準。</p>""",
    "en": """<p><strong>Disclaimer:</strong> All tools, articles and information on this website are for general education and reference only.
      They are not investment, insurance, tax or legal advice, and are not an offer or solicitation for any product.
      Rates of return used in the tools are assumptions, not guarantees; investment involves risk and past performance is not indicative of future results.
      Please get suitable professional advice for your own situation before making any financial decision. Market data and card offers are compiled from the sources listed,
      may be delayed or out of date, and the latest official announcements prevail. Where the English and Chinese versions differ, the Chinese version prevails.</p>""",
}


def footer(lang):
    S = SITE[lang]
    # 中英頁尾都唔放「市場指數」／Market indices
    items = [item for item in FOOTER_LINKS if item[0] != "/market/"]
    links = "".join(f'<a href="{url_for(h, lang)}">{e(zh if lang == "zh" else en)}</a>' for h, zh, en in items)
    # 理財體檢記錄只存喺訪客部機：頁尾畀個位清除（去總結頁嘅清除掣）
    links += f'<a href="{url_for("/checkup/", lang)}#clear-box">{"清除我嘅資料" if lang == "zh" else "Clear my data"}</a>'
    return f"""
<footer class="site-footer">
  <div class="wrap wide">
    <h4>{seal("理", "sm")} {e(S["brand"])} – {BYLINE}</h4>
    <div>IG: <a href="{IG_URL}" target="_blank" rel="noopener">@{IG}</a></div>
    <div class="links">{links}</div>
    <div class="legal">
      {FOOTER_LEGAL[lang]}
      <p>© {TODAY[:4]} {e(S["brand"])}</p>
    </div>
  </div>
</footer>"""


TOOL_DISCLAIMER = {
    "zh": """<div class="disclaimer" data-disclaimer="tool">
  <strong>重要提示：</strong>計算結果只供參考，唔構成投資、保險或財務建議。</div>""",
    "en": """<div class="disclaimer" data-disclaimer="tool">
  <strong>Important:</strong> Results are for reference only and are not investment, insurance or financial advice.</div>""",
}

CTA = {
    "zh": """<div data-cta><div class="cta-seal">
  <p class="cta-lead">計完，想有人同你一齊睇清楚？</p>
  <p class="cta-sub">免費・網上約 30 分鐘，面談約 60–75 分鐘。傾下你嘅目標同疑問。</p>
  <a class="cta-btn" href="/book/">預約 1 對 1 理財傾談 <span class="arrow">→</span></a>
  <p class="cta-fine">WhatsApp・Google 日曆預約時間都得</p>
</div></div>""",
    "en": """<div data-cta><div class="cta-seal">
  <p class="cta-lead">Want someone to go through the numbers with you?</p>
  <p class="cta-sub">Free, about 30 minutes online or 60–75 in person. Talk through your goals and questions.</p>
  <a class="cta-btn" href="/en/book/">Book a 1-on-1 money chat <span class="arrow">→</span></a>
  <p class="cta-fine">Book a time by WhatsApp or Google Calendar</p>
</div></div>""",
}


# 個別頁面嘅預約框字句（data-cta-topic="..."）：講返嗰頁本身嘅問題，唔講體檢分數
CTA_TOPIC = {
    "tax": {
        "zh": ("想知扣稅三寶值唔值得做？", "免費・大約 30 分鐘。同你睇下自願醫保同 TVC／QDAP 啱唔啱你，唔使單為慳稅而買。"),
        "en": ("Are the three tax deductions worth it for you?", "Free, about 30 minutes. We'll look at whether VHIS or TVC / QDAP suits you, rather than buying just to save tax."),
    },
    "deals": {
        "zh": ("想知仲有冇其他福利啱你？", "免費・大約 30 分鐘。同你對下有冇漏咗嘅政府福利，瞭解埋你嘅理財目標。"),
        "en": ("Any other benefits that fit you?", "Free, about 30 minutes. We'll check for government help you may have missed, and get to know your money goals too."),
    },
}


def apply_cta(src, lang):
    """替換 <div data-cta>。屬性（例如 hidden）會保留，等工具頁答完題先打開。"""
    def repl(m):
        extra = m.group(1) or ""
        html = CTA[lang].replace("<div data-cta>", f"<div data-cta{extra}>", 1)
        topic = re.search(r'data-cta-topic="(\w+)"', extra)
        if topic:
            lead, sub = CTA_TOPIC[topic.group(1)][lang]
            html = re.sub(r'(<p class="cta-lead">).*?(</p>)', lambda x: x.group(1) + lead + x.group(2), html, count=1)
            html = re.sub(r'(<p class="cta-sub">).*?(</p>)', lambda x: x.group(1) + sub + x.group(2), html, count=1)
        return html
    return re.sub(r"<div data-cta([^>]*)></div>", repl, src)


def journey_bar(current, lang):
    head = {"zh": ("理財體檢 3 步", "完成 0 / 3"), "en": ("3-step money check-up", "0 of 3 done")}[lang]
    hint = {"zh": "每步接住上一步，最後拼成一頁總結。",
            "en": "Each step builds on the one before, and they come together in a one-page summary."}[lang]
    steps = []
    for n, (key, ch, zh, en) in enumerate(JOURNEY, 1):
        cur = ' aria-current="step"' if key == current else ""
        href = url_for(f"/{key}/", lang)
        # 第 1 步一開始就撳得；之後嘅步驟要上一步完成先開（journey.js paintJourney 會解鎖）
        link = f'class="step" href="{href}"' if n == 1 else f'class="step locked" data-href="{href}" aria-disabled="true"'
        steps.append(f'<a {link} data-step="{key}"{cur}>'
                     f'{seal(ch, "empty")}<span>{n}. {e(zh if lang == "zh" else en)}</span></a>')
    return (f'<nav class="journey-wrap" aria-label="{e(head[0])}"><div class="journey-head"><b>{e(head[0])}</b>'
            f'<span data-journey-count>{e(head[1])}</span></div><div class="journey">{"".join(steps)}</div>'
            f'<p class="journey-hint" data-journey-hint>{e(hint)}</p></nav>')


def avatar(lang, hero=False):
    """頭像：印章框。相本身唔係連結，淨係下面「IG @codychan813」撳得。
    彩蛋：滑鼠擺上去（或者手機撳一下）相框打直，換做揮手相（assets/avatar-wave.jpg）。"""
    found = next((n for n in AVATAR_NAMES if (ROOT / "assets" / n).exists()), None)
    alt = "Cody Chan"
    load = "eager" if hero else "lazy"
    wave = (ROOT / "assets" / "avatar-wave.jpg").exists()
    if found:
        inner = f'<img src="/assets/{found}" alt="{e(alt)}" width="320" height="320" loading="{load}">'
        if wave:
            inner += (f'<img class="wave" src="/assets/avatar-wave.jpg" alt="" aria-hidden="true" '
                      f'width="320" height="320" loading="{load}">')
    else:
        inner = '<span class="avatar-fallback" aria-hidden="true">我</span>'
        print("⚠️ 未有 assets/avatar.jpg，首頁「關於我」暫時用印章代替頭像")
    ig = f'<a class="cap-ig" href="{IG_URL}" target="_blank" rel="noopener">IG @codychan813</a>'
    cap = ig
    if hero:   # 頁頂版：相下面寫埋名同身份
        who = "Cody Chan・香港保險理財顧問" if lang == "zh" else "Cody Chan · insurance and financial planning consultant"
        cap = f'{e(who)}<br>{ig}'
    egg = ' data-egg' if found and wave else ''
    return (f'<div class="avatar-seal"><span class="frame"{egg}>{inner}</span><span class="cap">{cap}</span></div>')


def person_ld(lang="zh"):
    return {"@type": "Person", "name": "Cody Chan", "url": f"{SITE_URL}{url_for('/about/', lang)}", "sameAs": [IG_URL],
            "jobTitle": SITE[lang]["job"]}


FONTS = ('<link rel="preconnect" href="https://fonts.googleapis.com">'
         '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
         '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Noto+Sans+HK:wght@400;700&family=Noto+Serif+HK:wght@600;700&display=swap">')


def head_extra(path, title, desc, og_key, ld, noindex=False):
    lang = lang_of(path)
    base = base_path(path)
    url = SITE_URL + path
    img = f"{SITE_URL}/assets/og/{og_key}{'-en' if lang == 'en' else ''}.png"
    parts = [
        FONTS,
        f'<link rel="canonical" href="{url}">',
        f'<link rel="alternate" hreflang="zh-HK" href="{SITE_URL}{url_for(base, "zh")}">',
        f'<link rel="alternate" hreflang="en" href="{SITE_URL}{url_for(base, "en")}">',
        f'<link rel="alternate" hreflang="x-default" href="{SITE_URL}{url_for(base, "zh")}">',
        '<link rel="icon" href="/assets/favicon.svg" type="image/svg+xml">',
        '<link rel="icon" href="/assets/favicon-32.png" sizes="32x32" type="image/png">',
        '<link rel="apple-touch-icon" href="/assets/apple-touch-icon.png">',
        f'<meta property="og:site_name" content="{e(SITE[lang]["brand"])}">',
        f'<meta property="og:locale" content="{SITE[lang]["locale"]}">',
        f'<meta property="og:type" content="{"article" if base.startswith("/updates/") and base != "/updates/" else "website"}">',
        f'<meta property="og:title" content="{e(title)}">',
        f'<meta property="og:description" content="{e(desc)}">',
        f'<meta property="og:url" content="{url}">',
        f'<meta property="og:image" content="{img}">',
        '<meta property="og:image:width" content="1200">',
        '<meta property="og:image:height" content="630">',
        '<meta name="twitter:card" content="summary_large_image">',
    ]
    if noindex:
        parts.append('<meta name="robots" content="noindex">')
    for block in ld:
        block = {"@context": "https://schema.org", **block}
        parts.append('<script type="application/ld+json">' +
                     json.dumps(block, ensure_ascii=False).replace("</", "<\\/") + "</script>")
    return "\n  ".join(parts)


def fill(text, lang):
    for k, v in TOKENS[lang].items():
        text = text.replace("{{" + k + "}}", v)
    return text


def faq_html_and_ld(key, lang):
    name = "faq.json" if lang == "zh" else "faq.en.json"
    items = json.loads(fill((ROOT / "content" / name).read_text(encoding="utf-8"), lang))[key]
    body = "".join(
        f'<details class="faq"><summary>{e(q["q"])}</summary>'
        + (f'<div class="faq-body">{q["a"]}</div>' if q["a"].lstrip().startswith("<") else f'<p>{q["a"]}</p>')
        + '</details>' for q in items)
    title = "常見問題" if lang == "zh" else "Frequently asked questions"
    section = f'<section class="card"><h2>{title}</h2>{body}</section>'
    ld = {"@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q["q"],
         "acceptedAnswer": {"@type": "Answer", "text": re.sub(r"<[^>]+>", "", q["a"])}} for q in items]}
    return section, ld


# Cody 自己唔計入統計：開過 /?me=1 嘅機（記喺 localStorage），攔住 Cloudflare Web Analytics 嘅數據傳送。
# 統計程式係 Cloudflare Pages 部署時自動加入，所以唔改 Cloudflare 設定，只喺瀏覽器攔截送去 cloudflareinsights 嘅請求。
# 冇開過連結嘅訪客：呢段一開頭就 return，乜都唔做。?me=0 可以取消。
# 排版：每段字最尾幾隻字黐埋，避免最尾一行得一兩隻字（assets/js/nowidow.js）
NO_WIDOW = '<script src="/assets/js/nowidow.js" defer></script>\n  '
NO_STATS = """<script>(function(){try{var k='hkmc-no-stats',q=location.search;
if(/[?&]me=1(&|$)/.test(q))localStorage.setItem(k,'1');
if(/[?&]me=0(&|$)/.test(q))localStorage.removeItem(k);
if(localStorage.getItem(k)!=='1')return;
var bad=function(u){u=String(u||'');return u.indexOf('cloudflareinsights.com')>-1||u.indexOf('/cdn-cgi/rum')>-1;};
if(navigator.sendBeacon){var sb=navigator.sendBeacon.bind(navigator);navigator.sendBeacon=function(u,d){return bad(u)?true:sb(u,d);};}
if(window.fetch){var f=window.fetch;window.fetch=function(i,o){var u=typeof i==='string'?i:(i&&i.url);return bad(u)?Promise.resolve(new Response(null,{status:204})):f.apply(this,arguments);};}
var xo=XMLHttpRequest.prototype.open,xs=XMLHttpRequest.prototype.send;
XMLHttpRequest.prototype.open=function(m,u){this._noStats=bad(u);return xo.apply(this,arguments);};
XMLHttpRequest.prototype.send=function(){if(this._noStats)return;return xs.apply(this,arguments);};
if(/[?&]me=1(&|$)/.test(q))document.addEventListener('DOMContentLoaded',function(){var d=document.createElement('div');
d.textContent=document.documentElement.lang.indexOf('en')===0?'\\u2713 Visits from this device are not counted':'\\u2713 \\u5462\\u90e8\\u6a5f\\u5605\\u700f\\u89bd\\u5514\\u6703\\u8a08\\u5165\\u7d71\\u8a08';
d.style.cssText='position:fixed;left:50%;bottom:16px;transform:translateX(-50%);z-index:2000;background:#4F6B3A;color:#fff;padding:8px 14px;border-radius:8px;font:700 14px/1.4 sans-serif;box-shadow:2px 2px 0 rgba(0,0,0,.2)';
document.body.appendChild(d);setTimeout(function(){d.remove();},3000);});
}catch(e){}})();</script>"""


# 「去做理財體檢」細卡（市場快訊文章尾、信用卡優惠清單尾）。做晒 3 步嘅訪客會自動收埋。
CHECKUP_TEASER = {
    "market": {
        "zh": ("睇完市況，想知自己荷包撐唔撐得住？", "3 分鐘理財體檢，你就會知"),
        "en": ("Seen the markets? Can your own wallet hold up?", "Find out with a 3-minute money check-up"),
    },
    "cards": {
        "zh": ("申請信用卡之前，不如先睇吓你每月使幾多、儲幾多", "3 分鐘理財體檢"),
        "en": ("Before applying for a card, see how much you spend and save each month", "3-minute money check-up"),
    },
}
TEASER_HIDE = ("<script>(function(){try{var j=JSON.parse(localStorage.getItem('hkmc-checkup-v1')||'{}');"
               "if(j.health&&j.salary&&j.goal)document.querySelectorAll('[data-checkup-teaser]').forEach(function(e){e.hidden=true;});}catch(e){}})();</script>")


TEASER_TITLE = {"zh": "睇完，不如計吓自己", "en": "Done reading? Run your own numbers"}


def checkup_teaser(lang, kind):
    """一段獨立部分：大標題（同總結頁「下一步可以睇」一樣嘅毛筆底線）＋體檢細卡；同上面內容隔開"""
    head, sub = CHECKUP_TEASER[kind][lang]
    return (f'<section class="checkup-teaser-box" data-checkup-teaser>'
            f'<h2 class="section-title"><span class="brush">{e(TEASER_TITLE[lang])}</span></h2>'
            f'<a class="teaser checkup-teaser" href="{url_for("/health/", lang)}">'
            f'<span class="seal" aria-hidden="true">檢</span><div><b>{e(head)}</b><span>{e(sub)}</span></div>'
            f'<span class="arrow">→</span></a></section>{TEASER_HIDE}')


def finish_page(src, path, extra_ld=None, noindex=False):
    """將來源 HTML 變成完整靜態頁"""
    lang = lang_of(path)
    base = base_path(path)
    title = re.search(r"<title>(.*?)</title>", src, re.S).group(1).strip()
    m = re.search(r'<meta name="description" content="([^"]*)"', src)
    desc = html.unescape(m.group(1)) if m else ""
    ld = list(extra_ld or [])

    src = fill(src, lang)
    if base in PAGE_FAQ and "<!--FAQ-->" in src:
        section, faq_ld = faq_html_and_ld(PAGE_FAQ[base], lang)
        src = src.replace("<!--FAQ-->", section)
        ld.append(faq_ld)

    src = src.replace('<div data-disclaimer="tool"></div>', TOOL_DISCLAIMER[lang])
    src = src.replace('<div data-checkup-teaser="cards"></div>', checkup_teaser(lang, "cards"))
    src = apply_cta(src, lang)
    if "<div data-avatar></div>" in src:
        src = src.replace("<div data-avatar></div>", avatar(lang))
    # 8-bit 小角色：同 assets/js/mascot.js 一樣，直接寫入 HTML，開頁唔會跳位
    src = re.sub(r'<span data-helper="(\w+)"></span>', lambda mm: market_cards.svg(market_cards.helper(mm.group(1)), 14, 14, "mascot"), src)
    if "<div data-avatar-hero></div>" in src:
        src = src.replace("<div data-avatar-hero></div>", f'<div class="hero-photo">{avatar(lang, hero=True)}</div>')
    src = re.sub(r'<div data-journey="(\w*)"></div>', lambda mm: journey_bar(mm.group(1), lang), src)
    src = re.sub(r'<span data-seal="(.)"></span>', lambda mm: seal(mm.group(1), "sm"), src)
    src = re.sub(r'<meta name="theme-color" content="[^"]*">', '<meta name="theme-color" content="#F3ECDD">', src)
    # 鍵盤彈出時縮版面視窗，聚焦嘅輸入框先可以被捲到鍵盤上面（Chrome / Samsung Internet）
    src = re.sub(
        r'<meta name="viewport" content="[^"]*">',
        '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover, interactive-widget=resizes-content">',
        src, count=1)
    og_key = PAGE_OG.get(base, "updates" if base.startswith("/updates/") else "home")
    src = src.replace('<link rel="stylesheet" href="/assets/css/style.css">',
                      NO_STATS + '\n  <link rel="stylesheet" href="/assets/css/style.css">\n  ' + NO_WIDOW +
                      head_extra(path, title, desc, og_key, ld, noindex or base in NOINDEX), 1)
    src = src.replace("<body>", "<body>" + header(path), 1)
    src = src.replace("</main>", "</main>" + footer(lang), 1)
    leftover = re.findall(r"\{\{[A-Z_]+\}\}", src)
    if leftover:
        raise SystemExit(f"{path}：未替換嘅 token {leftover}")
    return src


# ------------------------------------------------------------------
# 保障資訊頁
# ------------------------------------------------------------------
TXT = {
    "zh": {"source": "來源：", "asof": "｜資料截至：", "stale": "資料或已過時，請以官方最新公布為準", "stale_short": "資料或已過時",
           "see_also": "另見：", "fees_head": ("項目", "收費", "備註"), "costs_head": ("手術", "醫院", "P50", "P90", "資料期"),
           "tip_private": "小貼士：入院前可以要求醫院提供書面費用預算，亦可以喺醫院網站搵「過往收費統計」比較。",
           "no_policy": "最近三個月未有新嘅重要醫療政策。", "archive": "過往政策更新",
           "archive_note": "以下係較早嘅政策消息，部分內容可能已有變化，請以最新公布為準。",
           "policy_asof": "本部分最後整理：{d}（每月 1 號更新）", "solves": "解決："},
    "en": {"source": "Source: ", "asof": " | Data as of: ", "stale": "May be out of date; the latest official figures prevail", "stale_short": "May be out of date",
           "see_also": "See also: ", "fees_head": ("Item", "Fee", "Notes"), "costs_head": ("Procedure", "Hospital", "P50", "P90", "Period"),
           "tip_private": "Tip: before admission you can ask the hospital for a written fee estimate, and compare the “historical bill statistics” on hospital websites.",
           "no_policy": "No major new healthcare policy in the last three months.", "archive": "Earlier policy updates",
           "archive_note": "These are older policy updates; some details may have changed since. The latest announcements prevail.",
           "policy_asof": "This section last reviewed: {d} (updated on the 1st of each month)", "solves": "Covers: "},
}


def a(url, text):
    return f'<a href="{e(url)}" target="_blank" rel="noopener">{e(text)}</a>'


def stale_badge(review_by, text):
    # 空白佔位：由瀏覽器按當日日期決定要唔要加入提示文字（insurance.js），
    # 咁爬蟲唔會誤讀一段隱藏嘅「過時」字眼
    return f' <span class="badge stale" data-review-by="{e(review_by or "")}" data-stale-text="{e(text)}" hidden></span>' if review_by else ""


def source_line(it, lang):
    T = TXT[lang]
    src_name = L(it, "source", lang)
    src = a(L(it, "sourceUrl", lang), src_name) if it.get("sourceUrl") else e(src_name or "")
    asof = f"{T['asof']}{e(L(it, 'asOf', lang))}" if it.get("asOf") else ""
    return f'<div class="source">{T["source"]}{src}{asof}{stale_badge(it.get("reviewBy"), T["stale"])}</div>'


def stat_cards(items, lang):
    out = []
    for it in items:
        sub = f"<span>{e(L(it, 'sub', lang))}</span>" if it.get("sub") else ""
        src = source_line(it, lang) if it.get("source") else ""
        out.append(f'<div class="stat"><span>{e(L(it, "label", lang))}</span>'
                   f'<b class="num" style="font-size:1.5rem">{e(L(it, "value", lang))}</b>{sub}{src}</div>')
    return f'<div class="grid cols-2">{"".join(out)}</div>'


def extra_sources(lst, lang):
    sep = "、" if lang == "zh" else ", "
    return sep.join(a(L(s, "url", lang), L(s, "name", lang)) for s in lst or [])


def policy_item(it, lang):
    pts = "".join(f"<li>{e(p)}</li>" for p in L(it, "points", lang))
    return (f'<div class="policy-item"><span class="badge">{e(it["date"])}</span><h3>{e(L(it, "title", lang))}</h3>'
            f'<ul>{pts}</ul><div class="source">{TXT[lang]["source"]}{a(L(it, "sourceUrl", lang), L(it, "source", lang))}</div></div>')


# ------------------------------------------------------------------
# 市場解讀
# ------------------------------------------------------------------
UPD = {
    "zh": {"disclaimer": """<div class="disclaimer"><strong>重要提示：</strong>市場解讀只係一般資訊整理，反映撰寫時嘅公開資料，
  不構成任何投資建議，亦唔係買賣任何資產嘅推介。投資涉及風險，過往表現不代表將來。</div>""",
           "read": "閱讀全文 →", "seal": "讀", "back": "← 所有市場解讀", "draft": "草稿：未經審閱，請勿分享或公開。", "period": "回顧期 {p}｜",
           "asof": "數據截至 {d}", "highlights": "本期重點", "open": "全螢幕開啟 PDF", "download": "下載 PDF", "full": "睇完整文字版（連資料來源）", "loading": "PDF 載入中……",
           "pdf_note": "", "empty": "第一篇市場解讀準備緊，遲啲再嚟睇。"},
    "en": {"disclaimer": """<div class="disclaimer"><strong>Important:</strong> Market notes are a general summary of public information at the time of writing.
  They are not investment advice or a recommendation to buy or sell any asset. Investment involves risk; past performance is not indicative of future results.</div>""",
           "read": "Read more →", "seal": "讀", "back": "← All market notes", "draft": "Draft: not yet reviewed. Please don't share.", "period": "Covering {p} | ",
           "asof": "Data as of {d}", "highlights": "Key points", "open": "Open the PDF", "download": "Download the PDF", "full": "Read the full version (with sources)", "loading": "Loading the PDF…",
           "pdf_note": '<div class="lang-note">The full report (PDF) is written in Chinese. The key points above are in English.</div>',
           "empty": "The first market note is on its way. Check back soon."},
}


def post_card(p, lang):
    href = url_for(f"/updates/{p['id']}/", lang)
    return (f'<a class="card tool-card" href="{href}"><span class="badge">{e(p["date"])}</span>'
            f'<h3>{e(L(p, "title", lang))}</h3><span class="go">{UPD[lang]["read"]}</span></a>')   # 列表只顯示日期同標題；摘要入文章頁先睇


MONTHS_EN = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]


def post_row(p, lang):
    """舊期：一行（日期＋標題）"""
    y, m, d = (int(x) for x in p["date"].split("-"))
    day = f"{m} 月 {d} 日" if lang == "zh" else f"{d} {MONTHS_EN[m - 1][:3]}"
    href = url_for(f"/updates/{p['id']}/", lang)
    return (f'<a class="post-row" href="{href}"><span class="d">{day}</span>'
            f'<span class="t">{e(L(p, "title", lang))}</span><span class="arrow">→</span></a>')


def month_groups(posts, lang):
    out, cur = [], None
    for p in posts:
        y, m, _ = (int(x) for x in p["date"].split("-"))
        key = f"{y} 年 {m} 月" if lang == "zh" else f"{MONTHS_EN[m - 1]} {y}"
        if key != cur:
            if cur is not None:
                out.append("</div>")
            out.append(f'<h3 class="post-month">{key}</h3><div class="post-rows">')
            cur = key
        out.append(post_row(p, lang))
    if cur is not None:
        out.append("</div>")
    return "".join(out)


def posts_list(published, lang, show=6):
    """列表頁：最新一期做頭條（加 2 句重點）；其餘一行、按月份分組；最近 show 期之後收入「睇更多」"""
    if not published:
        return f'<div class="card center muted">{UPD[lang]["empty"]}</div>'
    top = published[0]
    pts = "".join(f"<li>{e(h)}</li>" for h in (L(top, "highlights", lang) or [])[:2])
    href = url_for(f"/updates/{top['id']}/", lang)
    head = (f'<a class="card tool-card" href="{href}"><span class="badge">{e(top["date"])}</span>'
            f'<h3>{e(L(top, "title", lang))}</h3>' + (f'<ul class="tips">{pts}</ul>' if pts else "")
            + f'<span class="go">{UPD[lang]["read"]}</span></a>')
    rest = published[1:]
    seen, more = rest[:show - 1], rest[show - 1:]
    # 大事快訊卡：新過最新一期就放最頂；下一期出咗落最新一期下面；再下一期出咗就唔再顯示（大約 2 至 4 星期）
    last = published[1]["date"] if len(published) > 1 else ""
    flashes = [f for f in market_cards.load_flash() if f["date"] > last]
    html = "".join(market_cards.render_flash(f, lang) for f in flashes if f["date"] > top["date"]) + head
    html += "".join(market_cards.render_flash(f, lang) for f in flashes if f["date"] <= top["date"])
    if seen:
        html += f'<section class="card">{month_groups(seen, lang)}'
        if more:
            label = f"睇更多舊期（{len(more)} 期）" if lang == "zh" else f"Show older notes ({len(more)})"
            html += f'<details class="more-posts"><summary>{label}</summary>{month_groups(more, lang)}</details>'
        html += "</section>"
    return html


def post_link(p, lang):
    """主頁「計完之後，仲可以睇」：最新一期市場解讀，一行標題 + 日期"""
    href = url_for(f"/updates/{p['id']}/", lang)
    return (f'<a class="teaser" href="{href}"><span data-seal="{UPD[lang]["seal"]}"></span>'
            f'<div><b>{e(L(p, "title", lang))}</b><span>{e(p["date"])}</span></div><span class="arrow">→</span></a>')


def pdf_for(p, lang):
    """中文頁用 file；有 file_en 時英文頁用英文 PDF。舊期冇 file_en，英文頁繼續用中文 PDF。"""
    if lang == "en" and p.get("file_en"):
        return p["file_en"]
    return p["file"]


def require_public_pdf(url):
    path = ROOT / str(url).lstrip("/")
    if not path.is_file():
        raise SystemExit(f"❌ 找不到市場解讀 PDF：{url}")


def update_page(p, lang, older=None, newer=None):
    U = UPD[lang]
    S = SITE[lang]
    hl = "".join(f"<li>{e(h)}</li>" for h in (L(p, "highlights", lang) or []))
    hl_html = f'<section class="card"><h2>{U["highlights"]}</h2><ul class="tips">{hl}</ul></section>' if hl else ""
    # 最新一期出咗之後有大事快訊：頂部加一行帶去列表頁嗰張卡
    flash = [f for f in market_cards.load_flash() if f["date"] > p["date"]] if not newer else []
    news = ""
    if flash:
        news = (f'<a class="flash-link" href="{url_for("/updates/", lang)}#flash-{flash[0]["date"]}">'
                f'{"呢期出咗之後有新消息：" if lang == "zh" else "Since this issue: "}{e(flash[0]["card"]["title"][lang])} →</a>')
    cards = market_cards.load(p["id"])   # 冇圖卡資料檔嘅舊期照舊顯示重點同 PDF
    draft = p.get("status") != "published"
    banner = f'<div class="sample-banner">{U["draft"]}</div>' if draft else ""
    period_txt = L(p, "period", lang) or ""
    if lang == "en" and not p.get("period_en"):
        period_txt = period_txt.replace(" 至 ", " to ")
    period = U["period"].format(p=e(period_txt)) if period_txt else ""
    title = L(p, "title", lang)
    summary = L(p, "summary", lang)
    pdf = pdf_for(p, lang)
    # 英文 PDF 上線後，唔可以再話呢期全文係中文。冇 file_en 嘅舊期維持原句。
    note = "" if lang == "en" and p.get("file_en") else U["pdf_note"]
    sep = "｜" if lang == "zh" else " | "
    # 上一期（較舊）／下一期（較新）
    links = []
    if older:
        links.append(f'<a class="prev" href="{url_for(f"/updates/{older['id']}/", lang)}"><small>{"← 上一期" if lang == "zh" else "← Previous"}</small>{e(L(older, "title", lang))}</a>')
    if newer:
        links.append(f'<a class="next" href="{url_for(f"/updates/{newer['id']}/", lang)}"><small>{"下一期 →" if lang == "zh" else "Next →"}</small>{e(L(newer, "title", lang))}</a>')
    nav = f'<nav class="post-nav">{"".join(links)}</nav>' if links else ""
    full = f"""{hl_html}
      {note}
      <div class="grid cols-2">
        <a class="btn block pdf-open" href="{e(pdf)}" target="_blank" rel="noopener">{U['open']}</a>
        <a class="btn secondary block" href="{e(pdf)}" download>{U['download']}</a>
      </div>
      <div id="pdf-pages" class="stack" data-pdf="{e(pdf)}"><div class="card center muted">{U['loading']}</div></div>"""
    if cards:
        # 有圖卡：圖卡行先，完整文字版（重點＋PDF，連資料來源）收埋，撳開先載入 PDF
        body = (market_cards.render(cards, lang)
                + f'<details class="full-text" id="full-text"><summary>{U["full"]}</summary><div class="stack">{full}</div></details>')
    else:
        body = ("" if hl_html.strip() else f"<p>{e(summary)}</p>") + full
    # 文章／PDF 頁唔放頁底預約掣。頂欄「預約傾談」同頁尾連結保留；PDF 同內文唔改。
    src = f"""<!doctype html>
<html lang="{S['html']}">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover, interactive-widget=resizes-content">
  <title>{e(title)}{sep}{e(S['brand'])}</title>
  <meta name="description" content="{e(summary)}">
  <meta name="theme-color" content="#F3ECDD">
  <link rel="stylesheet" href="/assets/css/style.css">
</head>
<body>
<main>
  <div class="wrap stack">
    <a href="{url_for('/updates/', lang)}">{U['back']}</a>
    {banner}
    <article class="stack">
      <div><span class="badge">{e(p['date'])}</span> <span class="muted" style="font-size:13px">{period}{U['asof'].format(d=e(p.get('dataAsOf', p['date'])))}</span></div>
      <h1>{e(title)}</h1>
      {news}
      {body}
    </article>
    {nav}
    {checkup_teaser(lang, "market")}
    {U['disclaimer']}
  </div>
</main>
<script type="module" src="/assets/js/updates.js"></script>
</body>
</html>
"""
    path = url_for(f"/updates/{p['id']}/", lang)
    ld = [{"@type": "Article", "headline": title, "description": summary, "datePublished": p["date"],
           "inLanguage": S["html"], "author": person_ld(lang),
           "publisher": {"@type": "Organization", "name": S["brand"], "logo": {"@type": "ImageObject", "url": f"{SITE_URL}/assets/apple-touch-icon.png"}},
           "image": f"{SITE_URL}/assets/og/updates{'-en' if lang == 'en' else ''}.png", "mainEntityOfPage": f"{SITE_URL}{path}"}]
    return finish_page(src, path, ld, noindex=draft)


def include_drafts():
    """正式站（Cloudflare Pages 嘅 main）唔發佈草稿。
    預覽部署同本機 build 保留草稿，方便 /updates/?preview=1。"""
    if os.environ.get("CF_PAGES") == "1":
        return os.environ.get("CF_PAGES_BRANCH", "main") != "main"
    return True


def strip_unpublished(published, all_posts):
    """正式部署唔好把草稿頁、草稿清單同只供草稿用嘅 PDF 放到 dist。"""
    if include_drafts():
        return published, all_posts
    keep = set()
    for p in published:
        keep.add(p.get("file"))
        if p.get("file_en"):
            keep.add(p["file_en"])
    for p in all_posts:
        if p.get("status") == "published":
            continue
        for key in ("file", "file_en"):
            url = p.get(key)
            if url and url not in keep:
                f = DIST / str(url).lstrip("/")
                if f.is_file():
                    f.unlink()
    data_path = DIST / "data" / "updates.json"
    data = json.loads(data_path.read_text(encoding="utf-8"))
    data["posts"] = [p for p in data.get("posts", []) if p.get("status") == "published"]
    data_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return published, [p for p in all_posts if p.get("status") == "published"]


def published_posts():
    posts = load("updates.json")["posts"]
    for p in posts:
        require_public_pdf(p["file"])
        if p.get("file_en"):
            require_public_pdf(p["file_en"])
        if p.get("status") == "published" and not (p.get("title_en") and p.get("summary_en")):
            print(f"⚠️ 市場解讀 {p['id']} 未有英文 title_en／summary_en，英文頁會暫時用中文")
    return sorted([p for p in posts if p.get("status") == "published"], key=lambda p: p["date"], reverse=True), posts


# ------------------------------------------------------------------
def main():
    global TOKENS
    TOKENS = {lang: tokens(lang) for lang in SITE}
    DIST.mkdir(exist_ok=True)
    for old in DIST.iterdir():  # 清空內容（唔刪資料夾本身，本機預覽伺服器開住都得）
        shutil.rmtree(old) if old.is_dir() else old.unlink()
    for item in ROOT.iterdir():
        if item.name in EXCLUDE_TOP:
            continue
        if item.is_dir():
            shutil.copytree(item, DIST / item.name, ignore=shutil.ignore_patterns("*.md", "__pycache__"))
        else:
            shutil.copy2(item, DIST / item.name)

    published, all_posts = strip_unpublished(*published_posts())
    pages = []
    for f in sorted(DIST.rglob("index.html")):
        rel = f.relative_to(DIST).parent.as_posix()
        path = "/" if rel == "." else f"/{rel}/"
        lang, base = lang_of(path), base_path(path)
        src = f.read_text(encoding="utf-8")
        ld = []
        if base == "/":
            latest = published[0] if published else None
            if latest:
                src = re.sub(r'<div id="latest-update"[^>]*>.*?</div>',
                             f'<div id="latest-update">{post_link(latest, lang)}</div>', src, count=1, flags=re.S)
            ld = [{"@type": "WebSite", "name": SITE[lang]["brand"], "url": SITE_URL + url_for("/", lang), "inLanguage": SITE[lang]["html"]},
                  person_ld(lang)]
        elif base == "/updates/":
            src = src.replace("<!--POSTS-->", posts_list(published, lang))
            src = src.replace('<div data-checkup-teaser="market"></div>', checkup_teaser(lang, "market"))
        elif base == "/about/":
            ld = [person_ld(lang)]
        f.write_text(finish_page(src, path, ld), encoding="utf-8")
        if base not in NOINDEX:
            pages.append(path)

    for p in all_posts:
        i = next((k for k, q in enumerate(published) if q["id"] == p["id"]), None)
        older = published[i + 1] if i is not None and i + 1 < len(published) else None
        newer = published[i - 1] if i is not None and i > 0 else None
        for lang in SITE:
            out = DIST / url_for(f"/updates/{p['id']}/", lang).strip("/") / "index.html"
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(update_page(p, lang, older, newer), encoding="utf-8")

    # 404（中英對照）
    nf = DIST / "404.html"
    if nf.exists():
        nf.write_text(finish_page(nf.read_text(encoding="utf-8"), "/404.html", noindex=True), encoding="utf-8")

    # sitemap + robots
    deals = load("deals.json")["updatedOn"]
    lastmod = {"/deals/": deals, "/updates/": published[0]["date"] if published else TODAY}
    urls = [(p, lastmod.get(base_path(p), TODAY)) for p in pages]
    urls += [(url_for(f"/updates/{p['id']}/", lang), p["date"]) for p in published for lang in SITE]
    sm = "".join(f"<url><loc>{SITE_URL}{u}</loc><lastmod>{d}</lastmod></url>" for u, d in urls)
    (DIST / "sitemap.xml").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{sm}</urlset>\n', encoding="utf-8")
    (DIST / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {SITE_URL}/sitemap.xml\n", encoding="utf-8")
    print(f"✅ 已生成 dist/：{len(pages)} 個頁面（中英）、{len(all_posts)} 篇市場解讀，網址 {SITE_URL}")


TOKENS = {}
if __name__ == "__main__":
    main()
