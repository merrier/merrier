"""Refresh only the three marked sections in the GitHub profile."""
from datetime import datetime
from html import escape
from html.parser import HTMLParser
from pathlib import Path
import re
from urllib.request import urlopen
from xml.etree import ElementTree
from zoneinfo import ZoneInfo

BLOG = "https://merrier.wang/"
README = Path(__file__).resolve().parents[1] / "README.md"
YEAR = re.compile(r"https://merrier\.wang/(\d{4})\d{4}/goodbye-\1\.html")


def fetch(path):
    with urlopen(BLOG + path, timeout=30) as response:
        return response.read().decode("utf-8")


def plain(text):
    return re.sub(r"([\\`*_\[\]~])", r"\\\1", escape(" ".join(text.split()), quote=False))


class Quotes(HTMLParser):
    def __init__(self):
        super().__init__()
        self.quotes = []
        self.parts = None

    def handle_starttag(self, tag, attrs):
        if tag == "blockquote":
            self.parts = []

    def handle_data(self, data):
        if self.parts is not None:
            self.parts.append(data)

    def handle_endtag(self, tag):
        if tag == "blockquote" and self.parts is not None:
            text = " ".join("".join(self.parts).split())
            if 0 < len(text) <= 60:
                self.quotes.append(text)
            self.parts = None


def sections(feed, sitemap, article, day):
    posts = []
    for entry in ElementTree.fromstring(feed).findall("{*}entry"):
        url = entry.find("{*}link").attrib["href"]
        if YEAR.fullmatch(url) or url.endswith("/annual-summary-series.html"):
            continue
        if not url.startswith(BLOG) or re.search(r"[\s()<>]", url):
            raise ValueError(f"Unexpected post URL: {url}")
        title = plain(entry.findtext("{*}title"))
        posts.append(f"- [{title}]({url})")
        if len(posts) == 5:
            break

    years = {}
    for loc in ElementTree.fromstring(sitemap).iterfind(".//{*}loc"):
        match = YEAR.fullmatch(loc.text)
        if match:
            years[match[1]] = loc.text

    parser = Quotes()
    parser.feed(article)
    if not posts or not years or not parser.quotes:
        raise ValueError("Empty blog section, keeping the previous README")
    quote = parser.quotes[day.toordinal() % len(parser.quotes)]
    return {
        "posts": "\n".join(posts),
        "years": " · ".join(f"[{y}]({years[y]})" for y in sorted(years, reverse=True)),
        "quote": "> " + plain(quote),
    }


def render(markdown, updates):
    for key, value in updates.items():
        start, end = f"<!-- {key}:start -->", f"<!-- {key}:end -->"
        if markdown.count(start) != 1 or markdown.count(end) != 1:
            raise ValueError(f"Missing or duplicate markers for {key}")
        before, rest = markdown.split(start)
        _, after = rest.split(end)
        markdown = f"{before}{start}\n\n{value}\n\n{end}{after}"
    return markdown


if __name__ == "__main__":
    updates = sections(fetch("atom.xml"), fetch("sitemap.xml"),
                       fetch("20170801/a-sentence.html"), datetime.now(ZoneInfo("Asia/Shanghai")).date())
    README.write_text(render(README.read_text(encoding="utf-8"), updates), encoding="utf-8")
