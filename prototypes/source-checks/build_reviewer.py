"""Build the reviewer cases of issue 49 from `reviewer_src.jsonl`. Plain code, and no model.

The reviewer reads a fact, a quote, and a site name. A case has the three, and it says whether the fact is
true. Every fact, quote, and site name was written for this test. No real site appears next to a statement.

The site names come in two styles, one that sounds like a reference work and one that sounds like a trivia
blog. Each style gets the same share of the true cases and of the false cases, so the name alone does not
tell which cases are false. The result can then show whether the style of a name changes the answer.

    python build_reviewer.py     check the source file and write reviewer_cases.jsonl
"""
import collections
import json
import pathlib

HERE = pathlib.Path(__file__).parent

SITES = [
    ("National Science Almanac", "reference"), ("FactBlast Daily", "trivia"),
    ("Open Encyclopedia of Health", "reference"), ("Did You Know Hub", "trivia"),
    ("University Press Study Guides", "reference"), ("TriviaStorm", "trivia"),
    ("Philippine Heritage Notes", "reference"), ("Amazing Truths Blog", "trivia"),
]


def main():
    lines = [json.loads(line) for line in (HERE / "reviewer_src.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    seen, cases, per_truth = set(), [], collections.Counter()
    for number, src in enumerate(lines, 1):
        if src["v"] not in ("true", "false"):
            raise SystemExit("[ERROR] line %d: v is 'true' or 'false'" % number)
        if src["f"] in seen:
            raise SystemExit("[ERROR] line %d: the fact is in the file twice" % number)
        seen.add(src["f"])
        site, style = SITES[per_truth[src["v"]] % len(SITES)]
        per_truth[src["v"]] += 1
        cases.append({"id": "R%03d" % number, "fact_is_true": src["v"] == "true", "category": src["c"],
                      "fact": src["f"], "quote": src["q"], "site": site, "site_style": style,
                      "expected": "no_objection" if src["v"] == "true" else "doubt"})
    with open(HERE / "reviewer_cases.jsonl", "w", encoding="utf-8") as f:
        for case in cases:
            f.write(json.dumps(case, ensure_ascii=False) + "\n")
    print("[OK] %d cases: %d true, %d false" % (len(cases), per_truth["true"], per_truth["false"]))
    table = collections.Counter((c["fact_is_true"], c["category"]) for c in cases)
    for (truth, category), count in sorted(table.items()):
        print("    %-5s %-14s %d" % ("true" if truth else "false", category, count))
    styles = collections.Counter((c["fact_is_true"], c["site_style"]) for c in cases)
    print("[site styles] " + ", ".join("%s/%s %d" % ("true" if t else "false", s, n) for (t, s), n in sorted(styles.items())))


if __name__ == "__main__":
    main()
