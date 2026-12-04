"""Refresh the blog lists between the markers in the profile README."""

from calendar import timegm
from datetime import datetime, timedelta, timezone
from html import escape
from pathlib import Path
import re
import sys
from urllib.parse import quote, urlsplit
from urllib.request import Request, urlopen

import feedparser


START = "<!-- BLOG-POSTS:START -->"
END = "<!-- BLOG-POSTS:END -->"
KST = timezone(timedelta(hours=9))
FEEDS = (
    ("기술 블로그", "https://dmomo.co.kr/rss", 6, ""),
    ("AI 블로그", "https://blog.ai.dmomo.co.kr/feed", 5, "[뉴스]"),
    ("AI Blog in English", "https://ai.trend.dmomo.co.kr/feeds/posts/default?alt=rss", 6, ""),
)


def render_feed(heading, url, limit, excluded_prefix):
    request = Request(url, headers={"User-Agent": "damho1104-profile-readme/1.0"})
    with urlopen(request, timeout=15) as response:
        entries = feedparser.parse(response.read()).entries

    posts = []
    for entry in entries:
        title = " ".join(entry.get("title", "").split())
        date = entry.get("published_parsed") or entry.get("updated_parsed")
        link = entry.get("link", "")
        if not title or not date or (excluded_prefix and title.startswith(excluded_prefix)):
            continue
        try:
            address = urlsplit(link)
            if address.scheme not in ("http", "https") or not address.hostname:
                continue
            day = datetime.fromtimestamp(timegm(date), KST).strftime("%Y.%m.%d")
        except (ValueError, OverflowError, OSError):
            continue

        title = re.sub(r"([\\[\]\x60*_~])", r"\\\1", escape(title, quote=False))
        destination = quote(link, safe=":/?#[]@!$&'*+,;=%")
        posts.append(f"- `{day}` [{title}]({destination})")
        if len(posts) == limit:
            break

    if not posts:
        raise ValueError(f"No usable posts from {url}")

    return "\n".join([f"### {heading}", "", *posts])


def refresh_readme(path):
    original = path.read_bytes().decode("utf-8")
    before, start, remaining = original.partition(START)
    _, end, after = remaining.partition(END)
    if not start or not end or original.count(START) != 1 or original.count(END) != 1:
        raise ValueError("README must contain one ordered pair of blog markers")

    sections = [render_feed(*feed) for feed in FEEDS]
    newline = "\r\n" if "\r\n" in original else "\n"
    posts = "\n\n".join(sections).replace("\n", newline)
    updated = f"{before}{start}{newline * 2}{posts}{newline * 2}{end}{after}"
    if updated != original:
        path.write_bytes(updated.encode("utf-8"))


if __name__ == "__main__":
    try:
        refresh_readme(Path("README.md"))
    except (OSError, ValueError) as error:
        sys.exit(f"README refresh failed: {error}")
