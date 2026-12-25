# -*- coding: utf-8 -*-
"""抓取并归档 1982—2012 年会议资料汇编所引用的网页来源。

可在项目根目录或任意目录运行：
    python docs/reference/党代会与中央全会/资料底稿与来源归档/归档网页资料.py

输出文件均保存在本 `资料底稿与来源归档` 目录内：
    原始网页/<来源编号>_<篇名>.html   原始响应字节
    网页文本/<来源编号>_<篇名>.txt   规范化后的可见文本，供全文检索
    归档清单.json                     URL、抓取时间、SHA-256、字节数、抽取状态

没有稳定 URL 的来源（E1205A，《人民日报》报纸篇目）记录为 "no_url"，不发起抓取。
网络失败会按来源逐条记录，不会静默消失。原始网页是证据/缓存副本，引用时仍需
核对原网站与报告中的来源说明。
"""

from __future__ import annotations

import gzip
import hashlib
import html as htmllib
import json
import re
import sys
import time
import urllib.request
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from 会议底稿_1982_2012 import SOURCES  # noqa: E402

RAW = HERE / "原始网页"
TEXT = HERE / "网页文本"
MANIFEST = HERE / "归档清单.json"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) historical-research-archive/1.0"
INVALID_FILENAME_RE = re.compile(r'[\\/:*?"<>|]')


def source_stem(sid: str, src: dict) -> str:
    """统一命名的文件主名：来源编号_篇名。"""
    title = INVALID_FILENAME_RE.sub("_", src["title"])
    title = re.sub(r"\s+", "", title).replace("——", "-")
    if len(title) > 48:
        title = title[:48]
    title = title.rstrip("._-") or "未命名"
    return f"{sid}_{title}"


class VisibleText(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.skip = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() in {"script", "style", "noscript"}:
            self.skip += 1
        elif tag.lower() in {"p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4", "td"} and not self.skip:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in {"script", "style", "noscript"} and self.skip:
            self.skip -= 1

    def handle_data(self, data: str) -> None:
        if not self.skip:
            self.parts.append(data)


def decode_bytes(body: bytes) -> str:
    """Decode official pages that use UTF-8, GBK/GB18030 or mixed legacy encodings."""
    for enc in ("utf-8-sig", "gb18030"):
        try:
            text = body.decode(enc)
            if any(word in text for word in ("中国共产党", "全会", "代表大会", "人民日报")):
                return text
        except UnicodeDecodeError:
            continue
    return body.decode("utf-8", errors="replace")


def to_text(raw_html: str) -> str:
    parser = VisibleText()
    parser.feed(raw_html)
    text = htmllib.unescape("".join(parser.parts)).replace("\xa0", " ").replace("\u3000", " ")
    lines = []
    for line in text.splitlines():
        line = re.sub(r"[ \t\r\f\v]+", " ", line).strip()
        if line:
            lines.append(line)
    return "\n".join(lines) + ("\n" if lines else "")


def fetch(url: str) -> tuple[str, bytes, str]:
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-CN,zh;q=0.9",
    })
    last: Exception | None = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=40) as resp:
                body = resp.read()
                if resp.headers.get("Content-Encoding", "").lower() == "gzip":
                    body = gzip.decompress(body)
                return resp.geturl(), body, f"HTTP {resp.status}"
        except Exception as exc:  # recorded per source; retry briefly
            last = exc
            time.sleep(1.0 + attempt)
    raise RuntimeError(repr(last))


def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    TEXT.mkdir(parents=True, exist_ok=True)
    manifest = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "note": "Raw evidence cache for the report in the parent directory. Not runtime project data.",
        "sources": {},
    }
    ok = failed = no_url = 0
    for sid, src in SOURCES.items():
        url = src.get("url", "")
        rec = {"title": src["title"], "publisher": src["publisher"], "url": url}
        if not url:
            rec.update({"status": "no_url", "note": "print citation；no stable online URL in the report"})
            manifest["sources"][sid] = rec
            no_url += 1
            continue
        try:
            final_url, body, http_status = fetch(url)
            text = to_text(decode_bytes(body))
            stem = source_stem(sid, src)
            (RAW / f"{stem}.html").write_bytes(body)
            (TEXT / f"{stem}.txt").write_text(text, encoding="utf-8", newline="\n")
            rec.update({
                "status": "archived",
                "http_status": http_status,
                "final_url": final_url,
                "raw_file": f"原始网页/{stem}.html",
                "text_file": f"网页文本/{stem}.txt",
                "bytes": len(body),
                "sha256": hashlib.sha256(body).hexdigest(),
                "text_chars": len(text),
                "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            })
            ok += 1
            print(f"OK   {sid:<8} {len(body):>7} bytes  text={len(text):>6}  {final_url}")
        except Exception as exc:
            rec.update({"status": "error", "error": str(exc)})
            manifest["sources"][sid] = rec
            failed += 1
            print(f"FAIL {sid:<8} {exc}")
            time.sleep(0.4)
            continue
        manifest["sources"][sid] = rec
        time.sleep(0.25)
    manifest["summary"] = {"archived": ok, "failed": failed, "no_url": no_url, "total": len(SOURCES)}
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print("SUMMARY", manifest["summary"])
    if failed:
        raise SystemExit(f"{failed} source(s) failed; inspect {MANIFEST.name}")


if __name__ == "__main__":
    main()
