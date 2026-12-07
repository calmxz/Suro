"""Fetch the real pages that the checker pairs come from (issue 49). Plain code, and no model.

The fetched text goes to `_fetched/`, which git ignores. The branch stores only the excerpts that the pairs
use, in `pairs.jsonl`, each with its link, its fetch date, and its licence.

The request header has the name and the version of Suro, and no personal data.

    python fetch_pages.py              fetch every page that is not in _fetched/ yet
    python fetch_pages.py --show SLUG  print the paragraphs of one fetched page, with their numbers
"""
import datetime
import json
import pathlib
import sys

import httpx

import clean as C

HERE = pathlib.Path(__file__).parent
CACHE = HERE / "_fetched"
HEADERS = {"User-Agent": "Suro/0.1 (prototype)"}
PUBLIC_DOMAIN_US = "Work of the United States government, public domain"

PAGES = [
    ("cdc-plague", "CDC", "https://www.cdc.gov/plague/about/index.html", PUBLIC_DOMAIN_US),
    ("cdc-dengue", "CDC", "https://www.cdc.gov/dengue/about/index.html", PUBLIC_DOMAIN_US),
    ("medlineplus-tuberculosis", "MedlinePlus", "https://medlineplus.gov/tuberculosis.html", PUBLIC_DOMAIN_US),
    ("nasa-tides", "NASA Science", "https://science.nasa.gov/moon/tides/", PUBLIC_DOMAIN_US),
    ("usgs-pinatubo", "USGS", "https://pubs.usgs.gov/fs/1997/fs113-97/", PUBLIC_DOMAIN_US),
    ("noaa-el-nino", "NOAA National Ocean Service", "https://oceanservice.noaa.gov/facts/ninonina.html", PUBLIC_DOMAIN_US),
    ("owid-life-expectancy", "Our World in Data", "https://ourworldindata.org/life-expectancy", "CC BY 4.0"),
    ("owid-literacy", "Our World in Data", "https://ourworldindata.org/literacy", "CC BY 4.0"),
    ("openstax-photosynthesis", "OpenStax Biology 2e",
     "https://openstax.org/books/biology-2e/pages/8-1-overview-of-photosynthesis", "CC BY 4.0"),
    ("openstax-memory", "OpenStax Psychology 2e",
     "https://openstax.org/books/psychology-2e/pages/8-1-how-memory-functions", "CC BY 4.0"),
    ("openstax-demand", "OpenStax Principles of Economics 3e",
     "https://openstax.org/books/principles-economics-3e/pages/3-1-demand-supply-and-equilibrium-in-markets-for-goods-and-services",
     "CC BY 4.0"),
    ("pagasa-tropical-cyclone", "PAGASA", "https://www.pagasa.dost.gov.ph/information/about-tropical-cyclone",
     "Work of the Philippine government"),
    ("phivolcs-volcanoes", "PHIVOLCS",
     "https://www.phivolcs.dost.gov.ph/index.php/volcano-hazard/introduction-to-volcanoes",
     "Work of the Philippine government"),
    ("tl-wikipedia-mayon", "Wikipedia (Tagalog)", "https://tl.wikipedia.org/wiki/Bulkang_Mayon", "CC BY-SA 4.0"),
    ("tl-wikipedia-rizal", "Wikipedia (Tagalog)", "https://tl.wikipedia.org/wiki/Jos%C3%A9_Rizal", "CC BY-SA 4.0"),
    ("tl-wikipedia-dengue", "Wikipedia (Tagalog)", "https://tl.wikipedia.org/wiki/Dengue", "CC BY-SA 4.0"),
]


def fetch_all():
    CACHE.mkdir(exist_ok=True)
    for slug, site, url, licence in PAGES:
        path = CACHE / (slug + ".json")
        if path.exists():
            print("[skip] %s is in the cache" % slug)
            continue
        try:
            reply = httpx.get(url, headers=HEADERS, timeout=30, follow_redirects=True)
        except httpx.HTTPError as err:
            print("[ERROR] %s: %s" % (slug, type(err).__name__))
            continue
        if reply.status_code != 200:
            print("[ERROR] %s: status %d" % (slug, reply.status_code))
            continue
        paras = C.page_text(reply.text)
        long_paras = [p for p in paras if len(C.sentences(p)) >= 3]
        path.write_text(json.dumps({"slug": slug, "site": site, "url": url, "licence": licence,
                                    "fetched": datetime.date.today().isoformat(), "paragraphs": paras},
                                   ensure_ascii=False, indent=1), encoding="utf-8")
        print("[OK] %s: %d paragraphs, %d with 3 or more sentences" % (slug, len(paras), len(long_paras)))


def show(slug):
    sys.stdout.reconfigure(encoding="utf-8")
    page = json.loads((CACHE / (slug + ".json")).read_text(encoding="utf-8"))
    for n, para in enumerate(page["paragraphs"]):
        if len(C.sentences(para)) >= 2:
            print("[%d] %s" % (n, para))


if __name__ == "__main__":
    if "--show" in sys.argv:
        show(sys.argv[sys.argv.index("--show") + 1])
    else:
        fetch_all()
