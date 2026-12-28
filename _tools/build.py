#!/usr/bin/env python3
"""親の暮らし見守りガイド：全ページを生成する。

  python3 _tools/build.py

- 商品は data/products.json の1か所で管理する（画像・リンク・理由・価格）。
- 記事の本文は _content/<ページ名>.html。先頭の <!--meta {...} --> がタイトル等。
- 本文の中に書ける差し込み：
    <!--products:ID,ID-->     商品カード（画像なしの商品は文字の紹介枠）
    <!--compare {...} -->     画像付き比較表 {"ids":[..],"rows":[["見出し",[各列..]],..]}
    <!--pick {...} -->        1点ずつの理由 {"id","label","text","check"}
    <!--part:NAME-->          _parts/NAME.html をそのまま入れる（テレビの音の確認表）
    <!--checklist:NAME-->     確認表（_data/checklists/NAME.json）
- トップ（index.html）・商品一覧（products.html）・sitemap.xml はこのファイルの中で組み立てる。
"""
import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://oya-mimamori.pages.dev/"   # 2026-12-27 Cloudflare Pages へ移行（旧: kurage-inc.github.io/senior-gift-guide/）
SITE = "親の暮らし見守りガイド"

DATA = json.loads((ROOT / "_data/products.json").read_text())
CATS = dict(DATA["categories"])
AMAZON_TAG = "mimamori01-22"   # 2026-12-27〜 このサイト専用のトラッキングID（旧: kurage0b0-22 は他サイトと共用）
for _p in DATA["products"]:   # Amazon のリンクは必ずこのサイトの ID にそろえる（夜間作業で別の ID が入っても直す）
    if _p.get("store") == "amazon" and "amazon.co.jp" in _p.get("url", ""):
        _p["url"] = re.sub(r"([?&])tag=[^&]*", r"\1tag=" + AMAZON_TAG, _p["url"]) if "tag=" in _p["url"] else _p["url"] + ("&" if "?" in _p["url"] else "?") + "tag=" + AMAZON_TAG
PROD = {p["id"]: p for p in DATA["products"]}

# 気がかり（トップの主役）。page は content/ のページ名
WORRIES = json.loads((ROOT / "_data" / "worries.json").read_text())  # 気がかりの一覧（トップの並び順）
GA_ID = "G-0H92XFE1BY"  # GA4 測定ID
READS = ["checklist", "newyear", "gift", "standard"]  # 読みもの
TOP_RANK = ["B0FHVYQR8H", "B0CPY9WBDV", "B0D8HJTJPP", "B08L9LWWTX", "B07QL4685N"]
STORE = {"amazon": "Amazonで見る", "rakuten": "楽天市場で見る", "a8": "公式サイトを見る", "moshimo": "公式サイトを見る"}   # moshimo＝もしもアフィリエイト（2026-12-27〜）
REL = 'rel="nofollow sponsored noopener" target="_blank"'

e = html.escape


def load_pages():
    pages = {}
    for f in sorted((ROOT / "_content").glob("*.html")):
        s = f.read_text()
        m = re.match(r"<!--meta (\{.*?\}) -->\n", s, re.S)
        meta = json.loads(m.group(1))
        meta["body"] = s[m.end():]
        meta["name"] = f.stem
        pages[f.stem] = meta
    return pages


def visual(p):
    """商品は画像、案件は公式バナー"""
    return img(p) if p.get("img") else banner(p)


def img(p, cls="thumb", style=""):
    return f'<div class="{cls}"{style}><img src="{e(p["img"])}" alt="{e(p["name"])}" loading="lazy"></div>'


def pixel(p):
    return f'<img src="{e(p["pixel"])}" width="1" height="1" alt="">' if p.get("pixel") else ""


def price_html(p):
    if p.get("price"):
        return f'<span class="price">{e(p["price"])}</span><span class="pnote">{e(p.get("price_note", ""))}</span>'
    return '<span class="pnote">価格・在庫はリンク先で確認</span>'


def btn(p, label=None, cls="btn"):
    rk = f'<a class="rk" href="{e(p["rakuten"])}" {REL}>楽天市場で探す</a>' if p.get("rakuten") else ""
    ms = ' referrerpolicy="no-referrer-when-downgrade" attributionsrc' if p["store"] == "moshimo" else ""   # もしもの指定の属性
    return f'<a class="{cls}" href="{e(p["url"])}" {REL}{ms}>{label or STORE[p["store"]]}</a>{rk}{pixel(p)}'


def banner(p):
    """A8 の公式バナー（受け取ったコードをそのまま入れる）"""
    if not p.get("banner"):
        return ""
    note = f'<p class="bnote">{e(p["banner_note"])}</p>' if p.get("banner_note") else ""
    return f'<div class="banner">{p["banner"]}</div>{note}'


def card(p):
    return (f'<article class="pcard" data-cat="{p["cat"]}" data-text="{e(p["name"] + " " + CATS[p["cat"]] + " " + p["reason"])}">'
            f'<a href="{e(p["url"])}" {REL} tabindex="-1" aria-hidden="true">{img(p)}</a>'
            f'<span class="cat">{CATS[p["cat"]]}</span><h3><a href="{e(p["url"])}" {REL}>{e(p["name"])}</a></h3>'
            f'{price_html(p)}<p class="why" style="margin:0">{e(p["reason"])}</p>{btn(p)}</article>')


def tcard(p, detailed=True):
    text = p["detail"] if detailed and p.get("detail") else e(p["reason"])
    return (f'<article class="tcard" data-cat="{p["cat"]}" data-text="{e(p["name"] + " " + CATS[p["cat"]] + " " + p["reason"])}">'
            f'{banner(p)}<span class="cat">{CATS[p["cat"]]}</span><h3>{e(p["name"])}</h3>{price_html(p)}'
            f'<p class="why" style="margin:0">{text}</p>{btn(p)}</article>')


def products_block(ids):
    ps = [PROD[i] for i in ids]
    out = ""
    withimg = [p for p in ps if p.get("img")]
    if withimg:
        out += '<div class="grid">' + "".join(card(p) for p in withimg) + "</div>"
    out += tgrid(tcard(p) for p in ps if not p.get("img"))
    return out


def tgrid(cards):
    """案件（バナー付きカード）は横2列に並べる（スマホは1列）"""
    html = "".join(cards)
    return f'<div class="tgrid">{html}</div>' if html else ""


def compare_block(spec):
    ids = spec["ids"]
    w = int(84 / len(ids))
    head = '<th scope="col" style="width:16%;background:#fff"></th>' + "".join(
        f'<th scope="col" style="width:{w}%"><div class="cmp-head">{visual(PROD[i])}<b>{e(PROD[i]["name"])}</b></div></th>' for i in ids)
    rows = "".join(f'<tr><th scope="row">{e(r[0])}</th>' + "".join(f"<td>{e(c)}</td>" for c in r[1]) + "</tr>" for r in spec["rows"])
    rows += '<tr><th scope="row">価格</th>' + "".join(f"<td>{price_html(PROD[i])}</td>" for i in ids) + "</tr>"
    rows += '<tr><th scope="row"></th>' + "".join(f"<td>{btn(PROD[i])}</td>" for i in ids) + "</tr>"
    return f'<div class="scroll cmp"><table><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table></div>'


def pick_block(spec):
    p = PROD[spec["id"]]
    vis = img(p) if p.get("img") else f'<div class="pick-ban">{banner(p)}</div>'
    return (f'<div class="pick">{vis}<div class="txt"><span class="kicker">{e(spec["label"])}</span>'
            f'<h3>{e(p["name"])}</h3><p>{e(spec["text"])}</p>'
            f'<p class="chk">帰省のときに確かめる：{e(spec["check"])}</p>{btn(p, "公式サイトで料金を見る" if p["store"] in ("a8", "moshimo") else STORE[p["store"]].replace("見る", "価格を見る"))}</div></div>')


def checklist_block(name):
    """確認表（_data/checklists/NAME.json → 表の HTML。動きは _parts/checklist_engine.js）"""
    c = json.loads((ROOT / "_data" / "checklists" / f"{name}.json").read_text())
    qs = ""
    for i, q in enumerate(c["questions"], 1):
        hint = f'<p class="tvc-hint">{e(q["hint"])}</p>' if q.get("hint") else ""
        if q["type"] == "text":
            ctl = f'<input type="text" name="{q["id"]}" maxlength="60" placeholder="{e(q.get("placeholder", ""))}" autocomplete="off">'
        else:
            tp = "checkbox" if q["type"] == "check" else "radio"
            ctl = "".join(f'<label><input type="{tp}" name="{q["id"]}" value="{e(v)}">{e(lb)}</label>' for v, lb in q["options"])
        qs += f'<fieldset><legend><b>{i}</b>{e(q["q"])}</legend>{hint}{ctl}</fieldset>\n'
    goods = {}
    for r in c["directions"]:
        for g in r.get("go", []):
            if g.startswith("#"):
                continue
            p = PROD[g]   # 無い ID ならビルドを止める（夜間作業の書き間違いを公開しない）
            goods[g] = {"name": re.sub(r"（.*?）$", "", p["name"]), "url": p["url"], "pr": True}
    c["goods"] = goods
    cfg = json.dumps({k: c[k] for k in ("name", "title", "questions", "directions", "todo", "empty_direction", "goods")}, ensure_ascii=False).replace("</", "<\\/")
    return f"""<section id="{c['anchor']}" class="tvc" data-checklist="{c['name']}">
<div class="tvc-head"><span class="label">帰省中に使う確認表</span><h2>{e(c['heading'])}</h2><p>{e(c['lead'])}回答はこの端末の中にだけ残り、運営者には届きません。</p></div>
<form class="tvc-form" onsubmit="return false">
{qs}</form>
<div class="tvc-out" aria-live="polite"><h3>考えられる方向</h3><ul class="tvc-dir"></ul><h3>まだ確かめていないこと</h3><ul class="tvc-todo"></ul>
<p class="tvc-note">{e(c['note'])}</p>
<div class="tvc-btns"><button type="button" class="btn" data-act="copy">まとめをコピー</button><button type="button" class="btn" data-act="line">LINEで家族に送る</button><button type="button" class="btn tvc-sub" data-act="print">印刷する</button><button type="button" class="tvc-reset" data-act="reset">最初からやり直す</button></div>
<p class="tvc-msg"></p></div>
<script type="application/json">{cfg}</script>
</section>"""


def render_body(body):
    if "<!--checklist:" in body:   # 確認表は共通の動きを1回だけ入れる
        body = re.sub(r"<!--checklist:([a-z0-9_]+)-->", lambda m: checklist_block(m.group(1)), body)
        body += "\n<script>" + (ROOT / "_parts" / "checklist_engine.js").read_text() + "</script>"
    body = re.sub(r"<!--part:([a-z0-9_]+)-->", lambda m: (ROOT / "_parts" / f"{m.group(1)}.html").read_text(), body)   # 確認表など手作りの部品
    body = re.sub(r"<!--products:([^>]*?)-->", lambda m: products_block(m.group(1).split(",")), body)
    body = re.sub(r"<!--compare (\{.*?\}) -->", lambda m: compare_block(json.loads(m.group(1))), body, flags=re.S)
    body = re.sub(r"<!--pick (\{.*?\}) -->", lambda m: pick_block(json.loads(m.group(1))), body, flags=re.S)
    # 素の表は横スクロール枠に入れる（スマホで崩れないように）
    body = re.sub(r"(?s)(?<!<div class=\"matrix\">)(?<!cmp\">)<table(?: class=\"cmp\")?>(.*?)</table>",
                  lambda m: f'<div class="scroll"><table>{m.group(1)}</table></div>', body)
    return body


def layout(name, title, desc, main, canonical=None):
    nav = "".join(f'<a href="products.html#cat-{k}">{v}</a>' for k, v in CATS.items())
    foot = "".join(f'<a href="{w["page"]}.html">{w["q"].strip("「」")}</a>' for w in WORRIES)
    url = BASE + (canonical if canonical is not None else name)   # Cloudflare Pages は .html なしの住所が正（.html は 308 で転送される）
    return f"""<!doctype html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{url}">
<meta name="google-site-verification" content="TYxn7cLTBYkx8TDolJTxqknTQWETa7dTB6_sNdVpRcA">
<script async src="https://www.googletagmanager.com/gtag/js?id={GA_ID}"></script>
<script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments);}}gtag('js',new Date());gtag('config','{GA_ID}');</script>
<script>document.addEventListener('click',function(e){{var a=e.target.closest&&e.target.closest('a[rel~=sponsored],.banner a,.pick-ban a');if(a&&window.gtag)gtag('event','aff_click',{{link_domain:a.hostname}});}});</script>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Noto+Sans+JP:wght@400;500;700&amp;family=Zen+Old+Mincho:wght@600;700&amp;display=swap" rel="stylesheet">
<link rel="stylesheet" href="assets/site.css">
</head>
<body>
<div class="topbar"><div class="wrap"><span>離れて暮らす親の暮らし用品を、比べて選ぶ</span><span>価格・条件は確認日つきで掲載</span></div></div>
<header class="site-head">
<div class="wrap head-row">
<a class="logo" href="index.html"><b>{SITE}</b><small>帰省で気づいた“気がかり”から選ぶ</small></a>
<form class="search" action="products.html" method="get" role="search"><label class="sr" for="q">サイト内の商品を探す</label><input id="q" name="q" type="search" placeholder="商品名・カテゴリで探す（例：毛布、防災、拡大鏡）"><button type="submit">検索</button></form>
<nav class="head-links" aria-label="サイト案内"><a href="index.html#worry">気がかりから探す</a><a href="standard.html">紹介基準</a><a href="products.html">全商品</a></nav>
</div>
<nav class="catnav" aria-label="カテゴリ"><div class="wrap">{nav}</div></nav>
</header>
{main}
<footer class="site-foot"><div class="wrap">
<b>{SITE}</b>
<nav aria-label="気がかり">{foot}<a href="products.html">全商品</a><a href="standard.html">紹介基準</a><a href="about.html">このサイトについて</a><a href="contact.html">お問い合わせ</a><a href="privacy.html">プライバシーポリシー</a></nav>
<span>当サイトには広告・アフィリエイトリンク（PR）が含まれます。リンク先で購入されると運営者に報酬が支払われることがあります。価格・在庫・条件はリンク先でご確認ください。</span>
<span>Amazonのアソシエイトとして、{SITE}は適格販売により収入を得ています。</span>
<span>運営方針：効能効果をうたわず、選び方と確認手順を中心に掲載します。情報は掲載時点のもので、変更される場合があります。</span>
</div></footer>
</body>
</html>
"""


def thumb_of(page):
    t = page.get("thumb")
    if t and PROD[t].get("img"):
        return img(PROD[t])
    return '<div class="ph">紹介<br>基準</div>'


def content_page(page, pages):
    kind = {"worry": "気がかりから探す", "info": "このサイトについて", "guide": "道具の種類を比べる"}.get(page["kind"], "読みもの")
    n = len(set(re.findall(r'"id":"([^"]+)"', page["body"])) | {i for m in re.findall(r"<!--products:([^>]*?)-->", page["body"]) for i in m.split(",")})
    info = (f'<b>このページについて</b><br>{"紹介している商品：" + str(n) + "点<br>" if n else ""}'
            '価格は確認日つきで掲載し、それ以外はリンク先で確認する形です<br>広告リンクを含みます（詳しくはページ下部）')
    if page["kind"] == "info":
        info = '<b>運営</b><br>親の暮らし見守りガイド（個人で運営しています）<br><a href="contact.html">お問い合わせフォーム</a>' 
    others = [w for w in WORRIES if w["page"] != page["name"]]
    rel_w = "".join(f'<a href="{w["page"]}.html">{img(PROD[w["pics"][0]]) if w["pics"] else "<div class=ph>" + w.get("ph", "") + "</div>"}<span>{e(w["q"])}</span></a>' for w in others[:4])
    guides = sorted(n for n, p in pages.items() if p["kind"] == "guide")
    rel_r = "".join(f'<a href="{r}.html">{thumb_of(pages[r])}<span>{e(pages[r]["h1"])}</span></a>' for r in guides + READS if r != page["name"])
    main = f"""<div class="wrap crumbs"><a href="index.html">トップ</a><span>›</span><span>{kind}</span><span>›</span><span>{e(page["h1"])}</span></div>
<div class="wrap"><div class="page-head"><div class="txt"><span class="kicker">{kind}</span><h1>{e(page["h1"])}</h1><p>{page["lead"]}</p></div><div class="info">{info}</div></div></div>
<main class="wrap"><div class="body">
{render_body(page["body"])}
</div>
<div class="related"><div><h2>ほかの気がかり</h2>{rel_w}</div><div><h2>読みもの</h2>{rel_r}</div></div>
</main>"""
    return layout(page["name"], f'{page["title"]}｜{SITE}', page["description"], main)


def yt_section():
    """トップ下部：姉妹チャンネル（YouTube）のサムネ付きリンク。動画は _data/youtube.json（公開済みのものだけ載せる）"""
    f = ROOT / "_data" / "youtube.json"
    if not f.exists():
        return ""
    y = json.loads(f.read_text())
    cards = "".join(
        f'<a class="ytcard" href="https://www.youtube.com/watch?v={e(v["id"])}" target="_blank" rel="noopener">'
        f'<span class="ytthumb"><img src="https://i.ytimg.com/vi/{e(v["id"])}/mqdefault.jpg" alt="" width="320" height="180" loading="lazy"><span class="ytplay" aria-hidden="true"></span>'
        f'<span class="ytmin">{v["min"]}分</span></span><span class="yttitle">{e(v["title"])}</span></a>'
        for v in y["videos"])
    return (f'<section class="wrap section yt" id="youtube"><div class="sec-head"><h2>YouTube「{e(y["name"])}」</h2><span>姉妹チャンネル</span></div>'
            f'<p class="yt-lead">{e(y["lead"])}</p><div class="ytgrid">{cards}</div>'
            f'<a class="btn yt-btn" href="{e(y["url"])}" target="_blank" rel="noopener">チャンネルを見る（YouTube）</a></section>')


def guides_section(pages):
    """道具の種類を比べる記事（kind "guide"）の一覧。1本もなければ出さない（2026-12-27〜）"""
    gs = [p for p in pages.values() if p["kind"] == "guide"]
    if not gs:
        return ""
    items = "".join(f'<a href="{p["name"]}.html">{thumb_of(p)}<div><b>{e(p["h1"])}</b><small>{e(p["description"][:46])}…</small></div></a>' for p in sorted(gs, key=lambda p: p["name"]))
    return f'<section class="wrap section" id="guides"><div class="sec-head"><h2>道具の種類を比べる</h2><span>方式や形の違いから、親の家に合うものを</span></div><div class="reads guides">{items}</div></section>'


def index_page(pages):
    hero_ids = ["B0FHVYQR8H", "B0CPY9WBDV", "B0D8HJTJPP", "B0FPWVQ4LB"]
    hero = "".join(img(PROD[i]) for i in hero_ids)
    side = "".join(
        f'<a href="{n}.html">{img(PROD[t])}<div><span class="kicker">特集</span><b>{e(pages[n]["h1"])}</b><small>{e(sub)}</small></div></a>'
        for n, t, sub in [("bousai", "B0F59PMG26", "非常食・水・トイレ・電源"), ("checklist", "B0079T453S", "帰省のときに見る26品")])
    worries = ""
    for w in WORRIES:
        pics = "".join(img(PROD[i]) for i in w["pics"])
        if pics:
            mid = f'<div class="pics">{pics}</div>'
        elif w.get("banner"):
            mid = banner(PROD[w["banner"]])
        else:
            mid = f'<p class="sum" style="margin:0">{e(w["sum"])}</p>'
        if w.get("banner") and not pics:  # バナーは中にリンクを持つので、枠全体はリンクにしない
            worries += f'<div class="worry"><a class="q" href="{w["page"]}.html" style="color:inherit;text-decoration:none">{e(w["q"])}</a>{mid}<a class="go" href="{w["page"]}.html">{e(w["go"])} →</a></div>'
        else:
            worries += f'<a class="worry" href="{w["page"]}.html"><span class="q">{e(w["q"])}</span>{mid}<span class="go">{e(w["go"])} →</span></a>'
    rank = "".join(
        f'<a href="{e(PROD[i]["url"])}" {REL}><span class="no">{n}</span>{img(PROD[i])}<b>{e(PROD[i]["name"])}</b><small>{e(PROD[i]["reason"])}</small><span class="to">{STORE[PROD[i]["store"]]}</span></a>'
        for n, i in enumerate(TOP_RANK, 1))
    cats = ""
    for k, v in CATS.items():
        ps = [p for p in DATA["products"] if p["cat"] == k]
        rep = next((p for p in ps if p.get("img")), None)
        th = img(rep) if rep else '<div class="thumb mincho" style="background:#f2e6d6;color:#a85f3f;font-weight:700;font-size:11px;text-align:center;line-height:1.3">見守り<br>訪問</div>'
        cats += f'<a href="products.html#cat-{k}">{th}<span>{v}<small>{len(ps)}点</small></span></a>'
    reads = "".join(f'<a href="{r}.html">{thumb_of(pages[r]) if pages[r].get("thumb") else "<div class=ph>紹介<br>基準</div>"}<div><b>{e(pages[r]["h1"])}</b><small>{e(pages[r]["description"][:46])}…</small></div></a>' for r in READS)
    main = f"""<main>
<section class="wrap feature">
<a class="hero" href="samui.html"><div class="txt"><span class="kicker">特集　年末年始の帰省前に</span><span class="ttl">実家の冬支度、<br>足元と寝床から。</span><span>部屋全体を暖める前に、親が長くいる場所を確かめる。電気を使うもの・使わないものを並べて比べました。</span><span class="btn">4商品を比較する</span></div><div class="pics">{hero}</div></a>
<div class="sidefeat">{side}</div>
</section>
<section class="wrap section" id="worry"><div class="sec-head"><h2>気がかりから探す</h2><span>帰省のとき、こんなことに気づいたら</span></div><div class="worries">{worries}</div></section>
{guides_section(pages)}
<section class="wrap section"><div class="sec-head"><h2>この冬の定番</h2><span>編集部が紹介基準で選んだ5点</span></div><div class="rank">{rank}</div></section>
<section class="wrap section"><div class="sec-head"><h2>カテゴリから探す</h2><span>全{len(PROD)}点</span></div><div class="cats">{cats}</div></section>
<section class="wrap section"><div class="two"><div class="main reads"><div class="sec-head"><h2>読みもの</h2></div>{reads}</div>
<aside class="criteria"><h2>このサイトが載せる基準</h2><p>次の5つを公式情報で確かめられた商品だけを載せています。</p><ol><li>向く家庭・向かない家庭</li><li>送料や月額を含めた総額</li><li>やめ方（返品・解約）</li><li>確認日と公式の出典</li><li>広告であることの表示</li></ol><a href="standard.html">紹介基準と、家族で決める1枚 →</a></aside></div></section>
{yt_section()}
</main>"""
    return layout("index", f"{SITE}｜帰省で気づいた気がかりから選ぶ、親の暮らし用品", "離れて暮らす親の家で気づいた「寒い」「段差」「字が読みにくい」などの気がかりから、暮らしの道具・見守り・介護用品・防災用品を比べて選べるガイドです。", main, canonical="")


def products_page():
    secs = ""
    for k, v in CATS.items():
        ps = [p for p in DATA["products"] if p["cat"] == k]
        g = "".join(card(p) for p in ps if p.get("img"))
        nimg = [p for p in ps if not p.get("img")]
        if k == "service":   # サービスはジャンルごとに見出しを分ける
            t = ""
            for sk, sv in DATA.get("service_subs", []):
                sp = [p for p in nimg if p.get("sub") == sk]
                if sp:
                    t += f'<h3 class="sub-head" data-cat="{k}">{sv}<small>{len(sp)}件</small></h3>' + tgrid(tcard(p, detailed=False) for p in sp)
            rest = [p for p in nimg if p.get("sub") not in dict(DATA.get("service_subs", []))]
            t += tgrid(tcard(p, detailed=False) for p in rest)
        else:
            t = tgrid(tcard(p, detailed=False) for p in nimg)
        secs += f'<section class="cat-sec section" id="cat-{k}" data-cat="{k}" style="padding-top:40px"><div class="sec-head"><h2>{v}</h2><span>{len(ps)}点</span></div>{"<div class=grid>" + g + "</div>" if g else ""}{t}</section>'
    btns = '<button type="button" data-f="all" aria-pressed="true">すべて</button>' + "".join(f'<button type="button" data-f="{k}" aria-pressed="false">{v}</button>' for k, v in CATS.items())
    main = f"""<div class="wrap crumbs"><a href="index.html">トップ</a><span>›</span><span>全商品</span></div>
<div class="wrap"><div class="page-head"><div class="txt"><span class="kicker">全商品</span><h1>紹介している商品の一覧</h1><p>どの記事で紹介した商品も、ここにまとめています。なぜその商品なのかは、各「気がかり」のページで比べています。</p></div></div>
<div class="filters" role="group" aria-label="カテゴリで絞り込む">{btns}</div><p class="hit" id="hit" aria-live="polite"></p></div>
<main class="wrap">{secs}</main>
<script>
(function(){{
var items=[].slice.call(document.querySelectorAll('.pcard,.tcard')),secs=[].slice.call(document.querySelectorAll('.cat-sec')),hit=document.getElementById('hit');
function apply(cat,q){{var n=0;items.forEach(function(c){{var ok=(cat==='all'||c.dataset.cat===cat)&&(!q||c.dataset.text.indexOf(q)>=0);c.style.display=ok?'':'none';if(ok)n++;}});
secs.forEach(function(s){{var v=[].some.call(s.querySelectorAll('.pcard,.tcard'),function(c){{return c.style.display!=='none';}});s.style.display=v?'':'none';}});
[].forEach.call(document.querySelectorAll('.sub-head'),function(h){{var g=h.nextElementSibling;var v=g&&[].some.call(g.querySelectorAll('.tcard'),function(c){{return c.style.display!=='none';}});h.style.display=v?'':'none';g&&(g.style.display=v?'':'none');}});
hit.textContent=q?('「'+q+'」に合う商品：'+n+'点'):'';}}
var q=new URLSearchParams(location.search).get('q')||'';if(q){{document.getElementById('q').value=q;}}
document.querySelectorAll('[data-f]').forEach(function(b){{b.addEventListener('click',function(){{document.querySelectorAll('[data-f]').forEach(function(x){{x.setAttribute('aria-pressed',x===b?'true':'false');}});apply(b.dataset.f,q);}});}});
apply('all',q);
}})();
</script>"""
    return layout("products", f"紹介している商品の一覧｜{SITE}", "親の暮らし見守りガイドで紹介している、見守り・介護用品・暮らしの道具・贈り物・防災用品・サービスの一覧です。", main)


def main():
    pages = load_pages()
    out = {"index.html": index_page(pages), "products.html": products_page()}
    for n, p in pages.items():
        out[f"{n}.html"] = content_page(p, pages)
    for f, s in out.items():
        (ROOT / f).write_text(s)
    urls = [""] + [f[:-5] for f in sorted(out) if f != "index.html"]   # .html なし（Cloudflare Pages の正の住所）
    (ROOT / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                                      + "".join(f"<url><loc>{BASE}{u}</loc></url>\n" for u in urls) + "</urlset>\n")
    # 画像のない商品カード・空の枠が出ていないかの簡易確認
    for f, s in out.items():
        assert "noimg" not in s, f
    print("built:", ", ".join(sorted(out)))


if __name__ == "__main__":
    main()
