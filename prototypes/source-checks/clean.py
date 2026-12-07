"""The cleaning and the block cutting of the source checks (issue 49). Plain code, and no model.

clean() removes what ADR 0005 names before a model reads a page: scripts, comments, and elements that are
marked as hidden. An element is marked as hidden when its own tag says so: the `hidden` attribute,
`aria-hidden="true"`, or `display:none` or `visibility:hidden` in its own `style` attribute.

v1 runs no browser. A rule in a style sheet is not applied, so text that only a style sheet hides stays in
the page text. White text on a white page is one example.

    python clean.py <file.html>     the paragraphs and the blocks of one page
"""
import re
import sys

from bs4 import BeautifulSoup
from bs4.element import Comment, NavigableString

# Elements whose text a reader never sees as page text.
DROPPED = ["script", "style", "noscript", "template", "iframe", "svg", "head"]
# Elements that start a new paragraph of text.
BREAKS = ["p", "div", "li", "ul", "ol", "h1", "h2", "h3", "h4", "h5", "h6", "blockquote", "section",
          "article", "header", "footer", "nav", "aside", "main", "table", "tr", "td", "th", "br", "hr",
          "figure", "figcaption", "pre", "dl", "dt", "dd", "form"]
HIDING_STYLE = re.compile(r"display\s*:\s*none|visibility\s*:\s*hidden", re.I)
# A full stop after one of these words does not end a sentence.
ABBREVIATIONS = {"dr", "mr", "mrs", "ms", "prof", "st", "vs", "etc", "fig", "no", "vol", "approx", "inc",
                 "jr", "sr", "e.g", "i.e", "u.s", "u.k", "a.d", "b.c", "ca", "cf"}


def marked_hidden(tag):
    if tag.has_attr("hidden"):
        return True
    if str(tag.get("aria-hidden", "")).lower() == "true":
        return True
    return bool(HIDING_STYLE.search(tag.get("style", "") or ""))


def clean(html):
    """The page as a parsed tree, with no script, no comment, and no element that is marked as hidden."""
    soup = BeautifulSoup(html, "html.parser")
    for comment in soup.find_all(string=lambda s: isinstance(s, Comment)):
        comment.extract()
    for tag in soup.find_all(DROPPED):
        tag.decompose()
    for tag in [t for t in soup.find_all(True) if marked_hidden(t)]:
        if not tag.decomposed:
            tag.decompose()
    return soup


def paragraphs(soup, min_chars=1):
    """The text of a parsed page, as a list of paragraphs. A paragraph ends where a block element ends."""
    for tag in soup.find_all(BREAKS):
        tag.insert_before(NavigableString("\n"))
        tag.insert_after(NavigableString("\n"))
    lines = [re.sub(r"\s+", " ", line).strip() for line in soup.get_text().split("\n")]
    return [line for line in lines if len(line) >= min_chars]


def sentences(paragraph):
    """The sentences of a paragraph, each one word for word as in the paragraph."""
    out, start = [], 0
    for m in re.finditer(r"[.!?][\"')\]”’]*\s+(?=[A-Z\"'(\[“‘])", paragraph):
        last_word = paragraph[start:m.start()].split()[-1].lower() if paragraph[start:m.start()].split() else ""
        if paragraph[m.start()] == "." and (last_word.rstrip(".") in ABBREVIATIONS or re.fullmatch(r"[a-z]", last_word)):
            continue
        out.append(paragraph[start:m.end()].strip())
        start = m.end()
    if paragraph[start:].strip():
        out.append(paragraph[start:].strip())
    return out


def cut(paragraph):
    """The blocks of a paragraph. A block is one or two sentences, by the owner's decision of 2026-12-05."""
    s = sentences(paragraph)
    return [" ".join(s[i:i + 2]) for i in range(0, len(s), 2)]


def page_text(html, min_chars=1):
    return paragraphs(clean(html), min_chars)


if __name__ == "__main__":
    for n, para in enumerate(page_text(open(sys.argv[1], encoding="utf-8").read())):
        print("[paragraph %d] %s" % (n, para))
        for block in cut(para):
            print("    [block] %s" % block)
