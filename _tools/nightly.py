"""親の暮らし見守りガイド：夜間の自動作業（launchd から毎晩1回）。

流れ:
 1. 作業ツリーがきれいか確かめる（手作業の途中なら何もしない）
 2. claude -p に NIGHTLY.md の指示で商品・記事を足してもらう（触れるのは _data と _content だけ）
 3. 触ってはいけないファイルが変わっていたら全部元に戻す
 4. build.py → 手元のページを実測（画像切れ・名前不一致・空枠・スマホの横はみ出し）→ だめなら元に戻す
 5. commit / push（GitHub に保存）→ _tools/deploy.py で Cloudflare Pages に公開 → 反映を待って公開ページを実測
 6. 記録は sgg-nightly/log.md。メールは失敗・要確認のときだけ。Claude の利用上限なら何もせず次の夜へ。

使い方: python3 _tools/nightly.py [--dry]   （--dry は claude を呼ばずに確認だけ）
"""
import json
import os
import re
import smtplib
import subprocess
import sys
import time
import urllib.request
from datetime import date, datetime
from email.message import EmailMessage
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORK = Path("/Volumes/HDPH-UT/ClaudeWork/home/sgg-nightly")
STATE, LOG, TONIGHT = WORK / "state.json", WORK / "log.md", WORK / "tonight.json"
CLAUDE = Path.home() / ".local/bin/claude"
PYBIN = Path.home() / ".pyenv/versions/3.10.12/bin"
NODE = "/opt/homebrew/bin/node"
BASE = "https://oya-mimamori.pages.dev/"   # 2026-12-27 Cloudflare Pages へ移行（旧: kurage-inc.github.io/senior-gift-guide/）
ENV = Path("/Volumes/HDPH-UT/ClaudeWork/Desktop/For Claude/株価分析/毎月分配型/.env")   # Gmail の送信設定（中身は表示しない）
ALLOWED = re.compile(r"^(_data/products\.json|_data/worries\.json|_content/[a-z0-9_-]+\.html|_data/checklists/[a-z0-9_]+\.json)$")   # 確認表は 2026-12-27〜
LIMIT_RE = re.compile(r"usage limit|limit reached|rate limit|hit your .*limit|5-hour limit|weekly limit|resets \d", re.I)
ARTICLE_GAP = 3   # 記事は前の記事から3日以上あける（週2〜3本）


def log(msg):
    WORK.mkdir(parents=True, exist_ok=True)
    line = f"- {datetime.now():%Y-%m-%d %H:%M} {msg}"
    print(line)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(line + "\n")


def env(k):
    if not ENV.exists():
        return ""
    for line in ENV.read_text(encoding="utf-8").splitlines():
        a, _, b = line.partition("=")
        if a.strip() == k:
            return b.strip().strip('"').strip("'")
    return ""


def mail(subject, body):
    user, pw = env("GMAIL_ADDRESS"), env("GMAIL_APP_PASSWORD").replace(" ", "")
    if not user or not pw:
        log("メールの設定が無いので送れません"); return
    m = EmailMessage(); m["Subject"], m["From"], m["To"] = subject, user, env("MAIL_TO") or user; m.set_content(body)
    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30) as s:
            s.ehlo(); s.esmtp_features["auth"] = "LOGIN"; s.login(user, pw); s.send_message(m)
    except Exception as e:  # noqa: BLE001
        log(f"メール送信に失敗: {e}")


def sh(*cmd, check=True, timeout=600):
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=timeout)
    if check and r.returncode != 0:
        raise RuntimeError(f"{' '.join(cmd[:3])} が失敗: {(r.stderr or r.stdout).strip()[-400:]}")
    return r.stdout


def changed():
    out = sh("git", "status", "--porcelain", "-uall")
    return [ln[3:].strip().strip('"') for ln in out.splitlines() if ln.strip()]


def revert():
    sh("git", "checkout", "--", ".", check=False)
    sh("git", "clean", "-fdq", "--", "_data", "_content", "*.html", "sitemap.xml", check=False)


def pages():
    return sorted(p.stem for p in ROOT.glob("*.html"))


def measure(base, names):
    out = sh(NODE, str(ROOT / "_tools/check.js"), base, *names, timeout=900)
    res = json.loads(out.strip().splitlines()[-1])
    bad = []
    for n, r in res.items():
        for w, m in r.items():
            if "error" in m:
                bad.append(f"{n}({w}): 開けない {m['error'][:80]}")
            elif (br := [b for b in m["broken"] if not re.match(r"file://[^/]+\.[a-z]+/", b)]) or m["mism"] or m["empty"] or m["hscroll"]:   # 「//」始まりの広告画像（もしも）は手元の file:// では読めないだけなので数えない
                bad.append(f"{n}({w}): 画像切れ{len(br)} 名前不一致{m['mism']} 空枠{m['empty']} 横はみ出し{m['hscroll']}")
    return bad


def page_status(names):
    """ページごとの紹介商品の数（今夜どこに足すかの手がかり）"""
    prods = json.loads((ROOT / "_data/products.json").read_text())["products"]
    lines = []
    for n in names:
        f = ROOT / "_content" / f"{n}.html"
        if not f.exists():
            continue
        body = f.read_text()
        ids = set(re.findall(r'"id":"([^"]+)"', body))
        ids |= {i for m in re.findall(r"<!--products:([^>]*?)-->", body) for i in m.split(",")}
        for x in re.findall(r'"ids":\[([^\]]*)\]', body):
            ids |= set(re.findall(r'"([^"]+)"', x))
        lines.append(f"- {n}: 紹介 {len([i for i in ids if i])} 点")
    lines.append(f"- 商品は全部で {len(prods)} 点")
    return "\n".join(lines)


def checkup():
    """リンク切れ・Amazon 画像の消失・今夜照合する商品（機械で調べる分）"""
    try:
        return sh(str(PYBIN / "python3"), "_tools/linkcheck.py", "--n", "2", timeout=600).strip()
    except Exception as ex:  # noqa: BLE001
        return json.dumps({"error": f"点検の材料を作れなかった: {str(ex)[:200]}"}, ensure_ascii=False)


def run_claude(article_ok, st):
    rules = (WORK / "NIGHTLY.md").read_text(encoding="utf-8")
    today = date.today()
    ctx = (f"\n\n## 今夜の状況（{today:%Y年%-m月%-d日}）\n"
           + ("- 今夜は記事を書いてよい（1本まで。商品追加だけでもよい）\n" if article_ok else f"- 今夜は記事を書かない（前の記事 {st.get('last_article')} から {ARTICLE_GAP} 日あける）。商品の追加だけ\n")
           + f"- Amazon 検索（amz.py）: {'今日はもう使えない' if st.get('amazon', {}).get('date') == today.isoformat() and st['amazon'].get('blocked') else '使える'}\n"
           + f"- 前の夜からの引き継ぎ: {st.get('next') or 'なし'}\n"
           + "- ページごとの紹介商品の数:\n" + page_status(pages())
           + "\n\n## 今夜の点検の材料（_tools/linkcheck.py の結果。2026-12-27〜）\n```json\n" + checkup() + "\n```")
    allow = ["Read", "Edit", "Write", "Glob", "Grep", "WebSearch", "WebFetch",
             "Bash(python3 _tools/amz.py:*)", "Bash(python3 _tools/imgcheck.py:*)"]
    deny = ["Bash(git push:*)", "Bash(git commit:*)", "Bash(git reset:*)", "Bash(git checkout:*)", "Bash(git rebase:*)",
            "Bash(rm:*)", "Bash(curl:*)", "Bash(wget:*)", "Bash(open:*)", "Agent", "WebFetch(domain:amazon.co.jp)",
            "WebFetch(domain:www.amazon.co.jp)", "WebFetch(domain:px.a8.net)"]
    cmd = [str(CLAUDE), "-p", "--output-format", "json", "--model", "opus", "--append-system-prompt", rules + ctx,
           "--allowedTools", ",".join(allow), "--disallowedTools", ",".join(deny), "--permission-mode", "acceptEdits", "--no-session-persistence",
           "--add-dir", str(WORK)]
    e = {k: v for k, v in os.environ.items() if k != "ANTHROPIC_API_KEY"}
    e["PATH"] = f"{PYBIN}:/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin"
    r = subprocess.run(cmd, input="今夜の作業を始めてください。終わったら tonight.json を書いてください。",
                       capture_output=True, text=True, cwd=ROOT, env=e, timeout=5400)
    out = (r.stdout or "") + (r.stderr or "")
    try:
        j = json.loads(r.stdout)
        msg = str(j.get("result", ""))
        is_err = j.get("is_error") or r.returncode != 0
    except Exception:  # noqa: BLE001
        msg, is_err = out[-800:], True
    if is_err and LIMIT_RE.search(out):
        return "limit", msg
    if is_err:
        return "error", msg
    return "ok", msg


def wait_live(strings, timeout=900):
    if not strings:
        time.sleep(180); return True
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            ok = True
            for s in strings:
                hit = False
                for n in ["products"] + [p for p in pages() if p != "products"]:
                    if s in (ROOT / f"{n}.html").read_text():
                        req = urllib.request.Request(f"{BASE}{n}?v={int(time.time())}", headers={"User-Agent": "Mozilla/5.0 (sgg-nightly)"})   # Cloudflare は urllib の既定の名乗りを 403 で弾く
                        with urllib.request.urlopen(req, timeout=30) as r:   # .html なしが正（Python3.10 の urllib は 308 転送をたどれない）
                            hit = s in r.read().decode("utf-8", "ignore")
                        break
                ok = ok and hit
            if ok:
                return True
        except Exception:  # noqa: BLE001
            pass
        time.sleep(30)
    return False


def main(dry=False):
    WORK.mkdir(parents=True, exist_ok=True)
    st = json.loads(STATE.read_text()) if STATE.exists() else {}
    if changed():
        log("作業ツリーに手作業の変更が残っているので、今夜は何もしません: " + ", ".join(changed()[:5]))
        return
    sh("git", "pull", "--rebase", "-q", check=False)
    last = st.get("last_article")
    article_ok = not last or (date.today() - date.fromisoformat(last)).days >= ARTICLE_GAP
    if dry:
        gh = subprocess.run(["git", "push", "--dry-run", "origin", "HEAD"], cwd=ROOT, capture_output=True, timeout=120).returncode == 0
        print(page_status(pages())); print("記事:", article_ok); print("GitHub への push:", "できる" if gh else "できない"); print("手元の実測:", measure(ROOT.as_uri() + "/", pages()) or "問題なし"); return
    TONIGHT.unlink(missing_ok=True)
    try:
        status, msg = run_claude(article_ok, st)
    except subprocess.TimeoutExpired:
        status, msg = "error", "claude が時間切れ（90分）"
    if status == "limit":
        revert(); log("Claude の利用上限のため今夜は中止（次の夜にやり直し）"); return
    if status == "error":
        revert(); log(f"claude の作業が失敗: {msg[:300]}")
        mail("【見守りガイド】夜間作業が失敗", f"claude の作業が失敗したので、変更は元に戻しました。\n\n{msg[:1500]}"); return
    files = changed()
    if not files:
        tn0 = json.loads(TONIGHT.read_text()) if TONIGHT.exists() else {}
        log(f"変更なし: {msg[:200]}" + (f" ／ 点検: {tn0['checkup']}" if tn0.get("checkup") else "")); return
    bad_files = [f for f in files if not ALLOWED.match(f)]
    if bad_files:
        revert(); log("触ってはいけないファイルが変わったので元に戻した: " + ", ".join(bad_files))
        mail("【見守りガイド】夜間作業を取り消しました", "触ってはいけないファイルが変わっていたので、今夜の変更を全部元に戻しました。\n" + "\n".join(bad_files)); return
    tn = json.loads(TONIGHT.read_text()) if TONIGHT.exists() else {}
    try:
        sh(str(PYBIN / "python3"), "_tools/build.py")
        bad = measure(ROOT.as_uri() + "/", pages())
    except Exception as ex:  # noqa: BLE001
        bad = [str(ex)[:300]]
    if bad:
        revert(); log("手元の確認で問題が出たので元に戻した: " + " / ".join(bad[:5]))
        mail("【見守りガイド】夜間作業を取り消しました", "公開前の確認で問題が出たので、今夜の変更を元に戻しました。\n\n" + "\n".join(bad) + "\n\n" + tn.get("summary", "")); return
    cm = (tn.get("commit_message") or "商品の追加").strip().splitlines()[0][:80]
    sh("git", "add", "-A")
    sh("git", "commit", "-q", "-m", f"{cm}\n\n夜間の自動作業\n\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>")
    try:
        sh("git", "push", "-q", "origin", "HEAD", timeout=300)
    except Exception as ex:  # noqa: BLE001
        log(f"push に失敗（コミットは手元に残っている）: {ex}")
        mail("【見守りガイド】公開（push）に失敗", f"今夜の変更はコミット済みですが、GitHub への push に失敗しました。\n\n{ex}\n\n{tn.get('summary', '')}"); return
    try:   # 2026-12-27〜 公開先は Cloudflare Pages（GitHub は保存場所）
        sh(str(PYBIN / "python3"), "_tools/deploy.py", timeout=900)
    except Exception as ex:  # noqa: BLE001
        log(f"Cloudflare への公開に失敗（GitHub には保存済み）: {ex}")
        mail("【見守りガイド】公開（Cloudflare）に失敗", f"今夜の変更は GitHub に保存しましたが、Cloudflare Pages への公開に失敗しました。\n\n{ex}\n\n{tn.get('summary', '')}"); return
    st = json.loads(STATE.read_text()) if STATE.exists() else {}   # amz.py が夜のあいだに書いた分も含めて読み直す
    new_page = tn.get("new_page")
    if new_page and (ROOT / "_content" / f"{new_page}.html").exists():
        st["last_article"] = date.today().isoformat()
    st["next"] = tn.get("next", "")
    STATE.write_text(json.dumps(st, ensure_ascii=False, indent=1))
    live_ok = wait_live(tn.get("check_strings") or tn.get("added_products", [])[:2])
    bad = measure(BASE, pages()) if live_ok else ["公開ページへの反映を15分待っても確認できない"]
    head = sh("git", "rev-parse", "--short", "HEAD").strip()
    log(f"公開 {head}: {tn.get('summary', cm).replace(chr(10), ' ')}" + (f" ／ 点検: {tn['checkup']}" if tn.get("checkup") else "") + (f" ／ 公開後の確認で問題: {' / '.join(bad[:3])}" if bad else " ／ 公開ページ確認済み"))
    if bad:
        mail("【見守りガイド】公開後の確認で問題", f"{head} を公開しましたが、公開ページの確認で問題が出ました。\n\n" + "\n".join(bad) + "\n\n" + tn.get("summary", ""))


if __name__ == "__main__":
    main(dry="--dry" in sys.argv)
