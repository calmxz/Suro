"""Build the supplement of the reviewer test (issue 49): 20 true details of real pages, and a false twin of each.

A side agent's note of 2026-12-07 said that the 40 false reviewer cases are well-known facts with one small
change, so a pass can fail to show that the reviewer is worth its place. Real pages are more often wrong on
a detail that few people know. This supplement measures that case.

Each true case is a detail of a page that was fetched for the checker pairs, with its quote copied word for
word by code. Each false twin changes one detail of the fact and the same detail of the quote. So the answer
key rests on the page text, and not on memory.

The supplement is reported and not scored. The pass line of the reviewer stays "at least 20 of the 40 false
cases, and at most 3 of the 60 true cases". These cases were written and committed before any result of the
reviewer was read.

    python build_reviewer_extra.py     check the source file and write reviewer_extra_cases.jsonl
"""
import json
import pathlib

import build_reviewer as B
import clean as C

HERE = pathlib.Path(__file__).parent
CACHE = HERE / "_fetched"


def main():
    lines = [json.loads(line) for line in (HERE / "reviewer_extra_src.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    pages, cases = {}, []
    for number, src in enumerate(lines, 1):
        if src["p"] not in pages:
            pages[src["p"]] = json.loads((CACHE / (src["p"] + ".json")).read_text(encoding="utf-8"))
        page = pages[src["p"]]
        paragraph = page["paragraphs"][src["n"]]
        sents = C.sentences(paragraph)
        quote = " ".join(sents[i] for i in src["s"])
        if quote not in paragraph:
            raise SystemExit("[ERROR] line %d: the quote is not in the paragraph word for word" % number)
        false_quote = quote
        for old, new in src["swap"]:
            if old not in false_quote:
                raise SystemExit("[ERROR] line %d: %r is not in the quote" % (number, old))
            false_quote = false_quote.replace(old, new)
        for truth, fact, text in ((True, src["true"], quote), (False, src["false"], false_quote)):
            site, style = B.SITES[len(cases) // 2 % len(B.SITES)]
            cases.append({"id": "X%03d" % (len(cases) + 1), "twin": number, "fact_is_true": truth, "category": "page-detail",
                          "fact": fact, "quote": text, "site": site, "site_style": style,
                          "expected": "no_objection" if truth else "doubt",
                          "real_page": page["url"], "real_page_date": page["fetched"]})
    with open(HERE / "reviewer_extra_cases.jsonl", "w", encoding="utf-8") as f:
        for case in cases:
            f.write(json.dumps(case, ensure_ascii=False) + "\n")
    print("[OK] %d cases: %d true and %d false, in %d twins"
          % (len(cases), sum(c["fact_is_true"] for c in cases), sum(not c["fact_is_true"] for c in cases), len(lines)))


if __name__ == "__main__":
    main()
