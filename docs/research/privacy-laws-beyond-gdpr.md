# Privacy laws beyond the GDPR standard

**These findings are not legal advice.** They summarize what each law and regulator says in its own published text. Before you rely on a finding, ask a lawyer who practices in that country.

- Research date: 2026-11-30.
- Question: what does each country where a learner is likely to live require beyond the GDPR standard and the Philippine duties?
- Earlier findings: `docs/research/duties-to-users.md` on the branch `research/duties-to-users`. This file does not repeat them.
- Method: each claim cites the section or page that owns it. The section "Not verified" lists each point that no official page confirmed.
- In this file, "you" means the person who runs Suro.
- "The baseline" means a build to the GDPR standard, plus the duties of the Philippine Data Privacy Act.

## Short answer

- Three kinds of test decide whether a foreign privacy law reaches Suro. They are a business test, a targeting test, and a test of where the learner lives.
- **Business tests keep Suro out.** California's main privacy act covers for-profit businesses above set thresholds. Australia exempts small businesses and individuals who act outside a business. Canada covers commercial activity only.
- **Targeting tests depend on your conduct.** The EU, the UK, and Japan apply when you offer the service to people there. A Filipino learner who signs up from abroad does not trigger them alone.
- **Location tests reach Suro at any size.** Saudi Arabia, the United Arab Emirates, and Singapore apply when you process data of a person who is there. I found no size limit.
- The Saudi result rests on the law's text. The UAE result rests on a summary, and the Singapore result on my reading.
- Saudi Arabia states that non-profit use is not personal use. So a free service is inside its law.
- No text that I read requires data to stay in the country. Saudi Arabia and Singapore set conditions for transfers out, which I did not read in detail.
- The main additions to the baseline are breach notices to foreign regulators. Saudi Arabia allows 72 hours. Singapore allows 3 calendar days.
- The UK adds three items if its law applies: a complaint process, a yearly fee, and a storage rule for cookies.
- A terms statement and a sign-up confirmation help with targeting tests. They do not change location tests. They only reduce how many learners abroad sign up.
- The Philippine act follows its citizens abroad. So your Philippine duties cover a Filipino learner in any country.
- Beyond the GDPR standard, the Philippine act adds nine duties. Section "Point 4" lists them.

## Point 1 and point 2: each country

### Summary table

| Country | Reach test | Does it plausibly reach Suro? | Extra duties beyond the baseline |
| --- | --- | --- | --- |
| United States, federal | No general privacy act. The FTC Act covers deceptive acts "in or affecting commerce" | Only for a false privacy promise that harms people in the US | Keep every privacy promise true |
| California, CCPA | For-profit business, plus one of three size thresholds | No | None |
| California, other acts | "Commercial" site for the policy act. Breach act test not read | Not verified | Not verified |
| Canada | Commercial activity, plus a real and substantial connection to Canada | Unlikely while Suro earns no money | If it applies: breach report to the federal regulator |
| Australia | Carries on business in Australia. Small businesses are exempt | No | None |
| Singapore | Collection, use, or disclosure of personal data in Singapore, by any organisation or individual | Yes, for a learner who is in Singapore. My reading | Breach notice in 3 calendar days. Public contact for the data protection officer. Transfer conditions |
| Hong Kong | Control of the data in or from Hong Kong | No, by the regulator's stated position. Search summaries only | None found |
| Japan | Supply of a service to a person in Japan, for business | Unlikely unless you offer Suro to people in Japan | If it applies: leak report to the regulator. Consent before provision to a third party abroad |
| United Arab Emirates | Controller outside the country that processes data of people inside it | Yes, by a summary of the text. Text not read | Consent as the default basis. Details wait for the executive regulations |
| Saudi Arabia | Processing data of people who reside in the Kingdom, by any party outside it | Yes | Breach notice to the regulator in 72 hours. Documented consent. Transfer conditions |
| United Kingdom | Offer of services to people in the UK, or monitoring them | Only if you target the UK | Complaint process. Yearly fee. Cookie rule. Consent age of 13 |
| European Union | Offer of services to people in the EU, or monitoring them | Only if you target the EU | Representative in the EU. Consent age differs by country, from 13 to 16 |

### United States, federal

- The United States has no general federal privacy act. The earlier findings cover COPPA.
- The FTC Act declares "unfair or deceptive acts or practices in or affecting commerce" unlawful ([15 U.S.C. 45(a)(1)](https://www.govinfo.gov/link/uscode/15/45?type=usc&year=mostrecent&link-type=html)).
- "Commerce" includes commerce "with foreign nations" ([15 U.S.C. 44](https://www.govinfo.gov/link/uscode/15/44?type=usc&year=mostrecent&link-type=html)).
- The act covers foreign commerce that is likely to cause "reasonably foreseeable injury within the United States" ([15 U.S.C. 45(a)(4)(A)](https://www.govinfo.gov/link/uscode/15/45?type=usc&year=mostrecent&link-type=html)).
- This is a rule about deception, not a list of privacy duties. A privacy notice that Suro does not follow can be a deceptive act.
- Whether a free project with no revenue acts "in commerce" is not verified.
- **Extra duty:** none beyond the baseline. Do what your privacy notice says.

### California

**California Consumer Privacy Act (CCPA):**

- A "business" is an entity "organized or operated for the profit or financial benefit of its shareholders or other owners" ([Civil Code 1798.140(d)(1), statute copy of the California Privacy Protection Agency](https://cppa.ca.gov/regulations/pdf/ccpa_statute.pdf)).
- The entity must also do business in California and meet one of three thresholds (same section):
  - annual gross revenue above the adjusted amount,
  - personal information of 100,000 or more consumers or households bought, sold, or shared in a year, or
  - 50 percent or more of annual revenue from selling or sharing personal information.
- The adjusted revenue amount is USD 26,625,000 ([agency adjustment page](https://cppa.ca.gov/regulations/cpi_adjustment.html)).
- The Attorney General states the same test. The act "generally does not apply to nonprofit organizations" ([Attorney General CCPA page, questions 5 and 6](https://oag.ca.gov/privacy/ccpa)).
- **Result:** the CCPA does not reach Suro. Suro is not for profit and meets no threshold.

**Other California acts:**

- The online privacy policy act uses a "commercial" website test. I state this from memory, because the code site refused my reader. Not verified.
- The breach act requires a sample notice to the Attorney General when one breach affects more than 500 California residents ([Attorney General breach page, citing Civil Code 1798.82(f)](https://oag.ca.gov/privacy/databreach/reporting)).
- I could not read whom the breach act covers. Not verified.

**Other US states:** I did not research them. Not verified.

### Canada

- The federal act applies to personal information that an organization "collects, uses or discloses in the course of commercial activities" ([PIPEDA, s. 4(1)(a)](https://laws-lois.justice.gc.ca/eng/acts/P-8.6/FullText.html)).
- "Commercial activity" means conduct "that is of a commercial character" ([PIPEDA, s. 2(1)](https://laws-lois.justice.gc.ca/eng/acts/P-8.6/FullText.html)).
- The regulator describes the act as rules for "for-profit, commercial activities" ([regulator's summary of the act](https://www.priv.gc.ca/en/privacy-topics/privacy-laws-in-canada/the-personal-information-protection-and-electronic-documents-act-pipeda/pipeda_brief/)).
- A free service is not exempt for that reason alone. The regulator says to look at "the organization's business model as a whole" ([interpretation bulletin on commercial activity, citing 2021 FC 723](https://www.priv.gc.ca/en/privacy-topics/privacy-laws-in-canada/the-personal-information-protection-and-electronic-documents-act-pipeda/pipeda-compliance-help/pipeda-interpretation-bulletins/interpretations_03_ca/)).
- The act applies to an organization outside Canada where a "real and substantial connection" to Canada exists ([regulator's findings 2026-004](https://www.priv.gc.ca/en/opc-actions-and-decisions/investigations/investigations-into-businesses/2026/pipeda-2026-004/)).
- In those findings, the regulator weighs users in Canada, paid subscribers in Canada, and revenue (same page).
- **Result:** the act is unlikely to reach Suro while Suro earns no money and has no business model. This is my reading, not a ruling.
- The answer can change if Suro adds payments, advertising, or a sponsor.

If the act applies, it adds these items:

- Report a breach to the federal regulator when it creates "a real risk of significant harm". Report "as soon as feasible" ([s. 10.1(1) and (2)](https://laws-lois.justice.gc.ca/eng/acts/P-8.6/FullText.html)).
- Keep a record of every breach of security safeguards ([s. 10.3(1)](https://laws-lois.justice.gc.ca/eng/acts/P-8.6/FullText.html)).

Alberta, British Columbia, and Quebec have their own private-sector acts ([regulator's summary](https://www.priv.gc.ca/en/privacy-topics/privacy-laws-in-canada/the-personal-information-protection-and-electronic-documents-act-pipeda/pipeda_brief/)). I did not research them. Not verified.

### Australia

Source: [Privacy Act 1988, compilation of 4 June 2026](https://www.legislation.gov.au/C2004A03712/2026-06-04/2026-06-04/text/original/epub/OEBPS/document_1/document_1.html).

- The act reaches conduct outside Australia by an organisation "that has an Australian link" (s 5B(1A)).
- A foreign organisation has an Australian link if it "carries on business in Australia" (s 5B(3)).
- The regulator says a website that people can access from Australia is not enough alone ([APP guidelines, Chapter B, paragraph B.21](https://www.oaic.gov.au/privacy/australian-privacy-principles/australian-privacy-principles-guidelines/chapter-b-key-concepts)).
- An "organisation" excludes a "small business operator" (s 6C(1)).
- A business with annual turnover above AUD 3,000,000 is not a small business (s 6D(4)(a)).
- A small business loses the exemption if it discloses personal information "for a benefit, service or advantage" (s 6D(4)(c)).
- An act by an individual is exempt if it is done "other than in the course of a business" (s 7B(1)).
- **Result:** the act does not reach Suro. Three tests fail: the Australian link, the small business exemption, and the individual exemption.
- **Extra duty:** none.
- Whether a free side project is a "business" under this act is not verified. Each of the three tests leads to the same result.
- Whether sending a material to an AI provider is a disclosure "for a benefit, service or advantage" is not verified.

### Singapore

Source: [regulator's Advisory Guidelines on Key Concepts, revised 29 April 2026](https://www.pdpc.gov.sg/-/media/files/pdpc/pdf-files/advisory-guidelines/ag-on-key-concepts/advisory-guidelines-on-key-concepts-in-the-pdpa-17-may-2022.pdf). The guidelines quote the act. The statute site refused my reader.

- An "organisation" includes "any individual", whether or not "resident, or having an office or a place of business, in Singapore" (guidelines, section on organisations, quoting the act's definition).
- Every organisation must comply for "the collection, use and disclosure of personal data in Singapore" (same section).
- The act has no size limit and no commercial test in the parts I read.
- An individual who acts "in a personal or domestic capacity" is excluded. Personal capacity means activities "for his or her own purposes" (same section).
- A service for strangers does not look like a personal purpose. This is my reading, not a ruling.
- **Result:** the act plausibly reaches Suro when a learner in Singapore signs up. The text has no targeting test.
- Whether sign-up by a learner in Singapore counts as collection "in Singapore" is my reading. Not verified.

Extra duties beyond the baseline:

- **Breach notice in 3 calendar days.** Notify the regulator "no later than three (3) calendar days" after you determine that a breach is notifiable (paragraph 20.22).
- A breach is notifiable when it causes significant harm, or when it affects 500 or more individuals (paragraphs 20.15 to 20.21).
- You must assess a suspected breach quickly. The guidelines expect the assessment within 30 calendar days (paragraph 20.4).
- **Public contact.** Publish the business contact information of at least one person who is responsible for compliance (guidelines, citing section 11(3) of the act).
- **Transfer conditions.** Section 26 limits a transfer of personal data to another organisation outside Singapore (paragraph 19.1). I did not read the conditions in detail.
- **Consent rule.** The guidelines have sections on consent, deemed consent, and a legitimate interests exception. I did not read them. Not verified.

### Hong Kong

The statute site and the regulator's site both refused my reader. The points below come from search summaries of the regulator's pages. Treat this section as not verified.

- The regulator says the ordinance applies to a person who controls the data "in or from Hong Kong".
- In a 2020 media response, the regulator says the ordinance has no express application outside Hong Kong ([regulator's media response of 15 April 2020](https://www.pcpd.org.hk/english/news_events/media_enquiry/enquiry_20200415.html), page not read directly).
- **Result:** by that position, the ordinance does not reach a service that is run only from the Philippines.
- The same summaries say that breach notification is voluntary, and that the transfer restriction in section 33 is not in force. Both points come from secondary sources.
- **Extra duty:** none found.

### Japan

Source: [Act on the Protection of Personal Information, government translation](https://www.japaneselawtranslation.go.jp/en/laws/view/4241/en). The translation shows the act as amended by Act No. 37 of 2021.

- The act applies to a business abroad that handles the data of "a person in Japan". The handling must relate to "supplying a good or service to a person in Japan" (Article 171).
- A "business handling personal information" is a person that uses a personal information database "for business" (Article 16(2)).
- So the test has two parts. You must supply the service to a person in Japan, and you must act "for business".
- Whether "for business" covers a free project is not verified.
- **Result:** the act is unlikely to reach Suro unless you offer Suro to people in Japan.

If the act applies, it adds these items:

- Report a leak that is likely to harm individual rights to the regulator (Article 26(1)).
- Do not provide personal data to a third party without prior consent, unless an exception applies (Article 27(1)).
- Article 28 sets further limits on provision to a third party in a foreign country. I did not read all of it.
- Whether an AI provider or a host counts as a "third party" under these articles is not verified.
- I did not check whether the act requires a local representative. Not verified.

Secondary sources report a 2026 amendment, Act No. 56 of 2026, with a start date up to two years later. I did not read it on an official page. Not verified.

### United Arab Emirates

The legislation portal refused my reader. I read the government's summary page.

- The law applies to processing of personal data "inside or outside the country" ([government summary of Federal Decree-Law No. 45 of 2021](https://u.ae/en/about-the-uae/digital-uae/data/data-protection-laws)).
- A search summary of the legislation portal quotes Article 2. It covers a controller "residing outside the State" that processes data "of Data Subjects inside the State" ([portal page](https://uaelegislation.gov.ae/en/legislations/1972), not read directly).
- The same summary lists an exclusion for a person who processes "his/her data for personal purposes". That covers your own data, not data about learners.
- The law came into force on 2 January 2022 (government summary).
- **Result:** by that summary, the law reaches Suro when a learner is in the country. I did not read the text, so this is not verified.
- Financial free zones in Dubai and Abu Dhabi have their own data laws. I did not research them. Not verified.

Extra duties beyond the baseline:

- **Consent is the default basis.** The law "prohibits the processing of personal data without the consent of its owner, except for some cases" (government summary).
- The GDPR treats consent as one of six equal bases. So a build that relies on contract as its basis needs a check against the listed cases.
- Secondary sources say the executive regulations were still not published in mid-2026. Detailed duties wait for them. Not verified.

### Saudi Arabia

Sources: [Personal Data Protection Law, regulator's English text](https://sdaia.gov.sa/en/SDAIA/about/Documents/Personal%20Data%20English%20V2-23April2023-%20Reviewed-.pdf), [Implementing Regulation](https://sdaia.gov.sa/en/SDAIA/about/Documents/ImplementingRegulation.pdf), and the [regulator's guide for controllers and processors](https://dgp.sdaia.gov.sa/wps/wcm/connect/f579bc32-fda8-47bd-bc6f-66b8cb77985c/ENG-Guide+to+the+saudi+PDP+law+for+controllersprocessors.pdf?MOD=AJPERES).

- The law covers processing of data on "individuals residing in the Kingdom by any means from any party outside the Kingdom" (Law, Article 2(1)).
- "Residing" covers citizens, workers, tourists, and visitors, "no matter their nationality or duration of residence" (guide, scenario 2).
- A party outside the Kingdom includes "natural or legal persons". Such a party "is in scope" and must comply (guide, scenario 3).
- The law excludes processing "for purposes that do not go beyond personal or family use" (Law, Article 2(2)).
- Use "for professional, commercial, or non-profit purposes" is not personal or family use (Implementing Regulation, Article 2(3)(b)).
- The law came into force on 14 September 2023. The grace period ended on 14 September 2024 (guide).
- **Result:** the law reaches Suro when a learner resides in the Kingdom. It has no targeting test and no size limit.

Extra duties beyond the baseline:

- **Breach notice to the Saudi regulator.** Notify within 72 hours of becoming aware, if the incident can harm the data or the learner (Implementing Regulation, Article 24(1)). The clock matches the baseline. The recipient is new.
- **Consent is the default basis.** You may not process personal data "without the consent of the Data Subject", except in the cases that the law states (Law, Article 5(1)).
- The cases without consent include processing "in implementation of a previous agreement to which the Data Subject is a party" (Law, Article 6(2)).
- They also include a legitimate interest of the controller, but not for sensitive data (Law, Article 6(4)).
- Whether Suro's terms count as such an agreement is not verified.
- Consent must not be a condition of the service, unless the service is directly related to the processing (Law, Article 7).
- **Documented consent.** A person with full legal capacity must give consent. You must document it so that you can verify it later (Implementing Regulation, Article 11(1)).
- **Transfer conditions.** Article 29 of the Law and a separate transfer regulation set conditions for a transfer outside the Kingdom. I did not read the conditions in detail.
- **Data protection officer.** The law requires one only in three cases, such as large-scale monitoring or core processing of sensitive data (Implementing Regulation, Article 32(1)). The Philippine duty already covers this.
- **Registration.** The regulator sets the rules for a national register of controllers (Implementing Regulation, Article 34). Secondary sources report a registration service for controllers outside the Kingdom, opened in 2026. Whether Suro must register is not verified.
- I found no local representative duty in the law or the regulation. The notice rules mention "the address of its representative, if necessary".
- The regulator's site hosts two English copies of the regulation. I read the copy named `ImplementingRegulation.pdf`.

### United Kingdom

The earlier findings cover Article 3(2), the representative, and the Children's code. These points add to them. The regulator's site refused my reader, so I read the statute site.

- The targeting test is unchanged. The UK GDPR applies to an offer of services to people in the UK, or to monitoring them ([UK GDPR, Article 3(2)](https://www.legislation.gov.uk/eur/2016/679/article/3)).

If the UK GDPR applies, it adds these items to the baseline:

- **Complaint process.** You must help learners to complain to you, for example with an electronic form. You must acknowledge a complaint within 30 days ([Data Protection Act 2018, s. 164A](https://www.legislation.gov.uk/ukpga/2018/12/section/164A)). This section is fully in force from 19 June 2026 (same page).
- **Yearly fee.** A controller must pay a charge to the regulator unless all of its processing is exempt ([Data Protection (Charges and Information) Regulations 2018, reg. 2, current version](https://www.legislation.gov.uk/uksi/2018/480/regulation/2)).
- The exemptions include personal, family, or household affairs, and some not-for-profit bodies ([Schedule, paragraph 2, text as made in 2018](https://www.legislation.gov.uk/uksi/2018/480/schedule/made)). Suro does not clearly fit either one.
- A search summary of the regulator's pages says an overseas controller inside the UK GDPR's scope must pay. Not verified on the page.
- **Cookie rule.** A person "must not store information, or gain access to information stored" on a learner's device. Schedule A1 lists the exceptions ([PECR, reg. 6](https://www.legislation.gov.uk/uksi/2003/2426/regulation/6)). This text dates from 5 February 2026. I did not read Schedule A1.
- **Consent age.** For consent to an online service, the UK age is 13 ([UK GDPR, Article 8(1)](https://www.legislation.gov.uk/eur/2016/679/article/8)). Suro is adults-only, so this does not change the build.

This closes one open point from the earlier findings. The Data (Use and Access) Act 2025 added the complaint process and replaced the cookie rule. I did not review its other changes.

### European Union

The earlier findings cover Article 3(2)(a), the representative, records, and the 72-hour notice. These points add to them.

- Processing the data of a person in the EU "alone is not sufficient" to apply the GDPR. Targeting "must always be present in addition" ([EDPB Guidelines 3/2018, after example 9](https://www.edpb.europa.eu/sites/default/files/files/file1/edpb_guidelines_3_2018_territorial_scope_after_public_consultation_en_1.pdf)).
- Processing the data of EU citizens or residents in a third country does not trigger the GDPR alone. An offer directed at people in the EU does (same guidelines, after example 10).
- The second route is monitoring of behaviour that takes place in the EU (same guidelines, section on Article 3(2)(b)).
- Not every online collection counts as monitoring. The purpose and any later profiling decide it (same guidelines, section on Article 3(2)(b)).
- Whether mastery tracking is "monitoring" of behaviour in the EU is not verified. It only matters for a learner who is in the EU.
- **Result:** the GDPR reaches Suro only if you target people in the EU. A Filipino learner who finds Suro and signs up from the EU does not trigger it alone.
- If you invite Filipinos in a named EU country to use Suro, that can be an offer directed at people in the EU. This is my reading.

If the GDPR applies, these items go beyond a build that only follows its principles:

- **Representative in the EU.** The earlier findings cover this duty and its narrow exemption.
- **Consent age by country.** The default is 16. Each member state may set a lower age, but not below 13 ([GDPR, Article 8(1), original text](https://www.legislation.gov.uk/eur/2016/679/article/8/adopted)). Suro is adults-only, so this does not change the build.
- **Cookie rule.** A separate directive covers storage on a learner's device. I could not read its text. Not verified.

Secondary sources say the proposed GDPR amendments, the "Digital Omnibus", were still in the legislative process in November 2026. Not verified on an official page.

## Point 3: a statement that Suro is for people in the Philippines

The answer depends on the kind of test.

**Targeting tests: the statement helps.** This group is the EU, the UK, and Japan. Canada and Australia use related tests.

- The EDPB gives an example of an app that is "exclusively directed at the U.S. market, evident by the app terms of use". The GDPR does not apply to a tourist who uses it in Europe ([EDPB Guidelines 3/2018, example 10](https://www.edpb.europa.eu/sites/default/files/files/file1/edpb_guidelines_3_2018_territorial_scope_after_public_consultation_en_1.pdf)).
- So the terms of use are evidence of whom you target. A sign-up confirmation adds a record for each learner.
- This example is about the GDPR only. I apply it to the UK, Japan, Canada, and Australia by inference. Not verified for those four.
- The statement is evidence only. Your conduct must match it. An invitation to learners in a named foreign country can outweigh the terms.
- In the first test, a learner who works abroad may sign up. One such learner does not show targeting. A group that you invite can.

**Location tests: the statement does not change the law's reach.** This group is Saudi Arabia, the United Arab Emirates, and Singapore.

- These laws apply when you process the data of a person who is there. They do not ask whom you target.
- A statement cannot change where a learner is. It can only reduce how many learners abroad sign up.
- A learner who confirms "I am in the Philippines" from Riyadh is still a person who resides in the Kingdom.
- The confirmation is still useful. It shows that you did not seek those learners. I found no text that gives it legal effect under these three laws.
- One option is a confirmation that blocks sign-up when the answer is not the Philippines. It lowers the number of learners abroad.
- A block that rests on the learner's own answer has the same gap. A false answer still leaves the learner abroad. This is my reading.

**Business tests: the statement is not needed.** California's CCPA, Australia, and Canada exclude Suro for other reasons.

**The Philippine act follows the learner.** It applies to processing outside the Philippines that "relates to personal information about a Philippine citizen or a resident" ([RA 10173, Sec. 6(a)](https://privacy.gov.ph/data-privacy-act/)). So a Filipino learner abroad keeps every Philippine right.

## Point 4: what the Philippine act requires beyond the GDPR standard

The earlier findings name registration, the breach notice, and age and education as sensitive data. All three are confirmed. The full list has nine items.

1. **Registration or a sworn declaration.** I know of no general registration duty in the GDPR. I did not check this against the full text. The Philippine rules require registration in set cases, or a sworn declaration ([NPC Circular 2022-04, Sec. 5 and 6](https://privacy.gov.ph/wp-content/uploads/2023/05/Circular-2022-04-1.pdf)). A system with automated decision-making or profiling must register "in all instances" (Sec. 5(A)).
2. **An accountable person at any size.** Every controller must designate an accountable individual ([RA 10173, Sec. 21(b)](https://privacy.gov.ph/data-privacy-act/); [IRR, Sec. 26(a)](https://privacy.gov.ph/implementing-rules-regulations-data-privacy-act-2012/)). The GDPR requires a data protection officer only in set cases ([GDPR, Article 37(1)](https://www.legislation.gov.uk/eur/2016/679/article/37/adopted)).
3. **A 72-hour notice to learners too.** You must notify the commission "and affected data subjects" within 72 hours ([IRR, Sec. 38(a)](https://privacy.gov.ph/implementing-rules-regulations-data-privacy-act-2012/)). The GDPR's 72-hour clock applies to the regulator only. Learners get a notice only when a high risk is likely ([GDPR, Article 34(1)](https://www.legislation.gov.uk/eur/2016/679/article/34/adopted)).
4. **A different breach trigger.** Notice is due when an unauthorized person acquires sensitive data, or data that enables identity fraud. A real risk of serious harm must also exist ([RA 10173, Sec. 20(f)](https://privacy.gov.ph/data-privacy-act/)).
5. **A yearly incident report.** The commission still runs this duty. A 2026 advisory extends the period to submit reports for 2025 ([NPC advisories and circulars list, Advisory 2026-03](https://privacy.gov.ph/pips-and-pics/advisories-circulars/)). The earlier findings cite the rule.
6. **A wider list of sensitive data.** The list has age, marital status, education, color, and government-issued numbers such as social security numbers. It also has records of offences and court proceedings ([RA 10173, Sec. 3(l)](https://privacy.gov.ph/data-privacy-act/)). The GDPR's special categories do not list age, marital status, or education ([GDPR, Article 9(1)](https://www.legislation.gov.uk/eur/2016/679/article/9/adopted)).
   - Processing of sensitive data is prohibited unless a listed case applies. The first case is consent "specific to the purpose prior to the processing" ([RA 10173, Sec. 13(a)](https://privacy.gov.ph/data-privacy-act/)).
   - The cases that I read in Sec. 13 do not include a contract with the learner. The GDPR allows contract as a basis ([GDPR, Article 6(1)(b)](https://www.legislation.gov.uk/eur/2016/679/article/6/adopted)).
   - So if mastery records or age are sensitive data, a contract basis is not enough. The earlier findings cover this open question.
7. **Rights that pass to heirs.** The "lawful heirs and assigns" of a learner may use the learner's rights after death or incapacity ([RA 10173, Sec. 17](https://privacy.gov.ph/data-privacy-act/)). I found no matching rule in the GDPR articles that I read.
8. **Prison terms.** Penalties include prison. A combination of offences carries 3 to 6 years ([RA 10173, Sec. 33](https://privacy.gov.ph/data-privacy-act/)). The commission also has guidelines on administrative fines, Circular 2022-01 ([list](https://privacy.gov.ph/pips-and-pics/advisories-circulars/)). I did not read that circular.
9. **Reach that follows citizens.** The act covers processing abroad about a Philippine citizen or resident ([RA 10173, Sec. 6(a)](https://privacy.gov.ph/data-privacy-act/)). The GDPR's test for controllers abroad follows where the person is, not citizenship (EDPB Guidelines 3/2018).

Three smaller differences:

- A processor contract must state "the geographic location of the processing" ([IRR, Sec. 44(a)](https://privacy.gov.ph/implementing-rules-regulations-data-privacy-act-2012/)).
- The rules list notification of automated decision-making as a separate requirement ([IRR, Sec. 46](https://privacy.gov.ph/implementing-rules-regulations-data-privacy-act-2012/)).
- The commission issued updated guidelines on privacy impact assessments, Circular 2026-01 ([list](https://privacy.gov.ph/pips-and-pics/advisories-circulars/)). I did not read them.

One open point from the earlier findings stays open. The older rule exempts a controller with fewer than 250 persons unless processing "is not occasional" ([IRR, Sec. 47](https://privacy.gov.ph/implementing-rules-regulations-data-privacy-act-2012/)). Circular 2022-04, Sec. 5 does not repeat that phrase. I found no text that says which one governs.

## What this means for Suro

These are findings and options. A later ticket with the owner decides.

1. Keep the statement in the terms and the confirmation at sign-up. They are the main evidence under the targeting tests.
2. Decide whether the confirmation blocks a learner who is abroad. A block lowers the exposure under the location tests. It does not remove it.
3. If learners abroad may sign up, add foreign regulators to the breach plan. Singapore's 3-day limit is the shortest.
4. Record consent in a way that you can verify later. This meets the Philippine and Saudi rules together.
5. Do not invite learners in a named foreign country. An invitation can turn a targeting test against you.
6. Review this file if Suro ever takes money. The Canadian, Australian, and Californian results depend on Suro being non-commercial.

## Sources

All sources read on 2026-11-30. "Secondary" marks a source that is not the law or the regulator.

United States and California:

- FTC Act, 15 U.S.C. 45: <https://www.govinfo.gov/link/uscode/15/45?type=usc&year=mostrecent&link-type=html>
- FTC Act, 15 U.S.C. 44: <https://www.govinfo.gov/link/uscode/15/44?type=usc&year=mostrecent&link-type=html>
- CCPA statute copy, California Privacy Protection Agency: <https://cppa.ca.gov/regulations/pdf/ccpa_statute.pdf>
- CCPA adjusted amounts, California Privacy Protection Agency: <https://cppa.ca.gov/regulations/cpi_adjustment.html>
- California Attorney General, CCPA page: <https://oag.ca.gov/privacy/ccpa>
- California Attorney General, breach reporting page: <https://oag.ca.gov/privacy/databreach/reporting>

Canada:

- PIPEDA, full text: <https://laws-lois.justice.gc.ca/eng/acts/P-8.6/FullText.html>
- Regulator's summary of PIPEDA: <https://www.priv.gc.ca/en/privacy-topics/privacy-laws-in-canada/the-personal-information-protection-and-electronic-documents-act-pipeda/pipeda_brief/>
- Regulator's interpretation bulletin on commercial activity: <https://www.priv.gc.ca/en/privacy-topics/privacy-laws-in-canada/the-personal-information-protection-and-electronic-documents-act-pipeda/pipeda-compliance-help/pipeda-interpretation-bulletins/interpretations_03_ca/>
- Regulator's findings 2026-004: <https://www.priv.gc.ca/en/opc-actions-and-decisions/investigations/investigations-into-businesses/2026/pipeda-2026-004/>

Australia:

- Privacy Act 1988, compilation of 4 June 2026: <https://www.legislation.gov.au/C2004A03712/2026-06-04/2026-06-04/text/original/epub/OEBPS/document_1/document_1.html>
- Regulator's APP guidelines, Chapter B: <https://www.oaic.gov.au/privacy/australian-privacy-principles/australian-privacy-principles-guidelines/chapter-b-key-concepts>

Singapore:

- Regulator's Advisory Guidelines on Key Concepts, revised 29 April 2026: <https://www.pdpc.gov.sg/-/media/files/pdpc/pdf-files/advisory-guidelines/ag-on-key-concepts/advisory-guidelines-on-key-concepts-in-the-pdpa-17-may-2022.pdf>

Hong Kong:

- Regulator's media response of 15 April 2020, read through a search summary only: <https://www.pcpd.org.hk/english/news_events/media_enquiry/enquiry_20200415.html>

Japan:

- Act on the Protection of Personal Information, government translation: <https://www.japaneselawtranslation.go.jp/en/laws/view/4241/en>

United Arab Emirates:

- Government summary of the data protection law: <https://u.ae/en/about-the-uae/digital-uae/data/data-protection-laws>
- Legislation portal, Federal Decree-Law No. 45 of 2021, read through a search summary only: <https://uaelegislation.gov.ae/en/legislations/1972>

Saudi Arabia:

- Personal Data Protection Law, regulator's English text: <https://sdaia.gov.sa/en/SDAIA/about/Documents/Personal%20Data%20English%20V2-23April2023-%20Reviewed-.pdf>
- Implementing Regulation and transfer regulation: <https://sdaia.gov.sa/en/SDAIA/about/Documents/ImplementingRegulation.pdf>
- Regulator's guide for controllers and processors, version 1.0: <https://dgp.sdaia.gov.sa/wps/wcm/connect/f579bc32-fda8-47bd-bc6f-66b8cb77985c/ENG-Guide+to+the+saudi+PDP+law+for+controllersprocessors.pdf?MOD=AJPERES>

United Kingdom:

- UK GDPR, Article 3: <https://www.legislation.gov.uk/eur/2016/679/article/3>
- UK GDPR, Article 8: <https://www.legislation.gov.uk/eur/2016/679/article/8>
- Data Protection Act 2018, s. 164A: <https://www.legislation.gov.uk/ukpga/2018/12/section/164A>
- Data Protection (Charges and Information) Regulations 2018, reg. 2, current version: <https://www.legislation.gov.uk/uksi/2018/480/regulation/2>
- Same regulations, Schedule, text as made in 2018: <https://www.legislation.gov.uk/uksi/2018/480/schedule/made>
- Privacy and Electronic Communications Regulations 2003, reg. 6: <https://www.legislation.gov.uk/uksi/2003/2426/regulation/6>

European Union:

- EDPB Guidelines 3/2018 on territorial scope: <https://www.edpb.europa.eu/sites/default/files/files/file1/edpb_guidelines_3_2018_territorial_scope_after_public_consultation_en_1.pdf>
- GDPR, Articles 6, 8, 9, 34, and 37, original EU text on the UK statute site: <https://www.legislation.gov.uk/eur/2016/679/article/8/adopted> (replace `8` with the article number)

Philippines:

- RA 10173, Data Privacy Act of 2012: <https://privacy.gov.ph/data-privacy-act/>
- Implementing Rules and Regulations: <https://privacy.gov.ph/implementing-rules-regulations-data-privacy-act-2012/>
- NPC Circular 2022-04, registration: <https://privacy.gov.ph/wp-content/uploads/2023/05/Circular-2022-04-1.pdf>
- NPC advisories and circulars list: <https://privacy.gov.ph/pips-and-pics/advisories-circulars/>

Secondary sources and pages read only through a search summary:

I read each of these as a search summary only. Each point that rests on them is in "Not verified".

- Secondary, UAE executive regulations and the new federal authority: <https://www.morganlewis.com/pubs/2026/06/uae-establishes-federal-authority-for-artificial-intelligence-and-data>
- Secondary, UAE practice guide: <https://practiceguides.chambers.com/practice-guides/tmt-2026/uae/trends-and-developments>
- Secondary, Saudi registration for controllers abroad: <https://www.clydeco.com/es/insights/2026/10/sdaia-opens-controller-registration-for-overseas-o>
- Secondary, Saudi register rules: <https://twobirds.com/en/insights/2024/saudi-arabia-qualified-obligation-on-data-controllers-to-register-with-data-protection-authority>
- Secondary, Japanese 2026 amendment: <https://www.pwc.com/jp/en/knowledge/news/legal-news/legal-20260827-6.html>
- Secondary, Japanese 2026 amendment: <https://www.aoshearman.com/en/insights/ao-shearman-on-data/amendments-to-the-act-on-the-protection-of-personal-information-promulgated>
- Secondary, Japanese 2026 amendment start date: <https://oneasia.legal/en/7185>
- Secondary, EU Digital Omnibus, Council position: <https://www.lewissilkin.com/insights/2026/11/09/digital-rulebook-simplification-of-eu-data-protection-and-cyber-rules-102o7e4>
- European Parliament legislative train page, EU Digital Omnibus, search summary only: <https://www.europarl.europa.eu/legislative-train/theme-a-new-plan-for-europe-s-sustainable-prosperity-and-competitiveness/file-digital-package>
- Secondary, Hong Kong breach notification and section 33: <https://uppersetup.com/en/blog/pdpo-cap-486-in-2026-the-reform-that-never-came-and>
- Hong Kong regulator, investigation report on control "in or from" Hong Kong, search summary only: <https://www.pcpd.org.hk/english/enforcement/commissioners_findings/investigation_reports/files/Yahoo_e.pdf>
- Hong Kong regulator, media statement of 18 October 2019, search summary only: <https://www.pcpd.org.hk/english/news_events/media_statements/press_20191018.html>
- Hong Kong regulator, newsletter of February 2026, search summary only: <https://www.pcpd.org.hk/misc/dpoc/newsletter195.html>
- UK regulator, guide to the data protection fee, search summary only: <https://ico.org.uk/for-organisations/data-protection-fee/data-protection-fee/>
- UK regulator, disclosure on who pays the fee, search summary only: <https://ico.org.uk/media2/migrated/4032288/ic-348899-x2d6-disclosure.pdf>
- UK regulator, note on territorial scope, search summary only: <https://ico.org.uk/media2/migrated/4031113/ic-327905-y2y5-knowledge-hub-territorial-scope.pdf>
- Canadian regulator, other findings on foreign organizations, search summary only: <https://www.priv.gc.ca/en/opc-actions-and-decisions/investigations/investigations-into-businesses/2015/pipeda-2015-002/>
- Australian regulator, older versions of Chapter B, search summary only: <https://www.oaic.gov.au/__data/assets/pdf_file/0003/1200/app-guidelines-chapter-b-v1.3.pdf>

## Not verified

Pages that refused my reader:

- The California legislature's code site. So the texts of the online privacy policy act and the breach act, Civil Code 1798.82(a), are not read.
- The Singapore statute site. I read the act through the regulator's guidelines, which quote it.
- The Hong Kong statute site and the Hong Kong regulator's site. The whole Hong Kong section rests on search summaries.
- The UAE legislation portal. The wording of Article 2 rests on a search summary.
- The UK regulator's site. So its guidance on the fee, on cookies, and on the 2025 act is not read.
- The EU law site. I read the GDPR articles on the UK statute site, and Article 3 through the EDPB guidelines.
- The Japanese regulator's site, which failed with a certificate error.
- The Australian regulator's page on small business.

Points that no official page confirmed:

- Whether a free project with no revenue acts "in commerce" under the FTC Act.
- Whether Suro is a "commercial" website under California's online privacy policy act.
- Whom California's breach act covers, and its time limit.
- The privacy laws of US states other than California.
- Whether a free side project is a "commercial activity" under the Canadian act. The result above is my reading.
- The provincial acts of Alberta, British Columbia, and Quebec.
- Whether a free side project is a "business" under the Australian act.
- The details of Australia's breach notification scheme. They only matter if the act applies.
- Whether sign-up by a learner in Singapore is collection "in Singapore".
- Whether one person who runs a free service acts in a "personal capacity" under the Singapore act. My reading is no.
- The conditions for a transfer out of Singapore under section 26.
- The current status of Hong Kong's breach notification and section 33.
- Whether "for business" in the Japanese act covers a free project.
- Whether an AI provider or a host is a "third party" under Articles 27 and 28 of the Japanese act.
- The content and start date of the Japanese 2026 amendment.
- The exact wording of Article 2 of the UAE law, and its list of cases that need no consent.
- Whether the UAE executive regulations are published, and what they require.
- The data laws of the financial free zones in Dubai and Abu Dhabi.
- Whether a controller outside Saudi Arabia must register with the Saudi regulator.
- The conditions for a transfer out of Saudi Arabia.
- Whether the Saudi and UAE laws apply to a learner who only visits for a short time. The Saudi guide says visitors count.
- Whether an overseas controller must pay the UK fee. A search summary of the regulator's pages says yes.
- The exceptions in Schedule A1 of the UK cookie rule.
- The other changes of the UK Data (Use and Access) Act 2025.
- The text of the EU directive on storage on a device.
- Whether mastery tracking is "monitoring" under GDPR Article 3(2)(b).
- The status of the EU Digital Omnibus.
- Whether a terms statement has legal effect under the Saudi, UAE, or Singapore laws. I found no text on this.
- Whether a terms statement counts as evidence under the UK, Japanese, Canadian, and Australian tests. Only the EDPB example supports it, for the GDPR.
- The consent rule of the Singapore act and its exceptions.
- Whether Suro's terms are a "previous agreement" under Article 6(2) of the Saudi law.
- Whether the Japanese act requires a local representative.
- Whether any law in this research requires data to stay in the country. I did not read the Saudi, Singapore, or UAE transfer conditions.
- Whether the GDPR has no general registration duty and no rule on heirs. I did not check the full text.
- Whether the 2018 Schedule of exemptions from the UK fee is still current.
- The contents of NPC Circular 2022-01 on fines and NPC Circular 2026-01 on privacy impact assessments.
- Whether the "not occasional" test in IRR Sec. 47 still applies next to NPC Circular 2022-04.
- Whether a free side project is "operated for commercial purposes" under COPPA. The earlier findings left this open, and it stays open.
- Whether sending a material to an AI provider removes the Australian small business exemption under s 6D(4)(c).
