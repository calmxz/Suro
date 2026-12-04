# Philippine privacy duties: registration, sensitive data, a breach, and the accountable person

**These findings are not legal advice.** They report what the act, its rules, and the National Privacy Commission (NPC) say in their own published texts. Before you rely on a finding, ask a lawyer who practices Philippine privacy law.

- Research date: 2026-12-04.
- Question: issue 44. What does the Philippine Data Privacy Act require of Suro on registration, sensitive data, a leak of learner data, and the accountable person?
- This file builds on two earlier findings files: `docs/research/duties-to-users.md` and `docs/research/privacy-laws-beyond-gdpr.md`, each on its own research branch. It does not repeat them.
- Method: each claim cites the section that owns it. Every quote comes from a page or a file on the NPC website.
- In this file, "you" means the person who runs Suro.

Terms in this file:

- "The act" is Republic Act No. 10173. "The IRR" is its Implementing Rules and Regulations.
- "Controller" is the law's "personal information controller" (PIC). You are the controller of Suro.
- "Breach" is the law's word for what the ticket calls a leak.
- "Data protection officer" (DPO) is the NPC's name for the accountable person.
- "The registration system" is the NPC Registration System (NPCRS). "The breach system" is the Data Breach Notification Management System (DBNMS).

Which texts are current:

- I read the NPC's list of circulars on the research date. The newest circulars are 2026-01 and 2026-02.
- By their titles, no later circular replaces the rules on registration, breaches, fines, or consent. Those rules are Circulars 2022-04, 16-03, 2022-01, and 2023-04.
- NPC texts from 2026 cite Circulars 16-03, 2022-01, and 2022-04 as rules in force.
- Circular 2026-01 replaces the older advisory on privacy impact assessments. It also changes parts of the security circular, 2023-06.
- Circular 2026-02 is about identity checks for discounts and similar privileges. Suro does no such check.

How firm each finding is:

- **Firm**: an official text says it directly.
- **Likely**: the words of an official text fit Suro, but no NPC text applies them to a service like Suro.
- **Open**: no official text that I found decides the point.

## Short answer

**Breach notification and size.** The duty to notify the NPC does not depend on the size of the controller. It depends on the kind of data, on who got it, and on the harm. A one-person, free service with 20 learners has the duty.

Two facts are true on the research date and can change:

- The registration system is closed "until further notice". The NPC accepts no registration and no sworn declaration now.
- The breach system is also closed. The NPC takes breach notices by email, on a set form. The duty to notify stays in force.

| Point | What the law requires of Suro | How firm |
| --- | --- | --- |
| 1. Register or declare | You must do one of two things: register, or file a notarized sworn declaration. No size exempts you from both. | Firm |
| 1. Mastery record as profiling | The definition of "profiling" fits a mastery record. If it is profiling, you must register "in all instances". | Likely |
| 1. The "not occasional" test | The current circular leaves the test out. No NPC text says in plain words that the test is gone. | Likely |
| 1. How a private person registers | The steps are online only. The circular lists no papers for a private person with no business registration. | Open |
| 1. Penalty for no registration | A fine of PHP 50,000 to PHP 200,000, and possible orders to stop processing. I found no prison term for this. | Firm |
| 2. Mastery record as "education" | An NPC opinion treats records of a learner's academic performance as sensitive. That opinion is about a school. | Likely |
| 2. "Confirmed adult" mark as "age" | No NPC text decides it. | Open |
| 2. Valid consent | A clear action by the learner, proof that you can show later, and withdrawal that is as easy as consent. | Firm |
| 3. Breach notification and size | The duty applies at any size. Three conditions about the data and the harm trigger it. | Firm |
| 3. Trigger and deadlines | The same trigger applies to the NPC and to the learners. You notify both within 72 hours. | Firm |
| 3. Yearly incident report | Every controller sends it, with or without incidents, and with or without registration. | Firm |
| 4. The accountable person | You are your own data protection officer. Publish that officer's contact details. The name can wait for a request. | Firm for the officer. Open for the controller's own name. |

## Point 1: registration

### You must register or file a sworn declaration

[NPC Circular 2022-04](https://privacy.gov.ph/wp-content/uploads/2023/05/Circular-2022-04-2.pdf) gives every controller two paths and no third one.

Registration is mandatory in the cases of Sec. 5:

> A PIC or PIP that employs two hundred fifty (250) or more persons, or those processing sensitive personal information of one thousand (1,000) or more individuals, or those processing data that will likely pose a risk to the rights and freedoms of data subjects shall register all Data Processing Systems.

Sec. 5(A) adds a case with no number in it:

> A Data Processing System processing personal or sensitive personal information involving automated decision-making or profiling shall, in all instances, be registered with the Commission.

A controller outside those cases can register by choice. If it does not, Sec. 6 applies:

> A PIC or PIP who does not fall under mandatory registration and does not undertake voluntary registration shall submit a sworn declaration (see Annex 1).

**Does this apply to a one-person, free service with 20 learners?** Yes. The circular applies to "any natural or juridical person in the government or private sector processing personal data and operating in the Philippines" (Sec. 1). Suro is below the two numbers in Sec. 5. So the choice between the two paths depends on profiling and on risk.

The sworn declaration is not a safe default. In [Annex 1](https://privacy.gov.ph/wp-content/uploads/2023/05/Circular-2022-04-Annex-1-1.pdf), you swear that the controller:

> does not process any information likely to pose a risk to the rights and freedoms of data subjects including [...] any other case where an imbalance exists in the relationship between a data subject and a PIC or PIP, especially those involving automated decision-making or profiling

The NPC does not let you change those words. Its [FAQ](https://privacy.gov.ph/pips-and-pics/faqs/) asks whether a controller may edit or remove recitals in Annex 1. The answer is "NO". The same FAQ says that the NPC issues no certificate of exemption. It says that Annex 1 "merely signifies that the organization is claiming that it is not covered by mandatory registration".

**The registration system is closed now.** The NPC [home page](https://privacy.gov.ph/) carries an advisory. I read it on 2026-12-04:

> While the NPCRS remains unavailable, the filing of registration application, exemption for registration, and request for account amendment and retrieval shall be temporarily suspended.

The advisory also says that submissions "through email, personal filing, ordinary mail, or any other modes of submission shall not be entertained". The advisory carries no date and no end date. It does not say what a new controller must do about the 20-day period of Sec. 7.

### Is a mastery record "profiling" or "automated decision-making"?

The circular defines both terms.

Profiling, Sec. 2(L):

> any form of automated processing of data consisting of the use of personal data, such as an individual's economic situation, political or religious beliefs, behavioral or marketing activities, personal preferences, electronic communication data, location data, and financial data, among others, in order to evaluate, analyze, or predict his or her performance, qualities, and behavior, among others

Automated decision-making, Sec. 2(A):

> a wholly or partially automated processing operation that can make decisions using technological means totally independent of human intervention; automated decision-making often involves profiling

How the words fit Suro:

- Suro judges each answer by software and keeps a mastery record for each concept.
- That is automated processing of a learner's data to "evaluate" the learner's "performance". The words of Sec. 2(L) fit.
- The listed kinds of data end with "among others". So the list does not limit the definition.
- Sec. 5(A) has no test of harm or of importance. It says "in all instances".
- For automated decision-making, the circular does not say what counts as a "decision". A judged answer may or may not be one.
- A different duty has a higher bar. [IRR Sec. 48](https://privacy.gov.ph/implementing-rules-regulations-data-privacy-act-2012/) requires a separate notice to the NPC in one case only. Automated processing must be "the sole basis for making decisions" about a person. The decision must be one that "would significantly affect the data subject".

I found no NPC circular, advisory, or opinion that applies the definition to a tutor or to a learning record. So the finding is "likely", not "firm".

If the mastery record is profiling, three duties follow:

1. Registration is mandatory at any size (Sec. 5(A)).
2. The registration record must describe the profiling. It must state the lawful basis, the consent form, the retention period, and the "methods and logic utilized for automated processing" (Sec. 26).
3. You must tell learners about the profiling before their data enters Suro. The earlier findings cover this duty.

### Does the "not occasional" test still apply?

The test is still in the text of the rules. [IRR Sec. 47](https://privacy.gov.ph/implementing-rules-regulations-data-privacy-act-2012/) exempts a controller with fewer than 250 persons unless, among other cases, "the processing is not occasional".

The current circular leaves the test out. These texts show it:

- The older circular listed the test as its own case for registration ([NPC Circular 17-01](https://privacy.gov.ph/wp-content/uploads/2022/01/NPC_Circular-17-01-Registration_final.pdf), Sec. 5(D)).
- Circular 2022-04, Sec. 5 lists three cases. The test is not one of them.
- Circular 2022-04, Sec. 40 says that it "supersedes in its entirety NPC Circular No. 17-01". It adds that IRR provisions "contrary to or inconsistent with" the circular "are deemed repealed or modified accordingly".
- Annex 1 lists the reasons for exemption. The test is not in the list.
- The NPC FAQ, updated on 5 January 2026, lists the cases for mandatory registration. The test is not in the list.
- [Advisory Opinion 2026-004](https://privacy.gov.ph/wp-content/uploads/2026/06/NPC-Advisory-Opinion-2026-004.pdf) restates Sec. 5 in May 2026 with the same three cases.

Two texts point the other way:

- A "whereas" clause at the start of Circular 2022-04 still recites the test.
- The NPC's own [annotated copy of the IRR](https://privacy.gov.ph/wp-content/uploads/2023/06/IRR_RA-10173-as-amended.pdf) keeps Sec. 47 unchanged. Its footnote on the test points to the appendix of Circular 17-01, which no longer applies.

My reading is that the NPC no longer uses the test for registration. No NPC text says so in plain words.

**The answer changes little for Suro.** Under the old test, Suro's processing would not be occasional. An NPC opinion said that "any processing integral to the core activities of the PIC will not be considered occasional" ([Advisory Opinion 2017-34](https://privacy.gov.ph/wp-content/uploads/2022/01/NPC_AdvisoryOpinionNo._2017-034.pdf)). So the old test would require registration. Without the test, the profiling question decides.

### How a private person registers

**The steps** (Circular 2022-04, Sec. 8, 9, 11, and 12, and the NPC FAQ):

1. Create an account on the registration system.
2. Enter the name and the contact details of the data protection officer.
3. Enter an email address that is only for the data protection officer role.
4. Enter the name and the contact details of the head of the organization.
5. Describe each system that processes personal data.
6. Identify each web or mobile application that the public can use.
7. State any profiling or automated decision-making.
8. Download the application form that the system makes.
9. Sign the form before a notary public.
10. Upload the notarized form and the supporting papers.
11. Correct any gap within five days of the NPC's notice.
12. Pay the fee after approval.
13. Download the certificate and the seal.

Paper filing is not allowed: "Registration through physical submission of requirements is not allowed" (Sec. 9).

**What each system description must contain** (Sec. 12(B)):

- the name of the system, the lawful basis, and the purposes,
- whether a service provider processes the data, with that provider's name and contact details,
- the kinds of learners and the kinds of data,
- the recipients,
- the security measures,
- how you collect, keep, and delete data,
- whether data leaves the Philippines, and
- any data sharing agreement.

**The gap for a private person.** Sec. 11 lists the supporting papers for each kind of registrant. The list has government agencies, corporations, one person corporations, partnerships, sole proprietorships, and foreign entities. A sole proprietorship needs a "DTI Certificate of Registration" and a "valid business permit". The list has no entry for a private person with no business registration.

The circular has one route for a single person, the "Individual Professional". Sec. 2(I) defines the term as "individuals who are self-employed and who derive income practicing their professions". A free service earns no income. So the words do not fit Suro on their face. I found no NPC text on a private person who runs a free service.

**The cost.** [NPC Circular 2023-01](https://privacy.gov.ph/wp-content/uploads/2023/05/Schedule-of-Fees-and-Charges-of-the-National-Privacy-Commission.pdf) sets the fees:

| Registrant | First registration | Yearly renewal |
| --- | --- | --- |
| "Individual/Professional" | PHP 500 | PHP 350 |
| Organization in a municipality | PHP 500 | PHP 350 |
| Organization in a city, province, or region | PHP 1,000 | PHP 500 |
| National or multinational organization | PHP 2,500 | PHP 1,000 |

A notary's fee comes on top. The NPC does not set it. Which row applies to a private person is not verified.

**What you must appoint.** You must have a data protection officer. A single person fills the role: "An individual PIC or PIP shall be a de facto DPO" ([NPC Advisory 2017-01](https://privacy.gov.ph/wp-content/uploads/2022/01/NPC-Advisory-2017-01-sgd.pdf)). The officer needs a dedicated email address. It must be "separate and distinct from the personal and work e-mail" of the person (Circular 2022-04, Sec. 8).

**What you must publish.** A registered controller must show the Seal of Registration on its main website. The seal must be "a clickable link leading to the privacy notice" or "displayed directly on the privacy notice page" (Sec. 32). The seal's QR code shows the "Name of the PIC or PIP", the registered officer email, and the validity (Sec. 30).

**How long it takes.** The circular sets these periods:

- Register within 20 days after a new system starts (Sec. 7).
- Correct a gap within five days of notice (Sec. 9(F)).
- The certificate is valid for one year (Sec. 14).
- Renew in the 30 days before the certificate ends (Sec. 18).
- Report a change of name or address within 30 days, and any other change within 10 days (Sec. 16).

The NPC publishes no time for its own review. Its home page says that processing "is currently experiencing delays". The system is now closed.

**How the sworn declaration works**, if that path applies:

- The form is Annex 1. You sign it before a notary public.
- It states an office address, the officer's name, the officer's email address, and a contact number.
- You must file a new one within 10 days if those details change.
- You must register within 20 days if the sworn facts stop being true.
- You do not renew it while your circumstances stay the same (NPC FAQ).
- It does not exempt you from the act. The FAQ says that a controller that files Annex 1 "must still adhere" to the act, the IRR, and the NPC's circulars.

### The penalty for not registering

- A controller under mandatory registration that does not register "shall be subject to the corresponding fine" (Circular 2022-04, Sec. 20).
- The fine is "not less than Fifty Thousand Pesos (Php 50,000) but not exceeding Two Hundred Thousand Pesos (Php 200,000)". The source is [NPC Circular 2022-01](https://privacy.gov.ph/wp-content/uploads/2022/08/NPC-CIRCULAR-NO.-2022-01-GUIDELINES-ON-ADMINISTRATIVE-FINES-dated-08-AUGUST-2022-w-SGD.pdf), Sec. 2, "Other infractions". The infraction reads:

  > The failure to register the true identity or contact details of the PIC, the data processing system, or information on automated decision making


- The NPC can also issue compliance orders, cease and desist orders, and temporary or permanent bans on processing (Circular 2022-04, Sec. 37).
- A failure to disclose profiling in the registration record can bring a cease and desist order (Sec. 38).
- A failure to obey an NPC order adds a fine of up to PHP 50,000 (Circular 2022-01, Sec. 2).
- The NPC imposes a fine only after notice and a hearing (Circular 2022-01, Sec. 4).

**Does this apply to a one-person, free service with 20 learners?** Yes. The fines circular covers "any natural or juridical person processing personal data". The fixed range of PHP 50,000 to PHP 200,000 does not scale with income or size.

The act's criminal penalties, in Sec. 25 to 33, do not list a failure to register. Sec. 37 of Circular 2022-04 limits "registration requirements" to mandatory registration, updates, and renewal. So I found no stated fine for a missing sworn declaration alone.

## Point 2: sensitive data

### Is a mastery record "education"?

The act lists sensitive personal information. One item is personal information "about an individual's health, education, genetic or sexual life" ([RA 10173, Sec. 3(l)(2)](https://privacy.gov.ph/data-privacy-act/)). The act does not define "education".

An NPC opinion from December 2025 applies the word to records of a learner's performance. [Advisory Opinion 2025-017](https://privacy.gov.ph/wp-content/uploads/2026/01/NPC-Advisory-Opinion-No.-2025-017_Redactedv2.pdf) is about a school's records of one child:

> The records you described, such as grade breakdowns, examinations and quizzes, performance evaluations and rubrics, and teacher comments, clearly relate to the academic performance and education of an identifiable learner. They are therefore personal data, more specifically, considered as sensitive personal information within the meaning of the DPA.

How this fits Suro:

- A judged answer is close to a graded quiz. A mastery record is close to a performance evaluation.
- Both relate to what an identified learner knows. That is the reason the opinion gives.
- The opinion is about a school. Suro is not a school.
- An advisory opinion is guidance on one set of facts. The opinion says that it "is not intended to adjudicate the rights and obligations of the parties involved".

So the finding is "likely". I found no NPC text about a tutor outside a school.

**Does this apply to a one-person, free service with 20 learners?** Yes. The definition in Sec. 3(l) has no size test. The act applies "to any natural and juridical person involved in personal information processing" (Sec. 4).

A material is a separate risk. A learner can upload a material that holds sensitive data about the learner or about other people.

If a mastery record is sensitive, these rules follow:

- You need a ground from Sec. 13 of the act. For Suro, that ground is consent that is "specific to the purpose prior to the processing" (Sec. 13(a)).
- A breach of mastery records meets the first of the three conditions for notification. See point 3.
- The count toward the 1,000-person registration number starts. Suro has 20 places, so the number is far away.

### Is a "confirmed adult" mark "age"?

The act lists personal information "about an individual's race, ethnic origin, marital status, age, color" as sensitive (RA 10173, Sec. 3(l)(1)). The act does not define "age". It does not say whether a yes-or-no fact about age counts.

I found one NPC text that is near the point. [Advisory Opinion 2017-63](https://privacy.gov.ph/wp-content/uploads/2022/01/NPC_AdvisoryOpinionNo._2017-063.pdf) says that a birthday with only the month and the day is personal information. It says that this birthday is not sensitive personal information. A birthday with no year does not show a person's age. So the opinion does not decide Suro's case.

How the words fit Suro:

- A "confirmed adult" mark shows that the learner is 18 or older. That is a fact about the learner's age.
- The mark shows no exact age and no birth date.
- Suro admits only adults. So each account already implies the same fact.

The finding is "open". No official text that I found decides it.

### What valid consent needs

The earlier findings list the rules of [NPC Circular 2023-04](https://privacy.gov.ph/wp-content/uploads/2023/11/NPC-Circular-No.-2023-04_Guidelines-on-Consent_07Nov2023.pdf). This section adds the texts on form, record, and withdrawal. It tests your plan against them. Your plan is a checkbox that is separate from the terms, with a stored version and date.

**Form.**

- The act requires a "freely given, specific, informed indication of will". It adds that consent "shall be evidenced by written, electronic or recorded means" (RA 10173, Sec. 3(b)).
- The circular requires "a clear assenting action" (Sec. 10). It adds that "non-response or implied consent does not constitute valid consent" (Sec. 10(A)).
- The three kinds of evidence are equal: "There is no preference among the different formats" (Sec. 11). An electronic checkbox is one of them.
- A checkbox that the learner ticks is a clear action. A checkbox that is already ticked is not an action by the learner. This second point is my reading of Sec. 10(A).
- At the moment of consent, a short statement must give the minimum facts. They are the data, the purpose, the extent and duration, "the identity of the PIC", and the learner's rights (Sec. 3(A)).
- A link must lead from the short statement to the full privacy notice (Sec. 3(B)).
- A consent form must state that consent is the lawful basis (Sec. 3(D)(4)).
- Processing that the service needs belongs in the terms, and it "should form part of what the data subject consents to" (Sec. 8(A)).
- Consent to processing that the service does not need must be separate (Sec. 8(B)).

**Record.**

- You "must be able to demonstrate, with sufficient evidence, that the data subject has consented" (Sec. 12(A)).
- You "should only keep enough data to show that consent was obtained" (Sec. 12(A)).
- The evidence must establish three things (Sec. 12(B)):
  1. the information that you showed to the learner,
  2. that you showed it at the time of consent, and
  3. the act by which the learner agreed.

A stored version and a stored date meet items 2 and 3 when you also store the act. They meet item 1 only if you keep the full text of each version.

**Withdrawal.**

- Consent "can be withdrawn at any time and without cost to the data subject" (Sec. 13).
- If no other lawful basis applies, you must stop the processing "without undue delay" and "delete the personal data" (Sec. 13).
- Withdrawal must be "as easy as, if not easier than, giving consent" (Sec. 13(A)).
- The interface that takes consent "should also be the one used for withdrawing consent" (Sec. 13(B)).
- You must explain "the scope and consequences of the withdrawal" twice: at the start, and at the moment of withdrawal (Sec. 13(C)).
- Withdrawal does not make the earlier processing unlawful (Sec. 13(D)).
- You must set a retention period for data after withdrawal (Sec. 13(E)).
- If the processing "changes or evolves considerably", the old consent ends and you must ask again (Sec. 21(A)).
- Consent is not "a one-time compliance". You must give the learner a way to control the consent over time (Sec. 21(D)).

**Does this apply to a one-person, free service with 20 learners?** Yes. The circular applies to "all personal information controllers (PICs)" that process personal data "based on the consent of the data subject" (Sec. 1). It has no size test.

### A related duty: the privacy impact assessment

The earlier findings left [NPC Circular 2026-01](https://privacy.gov.ph/wp-content/uploads/2026/11/24-Nov-2026-Circular-Updated-Guidelines-on-the-Conduct-of-PIA-newspaper-pub.pdf) unread. It is dated 24 November 2026. It sets when a privacy impact assessment is mandatory.

- An assessment is required only for the listed kinds of processing (Sec. 4).
- One kind is the processing of sensitive personal information. This kind has a size test, in Sec. 4(A)(1):

  > This category shall not apply to PICs who have less than one hundred (100) personnel, unless processing sensitive personal information is inherent in or central to the PIC's principal business activity or institutional function.


- Another kind is profiling "which produces legal effects concerning, or significantly affects the rights and freedoms of, data subjects" (Sec. 4(A)(5)).
- Another kind is processing that uses artificial intelligence or similar technologies "that present heightened privacy risks" (Sec. 4(A)(6)).
- The circular takes effect 15 calendar days after its publication in a newspaper (Sec. 17). Controllers then have 120 calendar days to comply (Sec. 14).

How this fits Suro:

- Suro has fewer than 100 personnel. But a mastery record is central to what Suro does. So the size test may not help if a mastery record is sensitive.
- Suro uses an AI model to judge answers. Whether that use presents "heightened privacy risks" is open.
- I did not find the date of the newspaper publication. So I do not know whether the circular is in force today.

## Point 3: a breach of learner data

### The duty to notify does not depend on size

The duty does not depend on the size of the controller. Four texts decide it.

**The act.** The duty rests on every controller. [RA 10173, Sec. 20(f)](https://privacy.gov.ph/data-privacy-act/) reads:

> The personal information controller shall promptly notify the Commission and affected data subjects when sensitive personal information or other information that may, under the circumstances, be used to enable identity fraud are reasonably believed to have been acquired by an unauthorized person, and the personal information controller or the Commission believes that such unauthorized acquisition is likely to give rise to a real risk of serious harm to any affected data subject.

The sentence names the kind of data, the taking, and the harm. It names no size.

**The breach circular.** [NPC Circular 16-03](https://privacy.gov.ph/wp-content/uploads/2022/01/sgd-npc-circular-16-03-personal-data-breach-management.pdf) applies to "any natural and juridical person in the government or private sector processing personal data" (Sec. 1). It is the current breach rule. No later circular on the NPC's list has breach management as its subject. Two NPC advisories from 2026 cite it as the rule in force.

**The NPC FAQ.** The [FAQ](https://privacy.gov.ph/pips-and-pics/faqs/) asks about a controller that filed the sworn declaration. That controller states that it is "not covered by the mandatory registration". Must it still sign up for the breach system? The NPC answers:

> Yes, for purposes of submitting ASIR provided for under the DPA and for reporting of personal data breach.

So a controller that is outside mandatory registration still reports breaches.

**An NPC opinion from 2026.** [Advisory Opinion 2026-004](https://privacy.gov.ph/wp-content/uploads/2026/06/NPC-Advisory-Opinion-2026-004.pdf) says that "registration and incident reporting are related but distinct compliance obligations". It adds that "breach reporting remains an obligation of the PIC responsible for the processing activity".

**Where a number does appear.** Three texts use the number 100. Each one counts the people that a breach affects. None counts the size of the controller.

- When you are unsure whether to notify, you consider whether the breach involves "at least one hundred (100) individuals" (Circular 16-03, Sec. 13(B)). This is one factor among four.
- You may not delay the notice when the breach "involves at least one hundred (100) data subjects" (Sec. 17(C)).
- The maximum criminal penalty applies when the data of "at least one hundred (100) persons" is affected (RA 10173, Sec. 35).

**Where size does appear.** Size lowers one duty, and it is a different one. The right level of security takes into account "the size of the organization and complexity of its operations" (RA 10173, Sec. 20(c)).

**The check for a text that says the opposite.** I searched for a size test in these texts: Circular 16-03, IRR Sec. 38 to 42, NPC Advisories 2026-02 and 2026-03, and Rule XI of the NPC Rules of Procedure. I found none.

**Does this apply to a one-person, free service with 20 learners?** Yes. The duty exists at any size. It becomes a duty to act only when the three conditions of the next section hold.

### The trigger

The trigger is the same for the notice to the NPC and for the notice to the learners. Circular 16-03, Sec. 11 requires notification "under the following conditions":

> A. The personal data involves sensitive personal information or any other information that may be used to enable identity fraud. [...]
>
> B. There is reason to believe that the information may have been acquired by an unauthorized person; and
>
> C. The personal information controller or the Commission believes that the unauthorized acquisition is likely to give rise to a real risk of serious harm to any affected data subject.

All three conditions must hold. The summary table at the end of the circular lists them as items 1, 2, and 3 of one test.

**Condition A for Suro.**

- If a mastery record is "education", a breach of mastery records meets condition A. See point 2.
- "Other information" includes "usernames, passwords and other login data" (Sec. 11(A)). Whether an email address alone is login data is not verified.
- A material can hold anything, including sensitive data. So a breach of materials can meet condition A.

**Condition C.** Either you or the NPC can hold the belief. So your own view that the harm is small does not end the question. I found no definition of "real risk of serious harm" in the texts that I read.

**When you are unsure.** Sec. 13 sets the primary test: "the likelihood of harm or negative consequences on the affected data subjects". You also weigh how a notice could reduce the risk.

**A weakness that you find.** A discovered weakness that would allow access to personal data requires an assessment of whether a breach occurred (Sec. 14).

**The clock.** You notify the NPC "within seventy-two (72) hours upon knowledge of or the reasonable belief" that a breach occurred (Sec. 17(A)). The same 72 hours apply to the learners (Sec. 18(A)). You do not need to be certain of the scope before you notify (Sec. 17(B)).

**A processor's breach.** The duty stays with you when a host or an AI provider has the breach (Sec. 15).

**A notice by choice.** The NPC's notification form has a field for "Notification Type (Voluntary or Mandatory)". So the form allows for a notice when the three conditions do not all hold.

### The notice to the NPC

**The normal channel.** The NPC [announced](https://privacy.gov.ph/announcement-regarding-the-submission-of-personal-data-breach-notifications-pdbn-and-annual-security-incident-reports-asir-2) in 2022 that all breach notices go through the breach system. A notice by another route "shall NOT be considered as valid". You need an account on the breach system even if you never register a system (NPC FAQ).

**The channel on the research date.** The breach system is closed. The NPC [home page](https://privacy.gov.ph/) carries this advisory, which I read on 2026-12-04:

> During this period, the requirements for mandatory notification to the Commission and to the affected data subjects under NPC Circular No. 16-03 shall remain in full force and effect.

While the breach system is closed, do these steps:

1. Open the NPC home page and read the current advisory.
2. Download the [Personal Data Breach Notification Form](https://privacy.gov.ph/wp-content/uploads/2026/10/PDBN-Manual-Form.docx) from the NPC [forms page](https://privacy.gov.ph/forms/).
3. Complete the form.
4. Send the form to the breach email address that the advisory gives.
5. Use the subject line that the advisory sets: `PDBN_[Name of PIC]_[Date of Submission (DDMMYY)]`.

**What the notice must contain** (Circular 16-03, Sec. 17(D)):

1. The nature of the breach:
   - how the breach occurred, and the weakness that allowed it,
   - a chronology of the events,
   - the approximate number of learners or records,
   - a description of the breach,
   - the likely consequences, and
   - the name and the contact details of the data protection officer.
2. The personal data possibly involved:
   - the sensitive personal information, and
   - other information that can enable identity fraud.
3. The measures taken:
   - the measures to address the breach,
   - the actions to secure or recover the data,
   - the actions to limit harm to the learners,
   - the action to inform the learners, or the reasons for a delay, and
   - the measures to prevent a repeat.

The form also asks for the dates of the breach, of its discovery, and of each notice. It asks which of the three conditions you believe are present.

**After the first notice.**

- The full report is due "within five (5) days from the date of discovery" ([NPC Advisory 2026-02](https://privacy.gov.ph/wp-content/uploads/2026/05/Advisory-Clarification-on-the-Submission-of-Personal-Data-Breach-Notification-through-DBNMS_11-May-2026.pdf), Sec. 2(C)). A request for more time changes this date only when the NPC acts on the request.
- The NPC presumes a failure to notify if it hears nothing within five days (Circular 16-03, Sec. 20).
- "A report is not deemed filed without" a confirmation from the NPC (Sec. 17(E)). Keep the confirmation.
- A first request for more time can get 20 calendar days ([NPC Rules of Procedure, as amended](https://privacy.gov.ph/wp-content/uploads/2024/03/2021-Rules-of-Procedure-of-the-NPC-As-Amended.pdf), Rule XI, Sec. 3).
- The NPC's silence on a request is not approval (Advisory 2026-02, Sec. 2(D)).

### The notice to a learner

Circular 16-03, Sec. 18(C) lists what the notice must contain:

1. the nature of the breach,
2. the personal data possibly involved,
3. the measures taken to address the breach,
4. the measures taken to reduce the harm,
5. a representative of the controller, with contact details, who can give more information, and
6. any assistance for the affected learners.

Other rules for this notice:

- Send it to each learner "individually, using secure means of communication, whether written or electronic" (Sec. 18(D)). So an electronic notice is allowed.
- Take "the necessary steps to ensure the proper identity of the data subject being notified" (Sec. 18(D)).
- Write it so that learners can "take the necessary precautions" to protect themselves (Sec. 18(A)).
- If you cannot give all the facts at once, you can give them "in phases without undue delay" (Sec. 18(C)).
- Only the NPC can exempt you from this notice or let you postpone it (Sec. 18(B)).
- You cannot ask for an exemption and a postponement for the same breach (Advisory 2026-02, Sec. 2(A)).

Your decision to notify the affected learners is in line with Sec. 18. No text that I read says whether plain email is a "secure means of communication". The texts tie the two notices to one trigger. So when the three conditions hold, the notice to the NPC is also due.

### The yearly incident report

**Who sends it.** Every controller sends it. Three texts say so:

- "A summary of all reports shall be submitted to the Commission annually" (Circular 16-03, Sec. 22; IRR, Sec. 41(b)).
- The NPC home page says that all controllers and processors must send the report. They must do so "regardless of classification on the registration requirement under NPC Circular No. 2022-04".
- [NPC Advisory 2026-03](https://privacy.gov.ph/wp-content/uploads/2026/09/For-Publication-Advisory-Grant-of-Additional-Period-to-Submit-2025-ASIRs_08Sept.pdf), Sec. 6 requires the report "regardless of whether any security incident or personal data breach occurred". A controller with no incident "shall indicate zero (0) incident".

**Does this apply to a one-person, free service with 20 learners?** Yes. The texts say "all" and give no size test.

**What it contains.** The report gives "the number of incidents and breach encountered" (Circular 16-03, Sec. 22). It classifies them by "their impact on the availability, integrity, or confidentiality of personal data".

**How you send it.** You send it "exclusively through" the breach system (Advisory 2026-03, Sec. 5). A report by email or on paper is not valid. A submitted report cannot be edited (NPC home page).

**When.** The report covers one calendar year. The reports for 2025 were due by 31 March 2026. The NPC then reopened the period until 10 November 2026. I found no rule that fixes the date for every year. I found no announcement for the 2026 reports.

**The log behind the report.** You must document every security incident in a written report, including an incident that needs no notice (Circular 16-03, Sec. 22). The earlier findings cover the incident policy and the response team.

### Penalties after a breach

- A failure to notify the NPC and the affected learners is a "major infraction". The fine is "0.25% to 2% of the annual gross income of the immediately preceding year" (Circular 2022-01, Sec. 2).
- The total fine for one act cannot exceed PHP 5,000,000 (Circular 2022-01, Sec. 2).
- Concealment is a crime. It covers a person who knows of a breach and of the duty to notify, and who "intentionally or by omission conceals" the breach. The penalty is prison for 18 months to five years and a fine of PHP 500,000 to PHP 1,000,000 (RA 10173, Sec. 30).
- A late or missing yearly report "may subject" the controller to administrative sanctions (Advisory 2026-03, Sec. 7).

How the income-based fine works for a private person with a free service is not verified.

## Point 4: the accountable person

Two different persons appear in the texts: the controller, and the accountable individual. In a one-person service, both are you.

**What the act says about the accountable individual.** [RA 10173, Sec. 21(b)](https://privacy.gov.ph/data-privacy-act/):

> The personal information controller shall designate an individual or individuals who are accountable for the organization's compliance with this Act. The identity of the individual(s) so designated shall be made known to any data subject upon request.

So the act requires the name on request. It does not require the name in the notice. IRR Sec. 50(b) says the same.

**What the NPC says to publish about that individual.** [NPC Advisory 2017-01](https://privacy.gov.ph/wp-content/uploads/2022/01/NPC-Advisory-2017-01-sgd.pdf) says that a controller "must publish the DPO's or COP's contact details" in at least four places. They are the website, the privacy notice, the privacy policy, and the privacy manual. The contact details "should include":

- a title or designation,
- a postal address,
- a dedicated telephone number, and
- a dedicated email address.

The advisory then decides the question of the name:

> The name or names of the DPO or COP need not be published. However, it should be made available upon request by a data subject or the NPC.

An advisory is guidance. The NPC's list page says that advisories "serve as guidelines". A circular sets rules.

**What the act says about the controller.** The notice to a learner must identify the controller. The act's words are "the identity and contact details of the personal information controller or its representative" (RA 10173, Sec. 16(b)(6)). IRR Sec. 34(a)(2)(g) says the same in substance. The consent circular puts "the identity of the PIC" among the minimum facts at the moment of consent (Circular 2023-04, Sec. 3(A)).

**The open point.** In a one-person service, the controller is a private person. No text that I found says what "identity" means for such a controller. It can mean the person's legal name. It can mean the name of the service with a way to reach the person. On a request for access, the act asks for "the designation, or name or identity and address" of the controller (Sec. 16(c)(8)). That wording treats a designation, a name, and an identity as alternatives. It does not decide the point for a privacy notice.

**Other places where a name appears.**

- A registered controller shows a seal. The seal's QR code gives the "Name of the PIC or PIP" (Circular 2022-04, Sec. 30).
- A breach notice to the NPC gives the name and the contact details of the data protection officer (Circular 16-03, Sec. 17(D)).
- A breach notice to a learner names a representative with contact details (Sec. 18(C)).
- The sworn declaration names the officer, with an office address, to the NPC. The NPC keeps registration submissions confidential unless the circular says otherwise (Circular 2022-04, Sec. 4(D)).

**Does this apply to a one-person, free service with 20 learners?** Yes. Sec. 21(b) of the act binds each controller. The IRR binds "any natural or juridical person or other body involved in the processing of personal data" (Sec. 26(a)). Neither has a size test.

## What this means for Suro

These are options for the owner. They are not decisions.

### Registration

The registration system is closed. So no option below can be filed today. Check the NPC home page before the first stranger gets a place.

1. **Plan to register.** Treat the mastery record as profiling.
   - This path matches the words of Sec. 2(L) and Sec. 5(A).
   - It costs PHP 500 to PHP 2,500 for the first year, plus a notary's fee, and it needs yearly renewal.
   - The seal shows the controller's name beside the privacy notice.
   - The papers for a private person are an open point. You would need to ask the NPC which papers it accepts.
2. **Plan to file the sworn declaration.** Treat the mastery record as not profiling.
   - This path costs a notary's fee and needs no renewal.
   - You swear that Suro does no risky processing, "especially" profiling. You cannot edit those words.
   - If the NPC reads the mastery record as profiling, Suro counts as unregistered. The fine is PHP 50,000 to PHP 200,000.
3. **Ask the NPC first.** Two routes exist.
   - The registration support contacts are on the NPC home page. A question there has no listed fee.
   - A formal advisory opinion costs PHP 7,500, plus a PHP 75 legal research fee (Circular 2023-01). An opinion does not bind the NPC in a later case.

Registration is due within 20 days after a system starts (Sec. 7). It is not due before the start. While the system is closed, you can prepare the description that Sec. 12(B) requires. You can also record the date on which you checked the system.

### Sensitive data

1. **Treat judged answers and mastery records as sensitive.** Your planned consent at sign-up then serves as the ground under Sec. 13(a). The consent text needs to name the mastery record, the AI judging, and the AI provider.
2. **Treat them as ordinary personal information.** This lowers no duty that you already plan to meet. It raises the risk if the NPC applies its 2025 opinion to Suro.
3. **For the "confirmed adult" mark**, choose one:
   - Keep the mark, treat it as sensitive, and name it in the consent text.
   - Keep the mark and treat it as ordinary. The point is open, so this carries some risk.
4. **For the consent record**, the texts point to these parts:
   - an unticked checkbox that is separate from the terms,
   - a short statement beside it, with a link to the full notice,
   - a stored copy of the full text of each consent version,
   - the version, the date, and the act for each learner,
   - a withdrawal control inside the account, as easy to use as the checkbox, and
   - a plain statement, at sign-up and at withdrawal, of what withdrawal does.
5. **For the privacy impact assessment**, you can do one before the first stranger gets a place. Circular 2026-01 has a template. One system makes the work small. Whether the circular requires it of Suro is open.

### A breach

When the three conditions hold, the notice to the NPC is a duty and not a choice. The options are about the cases where a condition is in doubt.

1. **Notify the NPC of every breach that includes mastery records, judged answers, or materials.** This treats condition A as met. It removes the risk of a wrong call on "education". The form lets you mark a notice as voluntary.
2. **Assess each breach against the three conditions.** When you decide not to notify, write the reasons in the incident report. The NPC can still hold its own belief on the harm.

For both options, the texts point to the same preparation:

- a copy of the notification form, with the fixed fields already complete,
- an account on the breach system when it reopens,
- a template for the notice to learners that covers the six items of Sec. 18(C),
- a written report for every incident,
- a plan that fits the 72-hour limit and the five-day limit, and
- a yearly report through the breach system, even with zero incidents.

### The accountable person

1. **Publish a role and a dedicated email address.** For example, the role is "Data Protection Officer, Suro". Give your name to a learner or to the NPC on request. This matches Advisory 2017-01 for the officer. It leaves the open point about the controller's "identity".
2. **Publish your name as the controller.** This meets Sec. 16(b)(6) on any reading.
3. **For the postal address and the telephone number**, Advisory 2017-01 lists both. The advisory is guidance. You can publish them, or you can record why you do not.

If you register, the seal shows the controller's name to anyone who scans it.

## Sources

Every source is on the NPC website. I read each one on 2026-12-04.

The act and the rules:

- RA 10173, Data Privacy Act of 2012: <https://privacy.gov.ph/data-privacy-act/>
- Implementing Rules and Regulations, web version: <https://privacy.gov.ph/implementing-rules-regulations-data-privacy-act-2012/>
- Implementing Rules and Regulations, annotated copy: <https://privacy.gov.ph/wp-content/uploads/2023/06/IRR_RA-10173-as-amended.pdf>

Circulars:

- NPC Circular 16-03, Personal Data Breach Management: <https://privacy.gov.ph/wp-content/uploads/2022/01/sgd-npc-circular-16-03-personal-data-breach-management.pdf>
- NPC Circular 17-01, Registration of Data Processing Systems (superseded): <https://privacy.gov.ph/wp-content/uploads/2022/01/NPC_Circular-17-01-Registration_final.pdf>
- NPC Circular 2022-01, Guidelines on Administrative Fines: <https://privacy.gov.ph/wp-content/uploads/2022/08/NPC-CIRCULAR-NO.-2022-01-GUIDELINES-ON-ADMINISTRATIVE-FINES-dated-08-AUGUST-2022-w-SGD.pdf>
- FAQs on the Guidelines on Administrative Fines: <https://privacy.gov.ph/wp-content/uploads/2023/05/FAQs-on-the-Guidelines-on-Administrative-Fines-.pdf>
- NPC Circular 2022-04, registration: <https://privacy.gov.ph/wp-content/uploads/2023/05/Circular-2022-04-2.pdf>
- NPC Circular 2022-04, Annex 1, the sworn declaration: <https://privacy.gov.ph/wp-content/uploads/2023/05/Circular-2022-04-Annex-1-1.pdf>
- NPC Circular 2023-01, Schedule of Fees and Charges: <https://privacy.gov.ph/wp-content/uploads/2023/05/Schedule-of-Fees-and-Charges-of-the-National-Privacy-Commission.pdf>
- NPC Circular 2023-04, Guidelines on Consent: <https://privacy.gov.ph/wp-content/uploads/2023/11/NPC-Circular-No.-2023-04_Guidelines-on-Consent_07Nov2023.pdf>
- 2021 Rules of Procedure of the NPC, as amended by NPC Circular 2024-01: <https://privacy.gov.ph/wp-content/uploads/2024/03/2021-Rules-of-Procedure-of-the-NPC-As-Amended.pdf>
- NPC Circular 2026-01, privacy impact assessments: <https://privacy.gov.ph/wp-content/uploads/2026/11/24-Nov-2026-Circular-Updated-Guidelines-on-the-Conduct-of-PIA-newspaper-pub.pdf>

Advisories:

- NPC Advisory 2017-01, Designation of Data Protection Officers: <https://privacy.gov.ph/wp-content/uploads/2022/01/NPC-Advisory-2017-01-sgd.pdf>
- NPC Advisory 2026-02, breach notification through the breach system: <https://privacy.gov.ph/wp-content/uploads/2026/05/Advisory-Clarification-on-the-Submission-of-Personal-Data-Breach-Notification-through-DBNMS_11-May-2026.pdf>
- NPC Advisory 2026-03, yearly incident reports for 2025: <https://privacy.gov.ph/wp-content/uploads/2026/09/For-Publication-Advisory-Grant-of-Additional-Period-to-Submit-2025-ASIRs_08Sept.pdf>

Advisory opinions. Each one is guidance on one set of facts:

- Advisory Opinion 2017-34, "not occasional": <https://privacy.gov.ph/wp-content/uploads/2022/01/NPC_AdvisoryOpinionNo._2017-034.pdf>
- Advisory Opinion 2017-63, a birthday with no year: <https://privacy.gov.ph/wp-content/uploads/2022/01/NPC_AdvisoryOpinionNo._2017-063.pdf>
- Advisory Opinion 2025-017, school records: <https://privacy.gov.ph/wp-content/uploads/2026/01/NPC-Advisory-Opinion-No.-2025-017_Redactedv2.pdf>
- Advisory Opinion 2026-004, registration and breach reporting: <https://privacy.gov.ph/wp-content/uploads/2026/06/NPC-Advisory-Opinion-2026-004.pdf>

NPC pages:

- Home page, with the two advisories on the closed systems and the note on yearly reports: <https://privacy.gov.ph/>
- FAQ on registration and compliance, updated 5 January 2026: <https://privacy.gov.ph/pips-and-pics/faqs/>
- Announcement on breach notices and yearly reports, 14 October 2022: <https://privacy.gov.ph/announcement-regarding-the-submission-of-personal-data-breach-notifications-pdbn-and-annual-security-incident-reports-asir-2>
- List of advisories and circulars: <https://privacy.gov.ph/pips-and-pics/advisories-circulars/>
- List of advisory opinions: <https://privacy.gov.ph/pips-and-pics/advisory-opinions/>
- Forms page: <https://privacy.gov.ph/forms/>
- Personal Data Breach Notification Form: <https://privacy.gov.ph/wp-content/uploads/2026/10/PDBN-Manual-Form.docx>
- Registration system: <https://npcregistration.privacy.gov.ph/>
- Breach system: <https://dbnms.privacy.gov.ph/>

Pages that refused the automated reader:

- The registration system and the breach system returned an error to a plain request. In a browser, each one showed only a "Service Unavailable" notice.

## Not verified

No official page that I read confirms these points.

Registration:

- Whether a mastery record is "profiling" or "automated decision-making" under Circular 2022-04, Sec. 2. The words fit. No NPC text applies them to a tutor.
- Whether Suro's processing "will likely pose a risk" under Sec. 5, apart from profiling.
- Whether the "not occasional" test of IRR Sec. 47 still applies. The texts point to no. No NPC text says so in plain words.
- How a private person with no business registration registers, and which papers the NPC accepts.
- Whether "Individual Professional" covers a person who runs a free service.
- Which fee row applies to a private person.
- How long the NPC takes to review a registration.
- When the registration system reopens, and what a new controller must do while it is closed.
- How a controller files the sworn declaration in normal times. I did not see the screens of the registration system.
- The date of the two home page advisories on the closed systems.
- A notary's fee.
- Whether a missing sworn declaration alone carries a fine. I found no stated fine. That is my reading of Circular 2022-04, Sec. 37.

Sensitive data:

- Whether a mastery record from a tutor that is not a school is "education". The 2025 opinion is about a school.
- Whether a "confirmed adult" mark with no birth date is "age".
- Whether a checkbox that is already ticked is invalid. This is my reading of Circular 2023-04, Sec. 10(A).
- Whether Circular 2026-01 is in force. I did not find the date of its newspaper publication.
- Whether Suro's use of an AI model presents "heightened privacy risks" under Circular 2026-01, Sec. 4(A)(6).

A breach:

- Whether an email address alone is "login data" under Circular 16-03, Sec. 11(A).
- What "real risk of serious harm" means. I found no definition and no worked example.
- Whether plain email is a "secure means of communication" for the notice to a learner under Circular 16-03, Sec. 18(D).
- Whether the NPC accepts a notice by choice. The form has a "Voluntary" type. No rule that I read describes such a notice.
- The due date of the yearly report for 2026 and later years.
- How to send a yearly report while the breach system is closed.
- How a fine that is a share of "annual gross income" applies to a private person with a free service.
- The steps inside the breach system. I did not see its screens, and I did not watch the NPC's how-to videos.

The accountable person:

- Whether "identity" in RA 10173, Sec. 16(b)(6) requires the legal name of a controller who is a private person.

Limits of this research:

- I did not search the NPC's decisions and orders. A decision about a small controller can exist.
- I did not compare the NPC's copies of the act and the IRR with the Official Gazette copies.
- I read Circular 2026-01 only for its scope, its triggers, and its dates.
