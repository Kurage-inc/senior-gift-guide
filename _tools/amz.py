"""Amazon の検索結果から ASIN と商品名を拾う（1日に数回まで）。

使い方: python3 _tools/amz.py "検索語"
- 1日の上限は MAX 回。bot 確認の画面が返ったら、その日はもう使わない（通り抜けようとしない）。
- 回数と止まった日は sgg-nightly/state.json に残す。
"""
import gzip
import html
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

STATE = Path("/Volumes/HDPH-UT/ClaudeWork/home/sgg-nightly/state.json")
MAX = 4
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"


def main(q):
    st = json.loads(STATE.read_text()) if STATE.exists() else {}
    today = date.today().isoformat()
    a = st.setdefault("amazon", {})
    if a.get("date") != today:
        a.update(date=today, count=0, blocked=False)
    if a["blocked"]:
        print("今日は Amazon が bot 確認を返したので使えません。WebSearch（amazon.co.jp に絞る）で探すか、明日に回してください。"); return
    if a["count"] >= MAX:
        print(f"今日の上限（{MAX}回）に達しました。明日に回してください。"); return
    if a.get("last") and time.time() - a["last"] < 20:
        time.sleep(20)
    a["count"] += 1; a["last"] = time.time()
    req = urllib.request.Request("https://www.amazon.co.jp/s?k=" + urllib.parse.quote(q),
                                 headers={"User-Agent": UA, "Accept-Language": "ja-JP", "Accept-Encoding": "gzip"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            raw = r.read()
            s = (gzip.decompress(raw) if r.headers.get("Content-Encoding") == "gzip" else raw).decode("utf-8", "ignore")
    except Exception as e:  # noqa: BLE001
        print("取得失敗:", e); STATE.write_text(json.dumps(st, ensure_ascii=False, indent=1)); return
    blocks = re.split(r'data-component-type="s-search-result"', s)[1:]
    if not blocks or "bm-verify" in s or "captcha" in s.lower():
        a["blocked"] = True
        STATE.write_text(json.dumps(st, ensure_ascii=False, indent=1))
        print("Amazon が bot 確認を返しました。今日はここまで（明日に引き継ぐ）。"); return
    STATE.write_text(json.dumps(st, ensure_ascii=False, indent=1))
    seen = []
    for blk in blocks:
        m = re.search(r'data-asin="(B[0-9A-Z]{9})"', blk) or re.search(r"/dp/(B[0-9A-Z]{9})", blk)
        t = re.search(r'<h2[^>]*aria-label="([^"]+)"', blk) or re.search(r"<h2[^>]*>.*?<span[^>]*>(.*?)</span>", blk, re.S)
        if m and m.group(1) not in seen:
            seen.append(m.group(1))
            print(m.group(1), html.unescape(re.sub("<[^>]+>", "", t.group(1)))[:100] if t else "")
        if len(seen) >= 12:
            break
    print(f"（今日 {a['count']}/{MAX} 回目）")


if __name__ == "__main__":
    main(" ".join(sys.argv[1:]))
