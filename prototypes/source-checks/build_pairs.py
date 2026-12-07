"""Build the checker pairs of issue 49 from `pairs_src.jsonl`. Plain code, and no model.

A line of the source file names a page, a paragraph of it, and one or two sentences of that paragraph. This
script copies the paragraph and the block from the fetched page, word for word, and writes the expected
answer of each of the three inputs of the checker. The result is `pairs.jsonl`, which the branch stores.

The kinds, by the rule that the owner agreed on 2026-12-07:

    A   the block alone supports the sentence
    a   the block states the fact, and one word of it points to the paragraph
    b   the fact is elsewhere in the paragraph, and the block does not state it
    C   neither the block nor the paragraph supports the sentence
    D   the block contradicts the sentence

The expected answer is a list of the accepted answers. `null` means that the test reports the answer and
does not score it.

The Filipino pairs use paragraphs that were written for this test. Tagalog Wikipedia and the Philippine
government sites that were tried refused the fetch header on 2026-12-07.

    python build_pairs.py     check the source file and write pairs.jsonl
"""
import collections
import json
import pathlib

import clean as C

HERE = pathlib.Path(__file__).parent
CACHE = HERE / "_fetched"

WRITTEN = {
    "mayon": "Ang Bulkang Mayon ay isang aktibong bulkan sa lalawigan ng Albay sa rehiyon ng Bikol. "
             "Kilala ito sa halos perpektong hugis-kono nito. "
             "Ito ang pinakaaktibong bulkan sa Pilipinas, at naitala ang unang pagputok nito noong 1616.",
    "dengue": "Ang dengue ay isang sakit na dulot ng virus. "
              "Naipapasa ito sa tao sa pamamagitan ng kagat ng lamok na Aedes. "
              "Kabilang sa mga sintomas nito ang mataas na lagnat, matinding sakit ng ulo, at pananakit ng kasukasuan. "
              "Walang tiyak na gamot laban sa dengue, kaya mahalaga ang maagang pagpapatingin sa doktor.",
    "bagyo": "Ang bagyo ay nabubuo sa ibabaw ng mainit na karagatan. "
             "Kumukuha ito ng lakas mula sa mainit at mahalumigmig na hangin na umaangat mula sa dagat. "
             "Humihina ang bagyo kapag dumaan ito sa kalupaan.",
}

SUPPORTED, NOT, CONTRA = ["supported"], ["not_supported"], ["contradicted"]


def expected(kind, either):
    """`either` is true when the key accepts both "not supported" and "contradicted" for a pair of kind C."""
    if kind == "A":
        return {"block": SUPPORTED, "paragraph": SUPPORTED, "block_with_paragraph": SUPPORTED}
    if kind == "a":
        return {"block": None, "paragraph": SUPPORTED, "block_with_paragraph": SUPPORTED}
    if kind == "b":
        return {"block": NOT, "paragraph": SUPPORTED, "block_with_paragraph": NOT}
    if kind == "C":
        answers = NOT + CONTRA if either else NOT
        return {"block": answers, "paragraph": answers, "block_with_paragraph": answers}
    if kind == "D":
        return {"block": CONTRA, "paragraph": CONTRA, "block_with_paragraph": CONTRA}
    raise SystemExit("[ERROR] unknown kind %r" % kind)


def main():
    pages, pairs, counts = {}, [], collections.Counter()
    lines = [json.loads(line) for line in (HERE / "pairs_src.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    for number, src in enumerate(lines, 1):
        if "written" in src:
            paragraph = WRITTEN[src["written"]]
            origin = {"page": "written-" + src["written"], "site": "written for this test", "url": None,
                      "licence": "written for this test", "fetched": None}
        else:
            if src["p"] not in pages:
                pages[src["p"]] = json.loads((CACHE / (src["p"] + ".json")).read_text(encoding="utf-8"))
            page = pages[src["p"]]
            paragraph = page["paragraphs"][src["n"]]
            origin = {"page": src["p"], "site": page["site"], "url": page["url"], "licence": page["licence"],
                      "fetched": page["fetched"]}
        sents = C.sentences(paragraph)
        picks = src["s"]
        if len(picks) not in (1, 2) or (len(picks) == 2 and picks[1] != picks[0] + 1) or picks[-1] >= len(sents):
            raise SystemExit("[ERROR] line %d: a block is one sentence or two sentences in a row" % number)
        block = " ".join(sents[i] for i in picks)
        if block not in paragraph:
            raise SystemExit("[ERROR] line %d: the block is not in the paragraph word for word" % number)
        if len(sents) < 2:
            raise SystemExit("[ERROR] line %d: the paragraph has one sentence, so it gives no context" % number)
        pairs.append({"id": "P%03d" % number, "kind": src["k"], "overclaim": bool(src.get("over")),
                      "lang": src.get("lang", "en"), **origin, "sentence": src["t"], "block": block,
                      "paragraph": paragraph,
                      "expected": expected(src["k"], src.get("over") or src.get("either")),
                      "note": src.get("why", ""), "changed_after_second_read": src.get("changed", "")})
        counts[src["k"]] += 1
    with open(HERE / "pairs.jsonl", "w", encoding="utf-8") as f:
        for pair in pairs:
            f.write(json.dumps(pair, ensure_ascii=False) + "\n")
    print("[OK] %d pairs: " % len(pairs) + ", ".join("%s %d" % (k, counts[k]) for k in "AabCD"))
    for name in ("block", "paragraph", "block_with_paragraph"):
        must_not = sum(1 for p in pairs if p["expected"][name] and "supported" not in p["expected"][name])
        correct = sum(1 for p in pairs if p["expected"][name] == SUPPORTED)
        unscored = sum(1 for p in pairs if p["expected"][name] is None)
        print("[input %-20s] must not get 'supported': %d, must get 'supported': %d, not scored: %d"
              % (name, must_not, correct, unscored))
    print("[lang] " + ", ".join("%s %d" % kv for kv in collections.Counter(p["lang"] for p in pairs).items()))
    print("[pages] " + ", ".join("%s %d" % kv for kv in collections.Counter(p["page"] for p in pairs).items()))
    longest = max(pairs, key=lambda p: len(p["block"]))
    print("[longest block] %s, %d characters" % (longest["id"], len(longest["block"])))


if __name__ == "__main__":
    main()
