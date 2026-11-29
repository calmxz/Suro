# Public lists that rate websites as reliable or unreliable

Research for issue #19. All pages and files were read on 2026-11-29.

In this file, a "source" is an outside page that a learner can open to check a fact.
A "material" is what the learner uploads.
"Not verified" marks a claim that this research did not confirm against a primary page.

## Short answer

No public list can serve as Suro's block list alone.

- Most lists rate news outlets. Suro's block list names site types: social media, forums, Q&A sites, and essay mills.
- The lists with clear open licenses cover few Philippine sites.
- The lists with the best Philippine coverage are Wikipedia pages. They are free to reuse, but they are tables for people, not data files.
- The commercial lists need a paid license, and one of them does not operate in the Philippines.

Several lists can still add to a block list that Suro writes, or help rank sources.

## How this research measured Philippine coverage

A count of `.ph` domains is a weak measure. Many Philippine outlets use `.com` or `.net` addresses.

This research built two reference sets from Wikipedia pages:

- **Outlet set:** 224 domains from the "Uses" column of the WikiProject Philippines source list.
- **Fake-site set:** 158 domains from the table in the article "Fake news in the Philippines".

Each downloadable list was then matched against both sets by exact domain.
The match is a lower bound. A list can hold a Philippine site under a subdomain or a different address.

| List (snapshot read) | Size | Outlet set hits (of 224) | Fake-site set hits (of 158) |
|---|---|---|---|
| Wikipedia perennial sources, "Uses" domains | 760 domains | 2 | 0 |
| MBFC data in the browser extension files (dated 2026-11-28) | 9,776 entries | 7 | 2 |
| Iffy index CSV | 2,040 domains | 0 | 0 |
| Domain quality ratings (2023 file) | 11,520 domains | 7 | 1 |
| Super SEO Spam Suppressor `domains.txt` | 411,183 domains | 0 | 0 |
| Huge AI Blocklist hosts file | 2,220 hosts | 0 | 0 |

## Wikipedia lists

Wikipedia text uses the Creative Commons Attribution-ShareAlike license (CC BY-SA 4.0).
An app may reuse it, but it must give credit and share changes under the same license.
The reuse page asks for "a hyperlink (where possible) or URL to the page or pages you are re-using".
See [Reusing Wikipedia content](https://en.wikipedia.org/wiki/Wikipedia:Reusing_Wikipedia_content).

### Perennial sources list

Link: [Wikipedia:Reliable sources/Perennial sources](https://en.wikipedia.org/wiki/Wikipedia:Reliable_sources/Perennial_sources)

- **Maintainer:** Volunteer editors of the English Wikipedia. Entries summarize community discussions.
- **Change rate:** The main page had 50 edits between 2026-07-25 and 2026-11-28. The entries live in eight subpages.
- **Size:** 494 rows. 155 are generally reliable, 146 generally unreliable, 111 no consensus, 56 deprecated, and 25 blacklisted.
- **License:** CC BY-SA 4.0.
- **Format:** A wiki table. A volunteer script, [RSP-to-JSON](https://en.wikipedia.org/wiki/User:SuperHamster/RSP-to-JSON), converts the table to JSON in a browser. No official data file exists.
- **Philippine coverage:** Very low. Rappler is the only Philippine news outlet row that this research found. No row found concerns a site in Filipino.
- **Whole site or topic:** Both. Some sites have several rows by topic or section.

The page states its own limits:

> "it is not a general or comprehensive list of all generally reliable or unreliable sources in the world."

> "Context matters tremendously, and a source's reliability depends on the claim for which it is being used."

> "A source's absence from the list does not imply that it is any more or less reliable than the sources that are present."

The RSP-to-JSON page gives an example of topic rows: "Fox News appears three times in different contexts".
The Rappler row also splits one site. Staff content is "generally reliable", but a former self-published section is "generally unreliable".

This list does cover some of Suro's site types.
It marks Facebook, Reddit, Quora, Stack Exchange, Medium, Scribd, YouTube, and Fandom as generally unreliable.
It has no row for an essay mill that this research could find.

### WikiProject Philippines source list

Link: [Wikipedia:Tambayan Philippines/Sources](https://en.wikipedia.org/wiki/Wikipedia:Tambayan_Philippines/Sources)

This is the best public list of Philippine outlets that this research found.

- **Maintainer:** Volunteer editors of the Philippine WikiProject on the English Wikipedia.
- **Change rate:** Active. The last edit was on 2026-11-14.
- **Size:** About 211 classified rows. 47 are generally reliable, 35 marginally reliable, 122 no consensus, and 7 unreliable.
- **License:** CC BY-SA 4.0.
- **Format:** Wiki tables with a name, media type, classification, notes, owner, and funding. A program must parse the wiki markup.
- **Philippine coverage:** High. Sections cover national, local, student, and niche outlets, plus government, law, and polling sites.
- **Sites in Filipino:** Present. Rows include Filipino-language tabloids such as Abante, Bandera, and Pilipino Star Ngayon.
- **Whole site or topic:** Whole site, with topic notes. Some notes tell the reader to take care on named subjects.

The page states: "Non-inclusion on this list does not imply the reliability or unreliability of a media outlet or a non-media source."

More than half of the rows have no consensus. The list tells you little about those outlets.
It lists few unreliable sites, so it works better as a ranking signal than as a block list.

### Fake news in the Philippines (article table)

Link: [Fake news in the Philippines, "List of fake news websites"](https://en.wikipedia.org/wiki/Fake_news_in_the_Philippines#List_of_fake_news_websites)

- **Maintainer:** Volunteer editors. The article was last edited on 2026-10-23.
- **Size:** 184 rows, with 158 usable domains.
- **License:** CC BY-SA 4.0.
- **Format:** A wiki table with name, address, status, and citations.
- **Philippine coverage:** All rows are Philippine sites. This is the only list of Philippine unreliable sites that this research found.
- **Whole site or topic:** Whole site.

The table is old. Most of its citations date from 2017 and 2018, and many rows have the status "Cybersquatted" or "Domain expired".
The section says it "includes URLs for sites that are now down or defunct for historical purposes".
Editors have also tagged the section for unreliable sourcing.

### Unreliable/Predatory Source Detector

Link: [User:Headbomb/unreliable](https://en.wikipedia.org/wiki/User:Headbomb/unreliable)

- **What it is:** A volunteer user script that highlights links to unreliable sites and predatory journals in Wikipedia articles.
- **Change rate:** Active. The script file was last edited on 2026-11-21.
- **Format:** JavaScript rules that match domains and DOI prefixes. A program can read the rules with some work.
- **Scope:** It follows the perennial sources list, the deprecated list, and Wikipedia's predatory journal lists.
- **Limits:** The page says the script "does not cover every unreliable source" and "does not understand context".
- **Philippine coverage:** Not verified.

A second volunteer script, [Cite Unseen](https://meta.wikimedia.org/wiki/Cite_Unseen), keeps category lists on Meta-Wiki.
Its categories include AI-generated sites, predatory publishers, blogs, and social media.
Its page says the reliability data uses lists "from various language versions of Wikipedia".
Not verified: the content of those lists and their Philippine coverage.

## News-rating services

### Media Bias/Fact Check (MBFC)

Links: [methodology](https://mediabiasfactcheck.com/methodology/), [terms](https://mediabiasfactcheck.com/terms-and-conditions/), [data API](https://mediabiasfactcheck.com/mbfcs-data-api/)

- **Maintainer:** A private company, Media Bias Fact Check LLC. The site header claims "11,000+ Sources Rated".
- **Change rate:** Active. The site listed new reviews dated 2026-11-28.
- **License:** Copyrighted. A paid commercial API exists, with a limited API through RapidAPI.
- **Format:** Web pages for people. The API returns structured data.
- **Philippine coverage:** Low. Pages exist for Rappler, Philippine Daily Inquirer, The Manila Times, Philippine Star, Manila Bulletin, ABS-CBN News, and Vera Files.
- **Sites in Filipino:** None found.
- **Whole site or topic:** Whole site. Each site gets one bias rating, one factual reporting rating, and one credibility rating.

The terms state:

> "Reproduction, redistribution, or manipulation of this material (including use of technologies to block advertising) is strictly prohibited, except as permitted under fair use or with explicit permission."

The API page states:

> "For commercial, enterprise, platform, AI, advertising, compliance, dashboard, or client-facing use, MBFC recommends direct commercial API access."

> "RapidAPI is not intended for large-scale commercial use, resale, redistribution, enterprise integration, high-volume access, or client-facing commercial products."

The page also asks for "clear attribution to Media Bias Fact Check" when MBFC data appears in public.

The open-source MBFC browser extension publishes MBFC data as JSON files in its GitHub repository, `mbfcext`.
The repository code has an MIT license. That license does not clearly cover the MBFC ratings in the files.
The file dated 2026-11-28 holds 9,776 entries and matches 7 of the 224 Philippine outlet domains.
Not verified: the full count of Philippine sites in MBFC. A country profile page exists, but it is for paying members.

### Iffy index of unreliable sources

Links: [index](https://iffy.news/index/), [changelog](https://iffy.news/changelog/)

- **Maintainer:** One independent journalist, with one editor.
- **Change rate:** Slow. The index page promises quarterly updates, but the newest changelog entry is version 2.1.2, dated 2025-01-31.
- **License:** The index page says the index "is licensed under CC BY 4.0". Scripts use the MIT License.
- **Format:** A public Google Sheet with CSV and JSON downloads. A program can read it easily.
- **Size:** 2,040 domains in the CSV.
- **Philippine coverage:** None found. No domain matches either Philippine reference set.
- **Sites in Filipino:** None. The language column holds 1,973 English rows and no Tagalog or Filipino row.
- **Whole site or topic:** Whole site.

The index is a filtered copy of MBFC data:

> "The Iffy Index includes only sites that MBFC rates as Low Credibility and categorizes as either Conspiracy/Pseudoscience or Questionable Source"

So the index has an open license, but its ratings come from a service that prohibits reproduction.
This research did not find a statement from MBFC that permits the reuse.

### NewsGuard

Links: [rating process](https://www.newsguardtech.com/ratings/rating-process-criteria/), [FAQ](https://www.newsguardtech.com/newsguard-faq/), [terms of service](https://www.newsguardtech.com/terms-of-service/)

- **Maintainer:** A private company, NewsGuard Technologies, Inc. It employs journalists and editors as analysts.
- **License:** Commercial only. You need a paid license to use the data in an app.
- **Format:** Not verified. The public pages do not show the data format or the price.
- **Size:** The company says its ratings "cover more than 35,000 online sources".
- **Philippine coverage:** Not verified, and likely low. The FAQ lists nine countries of operation, and the Philippines is not one.
- **Whole site or topic:** Whole site. Each site gets a score from 0 to 100 against nine criteria.

The FAQ names the countries: "the U.S., U.K., Canada, Germany, France, Italy, Austria, Australia, and New Zealand".

The terms of service state:

> "Any use of the data, including NewsGuard AI data, by researchers, including commercial, nonprofit, government, and academic researchers, is prohibited without an appropriate license."

The terms also prohibit tools that "data mine or scrape the content".

NewsGuard also tracks AI content farms.
Its [tracking page](https://www.newsguardtech.com/special-reports/ai-tracking-center/) reports 3,749 such sites in 16 languages, and Tagalog is one of them.
The page publishes the count only. You must contact the company to get the list of domains.

### Domain quality ratings (research dataset)

Link: [paper in PNAS Nexus, 2023](https://doi.org/10.1093/pnasnexus/pgad286). The data is in the GitHub repository `domain-quality-ratings`.

- **Maintainer:** A group of academic researchers.
- **Change rate:** None. The last change to the repository was on 2023-09-14.
- **License:** The repository has no license file. Its README says only: "Feel free to reuse the data".
- **Format:** CSV. One file gives a single quality score from 0 to 1 for each of 11,520 domains.
- **Philippine coverage:** Low. It matches 7 of the 224 outlet domains, including Rappler, Inquirer, and GMA Network.
- **Whole site or topic:** Whole site.

The paper title says the scores come from "different news domain quality rating sets".
Not verified: which rating sets the file combines, and the license terms of each.

## Block lists for content farms and AI-generated sites

These lists come from people who clean their own search results.
They work with browser tools such as uBlock Origin and uBlacklist.
They list domains. They do not give a rating or a reason for each site, with one exception noted below.

| List | Maintainer and last change | License | Format | Size | Philippine hits |
|---|---|---|---|---|---|
| [Super SEO Spam Suppressor](https://github.com/NotaInutilis/Super-SEO-Spam-Suppressor) | Volunteers on GitHub; 2026-11-28 | A permissive, public-domain style license | Plain domain list, hosts file, adblock rules | 411,183 domains | 0 of 382 |
| [Huge AI Blocklist](https://github.com/laylavish/uBlockOrigin-HUGE-AI-Blocklist) | Volunteers on GitHub; 2025-10-02 | CC0 1.0 | uBlock rules, uBlacklist rules, hosts file | 2,220 hosts | 0 of 382 |
| [Bad Website Blocklist](https://github.com/popcar2/BadWebsiteBlocklist) | One volunteer on GitHub; 2026-11-15 | CC0 1.0 | uBlacklist rules | Small (a 12 KB file) | Not verified |
| [Content Farm Terminator](https://github.com/danny0838/content-farm-terminator) | One volunteer on GitHub; 2026-11-23 | GPL-3.0 | Browser extension with its own lists | Not verified | Not verified |

Notes on these lists:

- **Super SEO Spam Suppressor** sorts its source files into folders such as "Junk news", "Slop", "Plagliarism" (as spelled), and "Scams". It also imports other lists, each with its own terms.
- The same list has about 40 domains with essay-related words in the name. It has no essay-mill category.
- The same list has only six `.ph` domains. At least one looks like an ordinary company site, so false positives are possible.
- **Huge AI Blocklist** targets sites with AI-generated images. Its goal is clean image search, not fact reliability.
- **Bad Website Blocklist** is the exception on reasons. Its README says "every website that gets blocked has an issue explaining why".
- **Content Farm Terminator** describes itself in English and Chinese. Not verified: the content and language mix of its lists.

None of these lists covers social media, forums, or Q&A sites as a category.
None showed real Philippine coverage in the matches above.

## Lists of predatory journals and publishers

These lists matter only if Suro shows journal articles as sources.

| List | Maintainer and change rate | License | Format | Notes |
|---|---|---|---|---|
| [beallslist.net](https://beallslist.net/) | Anonymous. An archive of a list that a librarian created. Newest changelog entry: 2025-02-07 | Not stated on the pages read. Not verified | Web pages with publisher and journal names | Names and links, not clean domains |
| [predatoryjournals.org](https://www.predatoryjournals.org/) | "an organization made up of volunteer researchers". Pages are titled as 2025 lists | Not stated on the pages read. Not verified | Web pages on Google Sites | Change rate not verified |
| [Stop Predatory Journals](https://github.com/stop-predatory-journals/stop-predatory-journals.github.io) | Volunteers on GitHub. Last change: 2022-05-28 | MIT | Not verified | Inactive |
| Cabells Predatory Reports | A private company | Subscription. Not verified | Not verified | The product page did not load without a browser |
| [DOAJ](https://doaj.org/) | A nonprofit foundation. Data dumps run monthly for all users | Journal metadata has a CC0 waiver | CSV, API, and data dumps | An allow list, not a block list |

DOAJ lists open-access journals that passed its review. Its terms state: "The journal-level metadata is available with a CC0 waiver."
The DOAJ journal CSV held 23,674 journals on the date read.
43 of them have a publisher in the Philippines, and 7 list Tagalog or Filipino as a language.

All of these lists rate a whole publisher or a whole journal. None rates by topic.
Not verified: whether the Philippine higher education regulator publishes a current list of accredited or predatory journals.

## Philippine fact-checkers and IFCN signatories

This research found no maintained, public list of unreliable sites from a Philippine fact-checker.

- **Vera Files and Rappler** publish fact-check articles about single claims. Neither publishes a list of rated sites that this research could find.
- **Tsek.ph** is a fact-checking collaboration. Its [site](https://www.tsek.ph/) also publishes articles, not a site list.
- **Fakeblok** was a browser plug-in from two Philippine media groups. A [2017 news report](https://www.gmanetwork.com/news/news/nation/635799/more-fake-news-sites-blacklisted-by-nujp-cmfr/story/) says it flagged "at least 48 websites". Not verified: whether the list still exists.
- **A senator released a list in 2017.** [Vera Files reported](https://verafiles.org/articles/aquino-list-shows-many-fake-news-sites-bear-dutertes-name): "The list includes 87 websites, 95 Facebook and 56 Youtube pages."

Lists from 2017 and 2018 feed the Wikipedia article table described above. This research found no group that maintains them now.

The International Fact-Checking Network (IFCN) keeps a [list of verified signatories](https://ifcncodeofprinciples.poynter.org/signatories).

- **What it is:** A list of fact-checking organizations that passed a yearly review against a code of principles.
- **What it is not:** A rating of websites. It names fact-checkers only.
- **Format:** A web page that needs a browser to load. This research found no published data file.
- **Philippine entries:** Not verified against the IFCN page. A [Rappler article](https://www.rappler.com/voices/thought-leaders/opinion-the-many-lies-about-philippine-fact-checkers/) says Vera Files, "like Rappler, is a verified signatory".
- **License:** Not verified.

The IFCN list can give Suro a short allow list of Philippine fact-checkers. It cannot give a block list.

## Summary table

| List | Free to use in an app | Program-readable | Philippine coverage | Rates by |
|---|---|---|---|---|
| Wikipedia perennial sources | Yes, with credit and share-alike | Partly (wiki table) | Very low | Site, sometimes topic |
| WikiProject Philippines source list | Yes, with credit and share-alike | Partly (wiki table) | High | Site, with topic notes |
| Fake news in the Philippines table | Yes, with credit and share-alike | Partly (wiki table) | High, but old | Site |
| MBFC | No, paid API | Yes, through the API | Low | Site |
| Iffy index | Stated CC BY 4.0, but the ratings are from MBFC | Yes (CSV) | None found | Site |
| NewsGuard | No, paid license | Yes, under license | Not verified, likely low | Site |
| Domain quality ratings | Unclear, no license file | Yes (CSV) | Low | Site |
| Spam and AI block lists | Yes (open licenses; one is GPL-3.0) | Yes (text files) | None found | Site, no rating |
| Predatory journal lists | Mixed; DOAJ is CC0 | DOAJ yes, others partly | Not verified | Journal or publisher |
| IFCN signatories | Not verified | No | A few fact-checkers | Organization |

## What this means for Suro

These are trade-offs, not a decision.

- **Site types against site ratings.** Suro's block list names site types. Almost every list here rates single news outlets. No list gives Suro a ready set of forums, Q&A sites, and essay mills.
- **A partial match exists.** The Wikipedia perennial sources list marks the largest social, forum, and Q&A platforms as generally unreliable. It can seed those entries, but it has fewer than 500 rows.
- **Essay mills have no list.** This research found no maintained public list of essay mills. Suro must write those entries, or detect the type in another way.
- **Philippine coverage costs effort.** The best Philippine list is a wiki table that volunteers edit. To use it, Suro must parse it, check it, and refresh it.
- **Block or rank.** The Philippine list classifies most outlets as "no consensus" and few as unreliable. It suits ranking more than blocking.
- **Open license against data origin.** The Iffy index is easy to read and states an open license. Its ratings come from MBFC, which restricts reuse.
- **Paid data against free data.** MBFC and NewsGuard offer structured data and support. Both cost money, and neither shows strong Philippine coverage.
- **Share-alike duty.** Wikipedia data needs credit and the same license for a changed copy. Suro must decide where that credit appears.
- **Size against accuracy.** The spam block lists are large, open, and easy to read. They give no reasons, have no Philippine coverage, and can hold false positives.
- **Stale data.** Several lists are no longer active. Fake sites also change addresses, so an old domain list blocks little.
- **Whole-site ratings hide detail.** Most lists rate a whole site. A site can be sound on one topic and weak on another, and only Wikipedia records that.
- **Absence means nothing.** Every list says or implies that an unlisted site is not rated. A block list cannot prove that an unlisted source is reliable.
- **Journals are a separate case.** If Suro shows journal articles as sources, DOAJ is the only open, maintained, program-readable journal list found. It is an allow list.

## Not verified

- The current IFCN signatories in the Philippines, and the license of the IFCN list.
- The total number of Philippine sites that MBFC and NewsGuard rate.
- NewsGuard and Cabells prices, data formats, and license terms beyond the public pages quoted.
- The licenses of beallslist.net and predatoryjournals.org, and how often the second one changes.
- The rating sets that the domain quality ratings file combines, and their license terms.
- The content of the Cite Unseen lists and the Content Farm Terminator lists.
- Philippine coverage of the Unreliable/Predatory Source Detector rules.
- Whether MBFC permits the open licenses that the Iffy index and the browser extension data state.
- Whether any Philippine government body publishes a current list of predatory or accredited journals.
