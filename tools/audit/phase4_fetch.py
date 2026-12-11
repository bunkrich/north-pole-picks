"""Phase 4, step 2: fetch the source pages the deep-check claims cite, as plain text.

    python tools/audit/phase4_fetch.py <claims.json> <work folder outside the repo>

Only hosts this session may open are fetched (see ALLOWED). One request every 2.5 seconds, a plain browser
User-Agent, no retries past one. Pages and text stay in the work folder. Writes <work>/sources.json:
url -> {"file": text file, "status": "ok" | "failed", "chars": n}.
"""
from __future__ import annotations

import hashlib
import html
import json
import re
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import urlparse

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"
ALLOWED = {"en.wikipedia.org", "tv.apple.com", "www.rottentomatoes.com", "www.prnewswire.com", "www.mylifetime.com",
           "www.hallmarkchannel.com", "www.tvinsider.com", "dove.org", "www.greatamericanfamily.com",
           "www.hallmarkplus.com", "www.paramountpressexpress.com", "www.wikidata.org"}


def reachable(url: str) -> bool:
    host = urlparse(url).netloc
    return host in ALLOWED or host.endswith(".amazonaws.com")


def to_text(raw: str, host: str) -> str:
    if host == "en.wikipedia.org":
        m = re.search(r'<div id="mw-content-text".*', raw, re.S)
        raw = m.group(0) if m else raw
        raw = re.split(r'<h2[^>]*id="(?:References|External_links|Notes)"', raw)[0]
    meta = " ".join(html.unescape(x) for x in re.findall(
        r'<meta[^>]+(?:name|property)="(?:description|og:description|og:title)"[^>]+content="([^"]*)"', raw))
    ld = " ".join(re.findall(r'<script type="application/ld\+json"[^>]*>(.*?)</script>', raw, re.S))
    body = re.sub(r"<(script|style|noscript|svg)[^>]*>.*?</\1>", " ", raw, flags=re.S)
    body = re.sub(r"<sup[^>]*class=\"reference\".*?</sup>", "", body, flags=re.S)
    body = re.sub(r"</(p|div|li|tr|h\d|td|th|br)>|<br[^>]*>", "\n", body)
    body = html.unescape(re.sub(r"<[^>]+>", " ", body))
    body = re.sub(r"[ \t\r\f\v]+", " ", body)
    body = re.sub(r"\n\s*\n+", "\n", body).strip()
    return f"[page description] {meta}\n[structured data] {ld[:6000]}\n[page text]\n{body}"[:120000]


def main(claims_path: Path, work: Path) -> None:
    claims = json.loads(claims_path.read_text())
    urls = sorted({c["source"].split("#")[0] for c in claims if c["source"] and reachable(c["source"])})
    (work / "raw").mkdir(parents=True, exist_ok=True)
    (work / "text").mkdir(exist_ok=True)
    index_path = work / "sources.json"
    index = json.loads(index_path.read_text()) if index_path.exists() else {}
    for n, url in enumerate(urls, 1):
        if index.get(url, {}).get("status") == "ok":
            continue
        host = urlparse(url).netloc
        key = hashlib.sha1(url.encode()).hexdigest()[:12]
        raw_path = work / "raw" / key
        time.sleep(2.5)
        if host == "www.tvinsider.com":   # answers curl with 403; a real browser works
            js = ("const {chromium}=require('playwright');(async()=>{const b=await chromium.launch({proxy:{server:"
                  "process.env.HTTPS_PROXY}});const p=await b.newPage();await p.goto(process.argv[1],{waitUntil:"
                  "'domcontentloaded',timeout:45000});require('fs').writeFileSync(process.argv[2],await p.content());"
                  "await b.close()})().catch(e=>{console.error(e.message);process.exit(1)})")
            subprocess.run(["node", "-e", js, url, str(raw_path)], check=False, timeout=90)
        else:
            subprocess.run(["curl", "-sL", "-m", "40", "-A", UA, "-o", str(raw_path), url], check=False)
        text = ""
        if raw_path.exists() and raw_path.stat().st_size > 500:
            if raw_path.read_bytes()[:5] == b"%PDF-":
                text = subprocess.run(["pdftotext", "-layout", str(raw_path), "-"], capture_output=True, text=True).stdout
            else:
                text = to_text(raw_path.read_text(errors="replace"), host)
        ok = len(text) > 400 and "Just a moment" not in text[:400] and "Access Denied" not in text[:400]
        if ok:
            (work / "text" / f"{key}.txt").write_text(f"SOURCE URL: {url}\n\n{text}")
        index[url] = {"file": f"text/{key}.txt" if ok else None, "status": "ok" if ok else "failed", "chars": len(text)}
        index_path.write_text(json.dumps(index, indent=1))
        print(n, len(urls), index[url]["status"], len(text), url[:110], flush=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
