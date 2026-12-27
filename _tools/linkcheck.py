"""夜間の点検（機械でできる分）: リンク切れと商品画像の消失を調べ、点検の対象を選ぶ。2026-12-27〜

- 本文（_content）の出典リンク（公式サイト・公的機関）を開いて、開けないものを一覧にする。
- Amazon 商品の画像（m.media-amazon.com の画像配信だけ。商品ページは開かない）が消えていないかを見る。消えていれば販売終了の疑い。
- アフィリエイトのリンク（px.a8.net・もしも・Amazon・楽天）は開かない（クリックとして数えられるため）。
- 仕様の照合の対象を、照合日が古い順に選ぶ（sgg-nightly/verify.json に {商品ID: "YYYY-MM-DD"} を記録）。

使い方: python3 _tools/linkcheck.py [--n 2]   → JSON を出力（nightly.py が今夜の状況として Claude に渡す）
"""
import json
import re
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORK = Path("/Volumes/HDPH-UT/ClaudeWork/home/sgg-nightly")
VERIFY = WORK / "verify.json"
SKIP = re.compile(r"(px\.a8\.net|a8\.net|moshimo\.com|amazon\.co\.jp|amzn\.|rakuten\.co\.jp|afl\.rakuten|youtube\.com|youtu\.be|googletagmanager|fonts\.g)")
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"


def fetch(url):
    for method in ("HEAD", "GET"):
        try:
            req = urllib.request.Request(url, method=method, headers={"User-Agent": UA, "Accept-Language": "ja"})
            with urllib.request.urlopen(req, timeout=25) as r:
                return r.status
        except urllib.error.HTTPError as e:
            if method == "HEAD" and e.code in (403, 405, 404, 400, 501):
                continue   # HEAD を断るサイトがあるので GET でもう一度
            return e.code
        except Exception as e:  # noqa: BLE001
            if method == "HEAD":
                continue
            return f"開けない（{type(e).__name__}）"
    return "開けない"


def source_links():
    out = {}
    for f in sorted((ROOT / "_content").glob("*.html")):
        for u in re.findall(r'href="(https?://[^"]+)"', f.read_text()):
            if not SKIP.search(u):
                out.setdefault(u, set()).add(f.stem)
    return out


def amazon_image(asin):
    try:
        with urllib.request.urlopen(f"https://m.media-amazon.com/images/P/{asin}.09.LZZZZZZZ.jpg", timeout=25) as r:
            return len(r.read()) > 1000
    except Exception:  # noqa: BLE001
        return None


def main(n=2):
    prods = json.loads((ROOT / "_data/products.json").read_text())["products"]
    links = source_links()
    with ThreadPoolExecutor(8) as ex:
        st = dict(zip(links, ex.map(fetch, links)))
        amz = [p["id"] for p in prods if p.get("store") == "amazon"]
        imgs = dict(zip(amz, ex.map(amazon_image, amz)))
    broken = [{"url": u, "status": s, "pages": sorted(links[u])} for u, s in st.items()
              if not (isinstance(s, int) and s < 400)]
    blocked = [b for b in broken if b["status"] in (401, 403, 429)]   # 機械の閲覧を断っているだけかもしれない
    broken = [b for b in broken if b not in blocked]
    gone = [a for a, ok in imgs.items() if ok is False]
    used = set()
    for f in (ROOT / "_content").glob("*.html"):
        s = f.read_text()
        used |= set(re.findall(r'"id":"([^"]+)"', s)) | {i for m in re.findall(r"<!--products:([^>]*?)-->", s) for i in m.split(",")}
        for x in re.findall(r'"ids":\[([^\]]*)\]', s):
            used |= set(re.findall(r'"([^"]+)"', x))
    ver = json.loads(VERIFY.read_text()) if VERIFY.exists() else {}
    cand = sorted((p for p in prods if p["id"] in used), key=lambda p: (ver.get(p["id"], "0000-00-00"), p["id"]))
    todo = [{"id": p["id"], "name": p["name"], "store": p["store"], "last": ver.get(p["id"]) or "記録なし",
             "pages": sorted(w for w in p.get("worries", []))} for p in cand[:n]]
    res = {"links_checked": len(links), "broken_links": broken, "blocked_links": blocked,
           "amazon_checked": len(amz), "amazon_image_gone": gone, "unused_products": sorted(p["id"] for p in prods if p["id"] not in used),
           "verify_tonight": todo}
    print(json.dumps(res, ensure_ascii=False, indent=1))
    return res


if __name__ == "__main__":
    n = int(sys.argv[sys.argv.index("--n") + 1]) if "--n" in sys.argv else 2
    main(n)
