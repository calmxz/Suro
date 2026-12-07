"""Write the sample that the owner reads before the paid run of issue 49. Plain code, and no model.

The sample has more pairs of the kinds (a) and (b) than of the other kinds, because those labels are
judgment calls. It also has every pair on which the blind second read disagrees with the answer key, when
`results/second_read.json` exists.

    python make_sample.py     write sample_for_owner.md
"""
import json
import pathlib
import random

HERE = pathlib.Path(__file__).parent
PER_KIND = {"a": 8, "b": 8, "C": 3, "D": 2, "A": 2}
SAY = {"supported": "supported", "not_supported": "not supported", "contradicted": "contradicted"}
KIND_TEXT = {
    "A": "the quote alone supports the sentence",
    "a": "the quote states the fact, and one word of it points to the paragraph",
    "b": "the fact is elsewhere in the paragraph, and the quote does not state it",
    "C": "neither the quote nor the paragraph supports the sentence",
    "D": "the quote contradicts the sentence",
}


def load(name):
    return [json.loads(line) for line in (HERE / name).read_text(encoding="utf-8").splitlines() if line.strip()]


def answer(expected):
    return "not scored" if expected is None else " or ".join(SAY[e] for e in expected)


def pair_text(p):
    out = ["### %s, kind %s: %s" % (p["id"], p["kind"], KIND_TEXT[p["kind"]]), "",
           "- **Sentence:** %s" % p["sentence"], "- **Quote:** %s" % p["block"],
           "- **Paragraph:** %s" % p["paragraph"],
           "- **Source:** %s" % (p["url"] or "written for this test"),
           "- **Expected, quote alone:** %s" % answer(p["expected"]["block"]),
           "- **Expected, paragraph alone:** %s" % answer(p["expected"]["paragraph"]),
           "- **Expected, quote with its paragraph:** %s" % answer(p["expected"]["block_with_paragraph"])]
    if p["note"]:
        out.append("- **Why:** %s" % p["note"])
    return out + [""]


def main():
    rng = random.Random(4907)
    pairs = load("pairs.jsonl")
    picked = []
    for kind, count in PER_KIND.items():
        pool = [p for p in pairs if p["kind"] == kind and p["lang"] == "en"]
        picked += rng.sample(pool, count)
    picked += [p for p in pairs if p["lang"] == "fil" and p["kind"] in ("a", "b")]
    lines = ["# Sample for the owner: the test data of issue 49", "",
             "Read each item and decide whether the expected answer is right. Tell the agent the id of each item that looks wrong or unclear.", "",
             "## Checker pairs (%d of 120)" % len(picked), ""]
    for p in picked:
        lines += pair_text(p)
    compare_path = HERE / "results" / "second_read_compare.json"
    flagged = []
    if compare_path.exists():
        by_id = {p["id"]: p for p in pairs}
        rows = json.loads(compare_path.read_text(encoding="utf-8"))
        flagged = [r for r in rows if r["differences"] or r.get("changed")]
        lines += ["## Addendum: the pairs that the second read flagged (%d)" % len(flagged), "",
                  "A second agent labelled all 120 pairs and did not see the answer key. It is an AI model of the same family as the writer of the key. Its agreement is a check of consistency, and it is not proof.", ""]
        for r in flagged:
            lines += pair_text(by_id[r["id"]])[:-1]
            for d in r["differences"]:
                lines.append("- **Second read, %s:** it answered \"%s\", and the key says \"%s\". %s"
                             % (d["input"].replace("_", " "), d["second"].replace("_", " "), d["key"].replace("_", " "), r["reason"]))
            if r.get("changed"):
                lines.append("- **Changed after the second read:** %s" % r["changed"])
            lines.append("")
    lines += ["## Reviewer cases", "",
              "The reviewer cases are not in this sample. They are being reworked, and a second sample follows."]
    (HERE / "sample_for_owner.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("[OK] sample_for_owner.md: %d pairs, and %d pairs in the addendum" % (len(picked), len(flagged)))
    print("[ids] " + " ".join(p["id"] for p in picked))


if __name__ == "__main__":
    main()
