# The current state of the Suro v1 design

This file has one row for each rule of the Suro v1 design, as the rule stands on 2026-12-09.
The v1 spec is assembled from this file, so that no outdated sentence goes into the spec.
The map, which is [issue 1][map], and the ADRs in `docs/adr/` stay the history: they keep each first decision and add the changes as dated notes.
This file states only the current rule, and the column "Held in" names the record that holds it.
A row is wrong if the record that it names says otherwise.

How to read a row:

- **Map** means the body of the map. "Map, #9" means the line of ticket 9 under "Decisions so far".
- **Status** has three values. `Decided`: the owner decided the rule. `Trial`: the records say "as a trial" or "provisional". `Agent's part`: the records say that the part came from the agent, and the owner did not confirm it.
- A rule that the owner decided and a part that the agent added are in separate rows.
- The names of the model calls, such as the split, the tutor, the judge, and the question writer, are names for the build. They are not glossary terms.

## Contradictions found

This section lists each contradiction and resolves none. The owner decides each one.

### Two current records disagree

The rule tables have no row for these three points.

1. **What the build tries first as the judge's second look.**
   - ADR 0004, consequence of 2026-12-04 on the passage, on the call "that checks the statements against the whole material": "The owner decided on 2026-12-07 that the build tries this call first as the second look, and embeddings only if it costs too much." The map says the same under "A measurement for the build": "the build tries it first as the second look".
   - ADR 0008, consequences: that call "loses its low price", and "The build's test of the second look starts from the pages of the objective." The map's Out of scope line on the second look, corrected on 2026-12-09, says that the line "said before ... that the build tries one call on the whole material first", and that "ADR 0008 has the second point". The [review of 2026-12-08][c-review] lists the sentence of ADR 0008 as the agent's reading.
2. **What the learner sees after the tutor doubts a statement and no checked source exists.**
   - ADR 0006, the decision, point 7: "The warning is the same when the judge doubts the statement in an answer and when the tutor doubts it while it teaches." The map's line of the [sorting of 2026-12-07][c-sort1] says: "A statement that the tutor doubts while it teaches gets the same warning as one that the judge doubts."
   - ADR 0006, the check section: after the judge's doubt with no checked source, point 8 gives "a short note that Suro could not confirm the statement". For the tutor, the list of the agent's parts says: "After the tutor's doubt with no checked source, the learner sees nothing". The list "What this changes" in that section does not name point 7.
3. **A quiz question on more than one concept.**
   - ADR 0003, consequences: "A quiz can still ask one broad question. Suro then judges the answer against each concept that the question covers."
   - Map, #10: "The quiz runs in the conversation, one concept at a time". ADR 0004, consequence of 2026-12-09, tests a joined question for the final assessment only, and says: "v1 does not use a joined question unless the test passes and the owner then decides."

### A line reads as the current rule, and a later decision changed it with no note

For these points, the rows in the rule tables follow the later record, by the rule that the latest dated note wins. The owner confirms or corrects each row.

1. **The warning with no source, and the learner's choice.**
   - Map, #12: "It only warns when the material looks wrong, unless a source backs a correction." Its note of 2026-12-07 on the fix and the learner's choice ends: "Both are built after the testers, and v1 keeps the policy as written."
   - ADR 0006, the check section: "The learner's choice is in v1." Point 2: "A doubt that rests only on the model's own knowledge shows no card."
2. **The tutor's own warning.**
   - Map, line of the [sorting of 2026-12-07][c-sort1]: "In v1, feedback goes by email, Suro searches for one doubted statement of an answer, and the tutor warns in its own words."
   - ADR 0006, the check section, point 9: "The tutor does not warn in its own words."
3. **The order of the search and the verdict.**
   - Map, #18: "The owner then sorted that order as built after the testers, so v1 keeps the verdict first." The note of 2026-12-09 on that line covers the search query and the order of the services only.
   - ADR 0005, later note of 2026-12-09: "When the judge doubts a statement of the material, the search runs before the verdict".
4. **The one more question in the final assessment.**
   - Map, #9, note of 2026-12-08: "An answer with no Move on gets one more question."
   - ADR 0003, later note of 2026-12-09: "the one more question after an answer with no move on comes only after a probe."
5. **The writer of the questions of the final assessment.**
   - Map, "A measurement for the build": "The parts of the required final assessment that no test covers: the tutor as the writer of its new questions, the one more question after an answer with no Move on".
   - ADR 0004, note of 2026-12-09: "the question writer writes each question of the final assessment, and the tutor does not."
6. **The judge's effort level and its passage.**
   - Map, #20: "Sonnet 5.5 judges at low effort with the quote", and "the quote stands". Map, #35: "Sonnet 5.5 at low effort stays the judge."
   - ADR 0004, consequences: "The judge runs at high effort from 2026-12-04", and "The passage that the judge gets is the pages of the concept." The map agrees with ADR 0004 in the lines of #38 and #39.
7. **A comparison of models as the tutor.**
   - Map, #14: "Sonnet 5.5 teaches until a model comparison reports".
   - Map, #38: "no test of teaching runs before the testers". The map lists "A comparison of models as the tutor" under "Out of scope".
8. **The judge prompt.**
   - Map, "A measurement for the build": "It also covers the choice of the judge prompt, which is still open."
   - ADR 0004, consequence of 2026-12-04 on the third and fourth rule, names the tested prompt, `system("v4")`, and later points call it "the adopted prompt".
9. **The list of the model calls.**
   - Map, #29: "The model calls are the split, the tutor, and the judge." Its notes add the writer, the checker, and the reviewer.
   - ADR 0004, notes of 2026-12-09, add the question writer, the check for doubted statements, and the rewrite after a learner takes another version.
10. **The states of a concept.**
    - Map, #8: "A concept is not checked, a gap, at mastery, or skipped."
    - ADR 0003, note of 2026-12-05: "a concept has a fifth state: unavailable."
11. **What the warning card says about the material.**
    - ADR 0006, "What v1 builds": "Suro keeps teaching and checking the material as written, and the warning card says so".
    - ADR 0006, the check section, point 6: "The tutor, the judge, and the question writer use the version that the learner chose." That section says that the sorting changed, and its list of changes does not name this sentence.

### One term in two meanings

- `GLOSSARY.md` defines the spending cap as "The most that Suro can spend on AI in one month". ADR 0002 and Map, #13 use "spending cap" for the limit of $20 a month on Google Cloud Run. Map, Notes says: "The cap is not the spending cap in the Destination". This file calls the second one "the Cloud Run cap".

## Not decided

### The records say that the point is not decided

| Point | Held in |
|---|---|
| The words of the note that Suro could not confirm a statement. | ADR 0006, check section, "Not decided" |
| How long the learner waits for a verdict that waits for a search. No test measured the wait. | ADR 0006, check section, "Not decided" |
| Which model call makes the rewrite after a learner takes another version. The agent proposed the question writer. | ADR 0006, check section, "Not decided" |
| Whether the check for doubted statements reads the pages as images or reads the text layer. | ADR 0006, check section, "Not decided" |
| A limit on the number of searches for one objective or one material. | ADR 0006, check section, "Not decided" |
| How a request from the admin page carries the token of Cloudflare Access to Suro's server. | ADR 0009, consequences |
| Whether the free plan of Cloudflare Zero Trust asks for a payment card, and whether the admin site needs a custom domain. The records say "not checked". | ADR 0009, consequences |
| The model and the effort level of the question writer. The cost of its calls is not calculated. | ADR 0004, note of 2026-12-09 on the question writer |
| The name of the second call in the second form of the judge's reply. The agent said that it needs its own name. | ADR 0004, note of 2026-12-09 on the second form |
| How code picks the words of a learner's message to match against the text layer. | ADR 0008, consequences of 2026-12-09 |
| What Suro does when the model and the OCR still disagree after the second reading. | ADR 0008, consequences of 2026-12-09 |
| Whether the word-for-word check of a quote uses the OCR text on a scan. | ADR 0008, consequences of 2026-12-09 |
| The level that the ways to find a page must reach. The owner sets that pass line first. | ADR 0008, consequences of 2026-12-09 |
| Which comes first if the ways fall short: the call on the whole material, or embeddings beside the match by code. | ADR 0008, consequences of 2026-12-09 |
| If Suro adds the call on the whole material: its exact condition, and the limit on these calls in one session. | ADR 0008, consequences of 2026-12-09 |
| Whether the cost of the OCR counts toward the learner allowance. | [Text layer comment][c-text], "Not decided" |
| How code decides that a PDF page has no real text. | [Text layer comment][c-text], "Not decided" |
| Which Google product reads a scan and a photo. The build chooses it. | ADR 0008, consequences of 2026-12-09 |
| Whether the judge gets the text that code reads from the pages of a concept, or the pages cut from the file. The build decides. | ADR 0001, consequence of 2026-12-07 on Suro's own copy |
| Whether Suro takes the Pro plan of Supabase, and when. | ADR 0007, consequences |
| The learner's choice of the number of questions in the final assessment. The owner raised it on 2026-12-08. | Map, Out of scope |
| What Suro does about a refusal of the category `bio`. The API's fallback does not retry it, and "the owner did not decide a change". | Map, Out of scope, line of [#46][t46] |
| The limit on the wait for a search. ADR 0005 counts "a search that passes the limit on the wait" like "no source passed". The map says: "No limit on the wait is on record." | ADR 0005, consequence on the labels; Map, Out of scope, line of [#47][t47] |
| How to measure whether the tutoring is good for real learners. "No measure exists yet." | Map, "A measurement for the build" |
| Whether a job uses the advisor tool, now that a tutor call reads the pages of one objective. Point 7 of ADR 0004 says to look at it again, and nobody did. | ADR 0004, point 7; ADR 0008, consequences |
| The pass lines that the owner sets before a test: for the index, for the joined question, and for Haiku 5.5 beside Google's OCR. | ADR 0008, consequences; ADR 0004, consequence of 2026-12-09 on the joined question |

### The ADRs and the map body do not say

This pass did not read every closed ticket. A closed ticket can hold the answer.

| Point | Where the records stop |
|---|---|
| The model and the effort level of the reading check and of the check for doubted statements. | ADR 0004 and ADR 0008 name both calls and give no setting. |
| Which statement Suro searches for in v1 when one answer has more than one doubted statement. | The [corrections of 2026-12-07][c-corr] say that Suro searches for one in v1, and that three searches wait. |
| Whether Suro searches for a source on the learner's own correction in v1. | The [list on ticket 42][t42-list] puts "The learner's own correction, and the search for a source on it" after the testers. Map, Out of scope moves "the learner's own correction" into v1 and does not name the search. |
| The word on the screen for a concept that is unavailable. | Map, #10 gives four state words, and the state "unavailable" came later. |
| Whether an answer counts as a try when its verdict waited for a search and a checked source then gave the learner a card. | ADR 0006, check section, point 7 says that Suro "gives no verdict on that answer" and "then asks a new question on the concept". |
| The value of the limit on the pages that code adds to one tutor call. | ADR 0008, point 5 says that a limit "bounds the cost". |
| Which rules of the refusal decision are trials. | ADR 0004 says "mostly as trials", and Map, Out of scope says "most of them as trials". |
| Whether a statement that gets only the note of point 8 is a disputed statement. | `GLOSSARY.md` says that Suro shows a disputed statement "with a warning". ADR 0006 has a card and a note. |

## Materials and reading

| Rule | v1 or later | Status | Held in |
|---|---|---|---|
| The material sets the scope of what Suro teaches and checks. | v1 | Decided | Map, Notes |
| v1 accepts a material as a PDF, as a set of page photos, or as pasted text. | v1 | Decided | Map, [#11][t11] |
| A material has up to 3 parts. A part is one PDF, one set of photos, or one paste of text. | v1 | Trial | Map, [#11][t11], note of 2026-12-08; [review of 2026-12-08][c-review], point 6 |
| The limits are 50 pages for all parts together, 25 MB for a PDF, and 20 photos in a set. | v1 | Decided | [Review of 2026-12-08][c-review], point 6; Map, [#14][t14] |
| The limits stop a material that breaks them before any AI call. | v1 | Decided | Map, [#11][t11] |
| A reading check lists the pages that Suro could not read. | v1 | Decided | Map, [#11][t11] |
| v1 accepts a material in English, in Filipino, or in both mixed. Suro replies in the language that the learner writes in. | v1 | Trial | [Sorting of 2026-12-07][c-sort1] |
| Suro uploads each material once to the Anthropic Files API, and a model call refers to it by its `file_id`. | v1 | Decided | ADR 0001 |
| The backend keeps the link between a learner and a `file_id`. It never accepts a `file_id` from the browser. | v1 | Decided | ADR 0001, consequences |
| The file at Anthropic gets no expiry. | v1 | Decided | ADR 0001, consequence of 2026-12-07 |
| Suro keeps its own copy of each file, as the learner gave it, in private storage on Google Cloud in Singapore. The database refers to that copy. | v1 | Decided | ADR 0001, consequence of 2026-12-07; ADR 0002 |
| Suro recognizes a material that a learner gives again by a fingerprint of the file's bytes, for that learner only. An archived session then comes back. | v1 | Decided | ADR 0001, consequences; [round 4][c-sort4], point 4 |
| A deleted session leaves no fingerprint. A photo that the learner takes again counts as a new material. | v1 | Decided | [Round 4][c-sort4], point 4 |
| The split and the reading check read the whole material. | v1 | Trial | ADR 0008, point 6 |
| A tutor call does not read the whole material. It gets the pages of the current objective, the pages of the earlier concepts that the objective builds on, and the index of the material. | v1 | Trial | ADR 0008, points 1 and 2 |
| The index has a page layer. For each page, it has one line on what the page says, and its names, terms, dates, and numbers. The reading check writes it. | v1 | Trial | ADR 0008, point 2 |
| The index has a concept layer. It has each objective and concept, with its pages, its quote, and the concepts that it builds on. The split writes it. | v1 | Trial | ADR 0008, point 2 |
| Suro builds the index once, when the learner gives the material. | v1 | Trial | ADR 0008, point 3 |
| Suro numbers the pages itself. A page is a position in a file, a photo is one page, and pasted text counts 500 words as a page. | v1 | Trial | ADR 0008, point 4 |
| The tutor names a page that it lacks in a field of its reply, by page or by concept. Plain code adds the page and runs the call again. | v1 | Trial | ADR 0008, point 5 |
| Code loads every page, and no model fetches one. A limit on the added pages of one call bounds the cost. | v1 | Trial | ADR 0004, consequence of 2026-12-08; ADR 0008, point 5 |
| Suro keeps a text layer for every page, and builds it once. Plain code reads a PDF page with real text, and pasted text is its own text layer. | v1 | Trial | ADR 0008, addition of 2026-12-09, point 1 |
| Google's OCR reads a scanned page and a photo for the text layer, until the test of Haiku 5.5 beside it reports. | v1 | Trial | ADR 0008, addition of 2026-12-09, point 1; [later comment of 2026-12-09][c-later], point 5 |
| The build uses the immediate call of Google's OCR if it fits a 50-page PDF, so that Google keeps no copy of a page. | v1 | Trial | ADR 0008, consequences of 2026-12-09; [later comment of 2026-12-09][c-later], point 4 |
| Before a tutor call, code matches the words of the learner's message against the text layer of every page, and adds the pages that match. The limit on the added pages holds. | v1 | Trial | ADR 0008, addition of 2026-12-09, point 2 |
| Code checks the index against the text layer. Each name, term, date, and number in a line of the page layer must be in the text of that page. | v1 | Trial | ADR 0008, addition of 2026-12-09, point 3 |
| On a disagreement, the reading check reads that page again and writes the line again, once. Suro logs the case. | v1 | Trial | ADR 0008, addition of 2026-12-09, point 3 |
| A learner's question goes through the ways in this order: the pages that the call has, the pages that code adds from the match, the page that the tutor names from the index, and then the source search. | v1 | Trial | ADR 0008, addition of 2026-12-09, point 5 |
| v1 starts with no call on the whole material for the tutor. Suro adds it only if the build measures that the other ways fall short. It then runs before the source search, and rarely. | v1 | Trial | ADR 0008, addition of 2026-12-09, points 4 and 5 |
| v1 starts with no embeddings and no vector search. | v1 | Trial | ADR 0008, addition of 2026-12-09, point 6; Map, Out of scope |
| The tutor, the split, and the reading check read the real pages. The text layer only finds pages and checks the index. | v1 | Trial | ADR 0001, consequence of 2026-12-09 |
| The index only finds pages. Suro never shows it to a learner and never judges with it. | v1 | Trial | ADR 0008, consequences |
| Before the tutor calls a fact an outside fact, it asks for the page that the index points to. The word-for-word search for a quote across all pages stays as the guard. | v1 | Agent's part | ADR 0008, consequences; [review of 2026-12-08][c-review], "What follows" |
| A learner's request to change the objectives needs a new read of the whole material, and a new concept layer. | v1 | Agent's part | ADR 0008, consequences; [review of 2026-12-08][c-review], "What follows" |
| The split reports a disagreement between the files of a material. | v1 | Agent's part | ADR 0008, consequences; [review of 2026-12-08][c-review], "What follows" |

## The split, concepts, and mastery

| Rule | v1 or later | Status | Held in |
|---|---|---|---|
| The split is one model call. It runs once for each material, and turns it into objectives, concepts, quiz questions, and mastery criteria. | v1 | Decided | ADR 0004, "The names" and the note on one call |
| A material has at most 30 concepts. | v1 | Decided | ADR 0003, note of 2026-12-09; [#9][t9]; [#24][t24] |
| An objective has 2 to 6 concepts. Code checks every split against the numbers of the session flow. | v1 | Decided | [#9][t9]; [#24][t24] |
| Suro joins related objectives that a material states. The split uses only numbers from the material. | v1 | Decided | Map, [#24][t24] |
| The split saves the pages and a word-for-word quote for each concept. | v1 | Decided | ADR 0004, consequence of 2026-12-04 on the passage |
| The split records the earlier concepts that an objective builds on. | v1 | Trial | ADR 0008, point 1 |
| The split writes each quiz question with its own mastery criterion. A concept has one mastery criterion for each of its quiz questions. | v1 | Decided | ADR 0003, consequences; ADR 0004, consequences; [#32][t32] |
| A quiz question can ask two things. The split gets no rule that each question asks one thing. | v1 | Decided | ADR 0004, consequences; Map, [#32][t32] |
| For now, the split takes the mastery criterion from a short correct answer. The split prompt gets no stricter rule for the criterion. | v1 | Trial | Map, [#24][t24]; Map, [#35][t35]; Map, "A measurement for the build" |
| The split gives each concept a kind: a fact or a definition, an idea, or a procedure or a calculation. | v1 | Trial | Map, [#31][t31]; ADR 0003, notes of 2026-12-09 |
| Suro keeps one mastery record for each concept, for one learner and one material. An objective holds no verdict and no state. | v1 | Decided | ADR 0003 |
| Suro works out the progress of an objective from its concepts. A figure such as "2 of 3" on the screen is a count of concepts. | v1 | Decided | ADR 0003, consequences |
| A concept has one of five states: not checked, a gap, at mastery, skipped, or unavailable. | v1 | Decided | ADR 0003, note of 2026-12-05; `GLOSSARY.md` |
| Plain code is the only writer of the mastery record. The judge returns a verdict, and code sets the state of the concept and counts the try. | v1 | Decided | ADR 0004, point 1 |
| The record of a concept holds the latest verdict for each of its quiz questions. The concept is a gap while either question lacks a move on. | v1 | Trial | ADR 0003, consequences; Map, [#8][t8], note of 2026-12-02 |
| When a learner asks for a change to an objective, the records of the concepts that change return to not checked. | v1 | Decided | ADR 0003, consequences |
| A learner reaches mastery of a material when every concept that is not skipped and not unavailable has a move on in the final assessment, or in a check after it. | v1 | Trial | ADR 0003, note of 2026-12-08 |

## Teaching and the session flow

| Rule | v1 or later | Status | Held in |
|---|---|---|---|
| A session is all of one learner's work on one material. It pauses and continues, and it never closes. | v1 | Decided | Map, [#9][t9]; `GLOSSARY.md` |
| A learner can have more than one session in progress. | v1 | Decided | `GLOSSARY.md` |
| A session starts when the learner allowance covers reading the material once. | v1 | Trial | Map, [#9][t9], note of 2026-12-02 |
| Suro teaches one concept at a time, with practice questions. The answer to a practice question gets no verdict. | v1 | Decided | Map, [#9][t9] |
| Plain code applies the fixed rules of the session flow, such as the three tries, the moment when the tutor looks for a missing idea, and the pause after a step. The tutor writes the words for the move that code chose. | v1 | Decided | ADR 0004, point 2 |
| The tutor explains a concept, writes the practice questions and each question for a new try, responds to a verdict, and finds the missing idea. | v1 | Decided | ADR 0004, "The names" |
| The tutor finds the missing idea inside its own conversation, when code asks for it. | v1 | Decided | ADR 0004, point 5 |
| Suro goes beyond the material only for a closely related question, or for a missing idea that keeps a gap open. | v1 | Decided | Map, [#12][t12] |
| The tutor names the kind of each learner question in a field of its reply: the material answers it, it is closely related, or it is unrelated. | v1 | Decided | ADR 0005, point 1 |
| The tutor tells the kind of a learner's question from the index and from the pages that it has. | v1 | Agent's part | ADR 0008, consequences; [review of 2026-12-08][c-review], "What follows"; Map, [#18][t18], note of 2026-12-08 |
| Plain code builds the note after a pause from the saved records. The note carries the learner's version of a disputed statement. | v1 | Trial | ADR 0004, point 8; ADR 0006, consequences |
| The tutor reports what it notices, such as a learner who says that they are under 18. Code writes the flag. | v1 | Decided | ADR 0004, consequences |
| v1 sends no reminder to a learner and schedules no review. | v1 | Trial | [Sorting of 2026-12-07][c-sort1]; Map, Out of scope |
| v1 is a web app that works in a phone browser. | v1 | Decided | Map, Notes |
| The screen is a conversation with a concept panel on the right. The panel is open on a computer and closed on a phone. | v1 | Decided | Map, [#10][t10] |
| The state words on the screen are "Explained", "Not yet", "Not asked yet", and "Skipped". The bar of the learner allowance is named "Usage". | v1 | Decided | Map, [#10][t10] |
| A session has one result on the screen, as a count such as "You explained 27 of 30". The screen shows no percentage and no score. | v1 | Trial | Map, [#10][t10], note of 2026-12-08; [review of 2026-12-08][c-review], point 15 |
| The contact on the screen is the developer. | v1 | Decided | Map, [#10][t10] |
| In v1, feedback goes by email: a link in the app opens an email to Suro's contact address. Suro stores no feedback. | v1 | Trial | [Corrections of 2026-12-07][c-corr] |
| The app has a feedback page with one text box. Suro saves the text with the learner's account and the date, and deletes it with the account. | After the testers | Trial | [Sorting of 2026-12-07][c-sort1]; [corrections of 2026-12-07][c-corr] |

## The quiz and the judge

| Rule | v1 or later | Status | Held in |
|---|---|---|---|
| A quiz ends each objective. Each answer gets a verdict. | v1 | Decided | Map, [#8][t8]; `GLOSSARY.md` |
| In a quiz, a fact or a definition gets 1 question. An idea or a procedure gets 2 questions of different types. | v1 | Trial | Map, [#9][t9], note of 2026-12-02; [questions comment][c-questions], point 5 |
| Plain code shows each saved quiz question word for word, and adds it to the tutor's conversation. The tutor's next call comes after the judge gives its verdict. | v1 | Decided | ADR 0004, point 9 |
| The quiz runs in the conversation, with no limit on the number of questions. | v1 | Decided | Map, [#10][t10] |
| A learner has up to three tries for each concept in a quiz. | v1 | Decided | Map, [#9][t9] |
| For a new try in a quiz, the tutor writes the question, with a short answer and a mastery criterion. | v1 | Decided | ADR 0004, consequences; ADR 0004, note of 2026-12-09 on the question writer |
| A question for a new try counts for the quiz question whose last verdict was not move on. If both were not, the first one comes first. | v1 | Trial | [Sorting of 2026-12-07][c-sort1] |
| After a quiz with gaps, Suro stays on the objective unless the learner goes on. The learner has three choices: work on a gap now, go on, or take a break. | v1 | Decided | Map, [#9][t9]; [round 3][c-sort3] |
| v1 has no separate control to object to a verdict. The record changes only with a new verdict. | v1 | Trial | [Round 3][c-sort3]; [correction to round 3][c-corr3] |
| The judge is its own model call, separate from the tutor. It returns a verdict and a short reason that names the missing part of the answer. | v1 | Decided | ADR 0004, point 3 |
| The judge gives one of three verdicts: move on, probe, or reteach. | v1 | Decided | ADR 0004, consequences; [#37][t37] |
| The judge does not read the whole material. It gets the question, the answer, the mastery criterion, the passage for the concept, Suro's explanation, and the earlier tries on the concept. | v1 | Trial | ADR 0004, point 4 |
| The passage that the judge gets is the pages of the concept. | v1 | Trial | ADR 0004, consequence of 2026-12-04 on the passage |
| For a concept on pages with no text, such as a scan or a photo, the judge gets the pages as images. | v1 | Trial | ADR 0004, consequence of 2026-12-04 on the passage; ADR 0008, consequences of 2026-12-09 |
| The judge prompt is the prompt that the test of 2026-12-04 ran, `system("v4")`. | v1 | Decided | ADR 0004, consequence of 2026-12-04 on the third and fourth rule |
| Judge rule: an answer with a correct main point and a wrong side detail does not get move on. | v1 | Decided | ADR 0004, consequences |
| Judge rule: an answer to one part of a question that asks more does not get move on. | v1 | Decided | ADR 0004, consequences |
| Judge rule: the rule against copies names word-for-word copies of the passage only. | v1 | Decided | ADR 0004, consequences |
| Judge rule: a statement that the passage does not mention is not wrong for that reason. | v1 | Decided | ADR 0004, consequence of 2026-12-04 |
| Judge rule: the judge reads the question first. It does not require a part of the mastery criterion that the question does not ask for or already states. | v1 | Decided | ADR 0004, consequence of 2026-12-04 |
| Judge rule: where a mastery criterion and the learner's version of a statement disagree, the learner's version wins. | v1 | Trial | ADR 0006, check section, point 11 |
| The learner sees the judge's reason for a gap in one sentence. | v1 | Decided | Map, [#10][t10] |
| The reason that the learner reads says more with each try. After the first try, it says where the gap is. After the second try, it gives a stronger hint that names the missing part. | v1 | Decided | ADR 0004, consequences; [#36][t36] |
| The reason that the learner reads never gives the full correct answer. The tutor gets the full reason on every try. | v1 | Decided | ADR 0004, consequences; [#36][t36] |

## The final assessment

| Rule | v1 or later | Status | Held in |
|---|---|---|---|
| The final assessment is required. A session is complete only with it. | v1 | Trial | ADR 0003, note of 2026-12-08; `GLOSSARY.md` |
| The final assessment opens only after every objective has had its quiz. It has no early start, and the learner chooses the day. | v1 | Trial | ADR 0003, note of 2026-12-08; [review of 2026-12-08][c-review], point 8 |
| Before the start, Suro reminds the learner of each open gap, and says that it is better to work on the gaps first. A learner can still start with open gaps. | v1 | Trial | [Review of 2026-12-08][c-review], point 8 |
| The final assessment covers every concept that is not skipped and not unavailable. | v1 | Trial | `GLOSSARY.md`; ADR 0003, note of 2026-12-08 |
| The final assessment runs one objective at a time. The verdicts come after each objective, and the learner continues or pauses. | v1 | Trial | [Review of 2026-12-08][c-review], point 9 |
| Every question of the final assessment is new. It never asks a quiz question again. | v1 | Trial | [Review of 2026-12-08][c-review], point 10 |
| The question writer, a separate model call, writes the questions of the final assessment. It writes each one with a short answer and a mastery criterion. | v1 | Trial | ADR 0004, "The names" and the note of 2026-12-09 on the question writer |
| The question writer gets the pages of the objective, the questions that the learner already got on those concepts, and Suro's explanation of each concept as text to avoid. It gets no teaching conversation. | v1 | Trial | ADR 0004, note of 2026-12-09 on the question writer |
| Plain code shows each question of the question writer word for word. | v1 | Agent's part | ADR 0004, consequence of 2026-12-09 on the question writer |
| A fact, a definition, and an idea each get 1 new question. The question asks the learner to use the concept on a case that the material does not give. | v1 | Trial | ADR 0003, notes of 2026-12-09 |
| A fact or a definition has no new case, so its question asks for the fact in a new way. | v1 | Agent's part | ADR 0003, note of 2026-12-09 |
| A procedure or a calculation gets a second question, which asks the learner to explain why the procedure works. The question writer writes it. | v1 | Trial | ADR 0003, later note of 2026-12-09; ADR 0004, consequence of 2026-12-09 |
| A procedure is at mastery in the final assessment only with a move on for both of its questions. | v1 | Agent's part | ADR 0003, later note of 2026-12-09 |
| The final assessment has a limit of 30 questions. Under the limit, every concept gets one question first, and the second questions go to the procedures that needed the most tries. | v1 | Agent's part | ADR 0003, later note of 2026-12-09 |
| After a probe, the learner gets one more new question, outside the limit of 30. If that answer has no move on either, the concept is a gap. | v1 | Trial | ADR 0003, later note of 2026-12-09; [review of 2026-12-08][c-review], point 12 |
| After a reteach, the concept is a gap at once. The learner closes it through "work on a gap now". | v1 | Trial | ADR 0003, later note of 2026-12-09 |
| The question writer writes the one more question after a probe. | v1 | Agent's part | ADR 0004, consequence of 2026-12-09 on the question writer |
| The final assessment has the last word on a concept. A move on in it closes a gap that a quiz left, and a concept that ends it with no move on is a gap. | v1 | Trial | ADR 0003, note of 2026-12-08; `GLOSSARY.md` |
| The learner never takes the whole final assessment again. The learner closes a gap that it leaves through "work on a gap now". | v1 | Trial | [Review of 2026-12-08][c-review], point 13 |
| Plain code applies the fixed rules of the final assessment: when it opens, the number of new questions, the limit of 30, the one more question, and the moment when a session is complete. | v1 | Trial | ADR 0004, consequences of 2026-12-08 and 2026-12-09 |
| v1 does not use a joined question, which is one question on 2 or 3 linked concepts. That changes only if the build's test passes and the owner then decides. | v1 | Trial | ADR 0004, consequence of 2026-12-09 on the joined question |

## A doubted or disputed statement of the material

Every rule of ADR 0006 is a trial, and no test ran.

| Rule | v1 or later | Status | Held in |
|---|---|---|---|
| A statement of the material brings no penalty in an answer that the learner wrote before they took another version. | v1 | Trial | ADR 0006, the decision, point 1 |
| When the learner opens an objective, a check reads the pages of that objective and names every statement that the model doubts. It runs before the first teaching call of that objective. | v1 | Trial | ADR 0006, check section, point 1 |
| The check for doubted statements is its own model call. It decides nothing: its doubt only picks what Suro searches for. | v1 | Agent's part | ADR 0006, check section, parts from the agent; ADR 0004, consequence of 2026-12-09 on the check |
| Suro searches for a source for each doubted statement. A statement gets a card only when a checked source supports another version. | v1 | Trial | ADR 0006, check section, point 2 |
| A doubt that rests only on the model's own knowledge shows no card. | v1 | Trial | ADR 0006, check section, point 2 |
| The searches run while the learner starts the objective. A card must be ready before the tutor teaches the concept of its statement. | v1 | Agent's part | ADR 0006, check section, parts from the agent |
| The session continues while a card is open. Suro has no state for a session that waits. | v1 | Trial | ADR 0006, check section, point 3 |
| A session cannot be complete while a card is open. | v1 | Trial | ADR 0006, check section, "What this changes" |
| The learner sees the card when they reach the concept of that statement. | v1 | Trial | ADR 0006, check section, point 4 |
| The card shows the correction and asks for one of three choices: keep the material's version, take the correction, or write their own correction. | v1 | Trial | ADR 0006, check section, point 4 |
| The correction on a card is the version of the checked source. | v1 | Agent's part | ADR 0006, check section, parts from the agent |
| Plain code matches the page of a statement to a concept. The learner gets the card at the first concept of that page that they reach. | v1 | Agent's part | ADR 0006, check section, parts from the agent |
| Suro warns once for a statement, and saves the card. | v1 | Trial | ADR 0006, the decision, point 7, and "What v1 builds" |
| The tutor gets the statement and the source when it teaches that concept, so that it does not teach the doubted version as a plain fact. | v1 | Agent's part | ADR 0006, check section, parts from the agent |
| No question on that concept runs until the learner chooses. That covers a practice question, a quiz question, a question for a new try, and a question of the final assessment. | v1 | Trial | ADR 0006, check section, point 5 |
| The other concepts of the objective stay open while a card waits for the choice. | v1 | Trial | ADR 0006, check section, point 5 |
| The choice is about one statement. The rest of the material stays as it is, and the material still sets the scope of what Suro teaches and checks. | v1 | Trial | ADR 0006, the decision, point 3 |
| Plain code saves the statement, the versions, and the choice in the records of the session. | v1 | Trial | ADR 0006, the decision, point 4 |
| The tutor, the judge, and the question writer use the version that the learner chose. They get it from the records of the session. | v1 | Trial | ADR 0006, check section, point 6; ADR 0004, consequence of 2026-12-09 on the check |
| No earlier verdict changes, and the learner can change the choice later. | v1 | Trial | ADR 0006, the decision, point 5 |
| After the learner takes another version, the material's old version counts as an error in a later answer. | v1 | Trial | ADR 0006, check section, "What this changes"; ADR 0006, consequences |
| After the learner takes the correction or writes their own, one model call rewrites the name of the concept, its quiz questions, and their mastery criteria with the version that the learner chose. | v1 | Trial | ADR 0006, check section, point 10 |
| The rewrite returns a question unchanged when the question does not depend on the statement. It returns each question with its own mastery criterion. | v1 | Trial | ADR 0006, check section, point 10; ADR 0004, last consequence of 2026-12-09 |
| The rewrite runs while the tutor teaches the concept. The quiz of that concept waits for it only if it has not ended. | v1 | Trial | ADR 0006, check section, point 10 |
| After "keep the material's version", nothing is rewritten. | v1 | Trial | ADR 0006, check section, point 10 |
| Plain code shows each rewritten question word for word. | v1 | Trial | ADR 0004, last consequence of 2026-12-09 |
| The question writer makes the rewrite. | v1 | Agent's part | ADR 0006, check section, "Not decided"; ADR 0004, last consequence of 2026-12-09 |
| The rewrite covers the concepts of the statement's page. For a concept of another page that builds on the statement, the judge rule on the learner's version is the only guard. | v1 | Trial | ADR 0006, check section, note on points 10 and 11 |
| The judge names each statement that it doubts in a field of its reply. For each one, it says whether the pages of the concept state it. | v1 | Trial | ADR 0004, consequence of 2026-12-07 on the judge's reply; ADR 0005, consequences |
| The one-call reply of the judge is the first choice: the verdict, its reason, each doubted statement, and the verdict both ways. | v1 | Trial | ADR 0004, consequence of 2026-12-09 on the second form |
| The verdict both ways is in v1 for one case only: a statement that the judge's own pages state. | v1 | Trial | ADR 0004, consequence of 2026-12-07 on the judge's reply; ADR 0006, "What v1 builds" |
| A second form of the judge's reply is the fallback. Its first call gives the verdict and the reason only. A second call runs only after a verdict that is not move on. | v1 | Trial | ADR 0004, consequence of 2026-12-09 on the second form |
| In the second form, the second call gets the answer, the reason, and the same pages. It says whether the reason rests on a statement that the pages state, and it gives the verdict without that statement. | v1 | Trial | ADR 0004, consequence of 2026-12-09 on the second form |
| The build keeps the one-call reply only if it gives no more wrong move on verdicts than the second form. | v1 | Trial | ADR 0004, consequence of 2026-12-09 on the second form |
| In the second form, a warning appears only after a verdict that is not move on. | v1 | Agent's part | ADR 0004, consequence of 2026-12-09 on the second form |
| When the judge doubts a statement of the material in an answer, and the statement has no card, Suro gives no verdict on that answer and searches first. | v1 | Trial | ADR 0006, check section, point 7 |
| In either form of the reply, when the judge says that its reason rests on a statement that the pages state, code holds the verdict and searches first. | v1 | Trial | ADR 0004, consequence of 2026-12-09 on the check |
| If that search ends with a checked source, the learner gets the card and chooses a version. Suro then asks a new question on the concept. | v1 | Trial | ADR 0006, check section, point 7 |
| If that search ends with no checked source, the verdict comes, and it does not count the statement. | v1 | Trial | ADR 0006, check section, point 7 |
| With that verdict, the learner gets a short note that Suro could not confirm the statement. The note gives no correction and no choices, and nothing waits for it. | v1 | Trial | ADR 0006, check section, point 8 |
| The words of the note do not assume that the learner is a student, so the note does not say "ask your teacher". | v1 | Trial | ADR 0006, check section, point 8 |
| The tutor does not warn in its own words. When it doubts a statement of the material while it teaches, it marks the statement in a field of its reply, and code runs the same search. | v1 | Trial | ADR 0006, check section, point 9 |
| A checked source for the tutor's doubt gives the same card. | v1 | Trial | ADR 0006, check section, point 9 |
| Suro searches once for a statement. A statement that the check already searched gets no second search when the tutor or the judge doubts it. | v1 | Agent's part | ADR 0006, check section, parts from the agent |
| A statement that contradicts the judge's own pages counts as an error, with no search. | v1 | Trial | ADR 0004, consequence of 2026-12-07 on the judge's reply; [list on ticket 42][t42-list] |
| For a statement that the learner added, the verdict comes first. Code then searches for a source for one doubted statement of the answer, and the search does not change the verdict. | v1 | Trial | ADR 0005, consequence of 2026-12-07 and later note of 2026-12-09; [list on ticket 42][t42-list] |
| The result of that search shows as a card. A statement of the learner with no source gets the label "Not confirmed". | v1 | Trial | ADR 0005, consequence of 2026-12-07; [list on ticket 42][t42-list] |
| For a statement that the learner added, the search runs before the verdict, and the judge gives its verdict both ways. A source that contradicts the statement makes it an error, and a supporting source brings no penalty. | After the testers | Trial | ADR 0005, consequence of 2026-12-07; ADR 0004, consequence of 2026-12-07 on the judge's reply |
| With no source, a statement that the learner added gets the label "Not confirmed" and counts neither way. | After the testers | Trial | ADR 0005, consequence of 2026-12-07 |
| The learner can start one more search from a "Not confirmed" card, with the control "Search again". | After the testers | Trial | ADR 0005, consequence of 2026-12-07; Map, Out of scope |
| Code searches for at most three doubted statements of one answer at the same time. It takes the worst verdict among the statements that a source contradicts. | After the testers | Trial | ADR 0004, consequence of 2026-12-07 on the judge's reply |
| With no source, a fix from the model carries the label "Suro's suggestion". | After the testers | Trial | ADR 0006, the decision, point 2, and "What v1 builds"; Map, "Text or a task" |

## The source search

| Rule | v1 or later | Status | Held in |
|---|---|---|---|
| For a fact from outside the material, Suro always looks for a source that the learner can check. Suro labels an outside fact that has no source. | v1 | Decided | Map, Notes |
| Suro's server runs every search, and plain code starts every search. The tutor does not search, and it does not write the sourced answer. | v1 | Decided | ADR 0005, intro and point 1 |
| The tutor marks each outside fact that it states while it teaches, in a field of its reply. | v1 | Trial | ADR 0005, point 1; Map, Out of scope, line of [#50][t50] |
| Suro searches first and writes second. The tutor restates the learner's question as one sentence that stands alone, and code uses that sentence as the first query. | v1 | Decided | ADR 0005, point 2 |
| When the claim exists before the search, Suro looks for a page that supports the claim. That covers a fact that the tutor marked, a statement that the judge or the tutor doubts, and a statement that the check names. | v1 | Decided | ADR 0005, considered options; ADR 0005, consequences of 2026-12-09 |
| A search query "holds only the subject", in general words. It gives no name of a person, "no place of study or work", and nothing about the learner. | v1 | Trial | ADR 0005, consequence of 2026-12-09 on the query |
| A doubted statement of the material is restated as a general claim, and not copied from the page. | v1 | Trial | ADR 0005, consequence of 2026-12-09 on the query |
| Plain code removes email addresses and phone numbers from every query. | v1 | Trial | ADR 0005, consequence of 2026-12-09 on the query |
| Suro's server calls the search service and fetches each page itself. Code applies the block list before a fetch. | v1 | Decided | ADR 0005, point 3 |
| The quote always comes from Suro's own copy of the page. | v1 | Decided | ADR 0005, point 3 |
| The fetch code refuses private addresses, and it limits the size and the time of a fetch. The fetch header holds no personal data. | v1 | Decided | ADR 0005, consequences; Map, [#18][t18] |
| A fetched page is untrusted input. Code removes scripts, comments, and hidden elements before a model reads a page. | v1 | Decided | ADR 0005, consequences |
| The writer and the checker have no tools, no material, and no learner data. The checker reports a block that gives instructions, and Suro then drops the page. | v1 | Decided | ADR 0005, consequences |
| v1 runs no browser for a fetch. A page that needs JavaScript, or a site that refuses the fetch, gives no source. | v1 | Decided | ADR 0005, consequences |
| Three model calls work on a search: the writer, the checker, and the reviewer. None of them reads the material. | v1 | Decided | ADR 0005, point 4 |
| The writer writes one to three sentences from the page text, in its own words. It cites a block of the page for each sentence, and a block is one or two sentences of the page. | v1 | Decided | ADR 0005, point 4 |
| The checker says whether each block supports its sentence. It gets the block and the paragraph around it as context, and code picks the paragraph. | v1 | Decided | ADR 0005, point 4 and consequence of 2026-12-07 |
| The reviewer can object to the fact. It can drop a source, and it never makes a fact count as true. | v1 | Trial | ADR 0005, point 4 and consequences |
| A source passes three checks: the link opens, the quote is on the page word for word, and the checker answers "supported". | v1 | Decided | ADR 0005, point 5; Map, [#12][t12] |
| A source passes a fourth check: the reviewer has no objection. | v1 | Trial | ADR 0005, point 5; Map, [#12][t12], note of 2026-12-05 |
| Plain code shows the checked answer word for word, with the link, the site name, and the date. | v1 | Decided | ADR 0005, point 6 |
| The quote is the cited block. The learner sees it only after they open it with a control. | v1 | Decided | ADR 0005, point 6 and consequence of 2026-12-05 |
| Code adds the checked answer to the tutor's conversation, and the tutor ties it back to the material. | v1 | Decided | ADR 0005, point 6 |
| Suro never shows its own outside fact before the checks end. The learner sees a status line until the source or the label is ready. | v1 | Decided | ADR 0005, point 7 |
| Suro saves each checked answer in the records of the session, and shows it again with its original date. | v1 | Decided | ADR 0005, point 8 |
| From the material, Suro shows the file name, the page, and the quote. | v1 | Decided | Map, [#18][t18] |
| The search service sits behind one piece of code, so that Suro can change it. | v1 | Decided | ADR 0005, consequences |
| Tavily is the search service until the build's comparison runs, with two attempts for each question. | v1 | Trial | ADR 0005, consequence of 2026-12-09 on the order; Map, Out of scope, line of [#47][t47] |
| The comparison sets the order of the services. The better of Tavily and Exa is first. The other one follows when the free searches end, if it passes. | v1 | Trial | ADR 0005, consequence of 2026-12-09 on the order |
| The Claude web search tool on Haiku 5.5 is the last service. | v1 | Trial | ADR 0005, consequence of 2026-12-09 on the order |
| With the first two services, code starts the search, no model can skip or refuse it, and the learner allowance pays nothing for it. | v1 | Trial | ADR 0005, consequence of 2026-12-09 on the order |
| Suro does not search Wikipedia, and no search runs through an MCP server. | v1 | Decided | Map, [#18][t18] |
| The label "Not sourced" means that a search ran and no source passed the checks. Suro then answers with that label. | v1 | Decided | ADR 0005, consequence on the labels; Map, [#12][t12] |
| The label "Source not checked" means that a model refused the check. | v1 | Decided | ADR 0005, consequence on the labels |
| The label "Not searched" means that the paid search did not run after two requests. The tutor then answers with that label. | v1 | Decided | ADR 0005, consequence on the labels; Map, [#18][t18] |
| For a verdict, "Source not checked", "Not searched", and a search that passes the limit on the wait count like "no source passed". | v1 | Decided | ADR 0005, consequence on the labels |

## Refusals by a model

The records say that most rules of the refusal decision are trials, and they do not say which. Each row from that decision has the status `Trial` here.

| Rule | v1 or later | Status | Held in |
|---|---|---|---|
| Suro logs every refusal, and always tells the learner. | v1 | Trial | Map, [#43][t43]; ADR 0003, note of 2026-12-09 |
| The split, the tutor, and the judge use the API's fallback, so Sonnet 5 can serve a reply when Sonnet 5.5 refuses. | v1 | Trial | ADR 0004, consequence of 2026-12-05 |
| A refused split offers "Try again" and "Delete". | v1 | Trial | Map, [#43][t43] |
| After a refused verdict, the tutor writes a new question on the same concept. | v1 | Trial | ADR 0004, consequence of 2026-12-05 |
| After a second refused verdict, code marks the concept as unavailable. | v1 | Trial | ADR 0003, later note of 2026-12-09; ADR 0004, consequence of 2026-12-09 |
| A refused explanation that opens a concept makes the concept unavailable. | v1 | Trial | ADR 0003, later note of 2026-12-09 |
| The tutor writes no replacement concept in v1. | v1 | Trial | ADR 0003, later note of 2026-12-09 |
| After a second refused verdict, the tutor writes a replacement concept from the same pages. It gets its own record and counts instead of the original. | After the testers | Trial | ADR 0003, notes of 2026-12-05 and 2026-12-09; Map, Out of scope |
| Code alone marks a concept as unavailable. An unavailable concept does not count toward mastery of the material. | v1 | Trial | ADR 0004, consequence of 2026-12-05; Map, [#43][t43] |
| After a refused verdict in the final assessment, Suro asks a new question on the same concept. If that verdict is refused too, code marks the concept as unavailable. | v1 | Trial | ADR 0004, consequence of 2026-12-08; [review of 2026-12-08][c-review], point 14 |
| The question writer writes the new question after a refused verdict in the final assessment. | v1 | Agent's part | ADR 0004, consequence of 2026-12-09 on the question writer |
| When Haiku 5.5 refuses the call of the source writer, Sonnet 5.5 repeats the call once. | v1 | Trial | ADR 0004, consequence of 2026-12-05; Map, [#43][t43] |
| A refused call of the source checker uses the API's fallback. With no reply, the label is "Source not checked". | v1 | Trial | ADR 0004, consequence of 2026-12-05 |
| Every refused call counts as paid. | v1 | Trial | Map, [#43][t43] |
| Suro adds no content filter of its own. The rules for a refusal handle a material that the model does not work with. | v1 | Trial | [Round 3][c-sort3] |

## Sign-in, places, and the waitlist

| Rule | v1 or later | Status | Held in |
|---|---|---|---|
| Learners are adults only. A birth-date question blocks an answer under 18, and Suro stores no birth date. | v1 | Decided | Map, Notes; Map, [#15][t15] |
| Suro asks no location question, and it stores no country. | v1 | Decided | Map, [#26][t26] |
| v1 signs in with a code by email only. | v1 | Trial | ADR 0007, consequence of 2026-12-08 |
| Supabase gives Suro its sign-in. A learner stays signed in until the learner signs out. | v1 | Decided | ADR 0007 |
| The browser uses Supabase for sign-in only. Suro's server makes every read and write of data, and Supabase's Data API is off. | v1 | Decided | ADR 0007 |
| Suro's server verifies the token of each request. A learner with no place gets nothing, whatever the token says. | v1 | Decided | ADR 0007, consequences |
| Suro's own sign-in has one kind of account, the learner. | v1 | Decided | ADR 0009, consequences |
| Resend's free plan sends the sign-in code, on a domain that the owner owns. | v1 | Decided | ADR 0007, consequences; Map, Notes |
| In an app's own browser, Suro shows "Open in your browser". | v1 | Trial | ADR 0007, consequence of 2026-12-08 |
| On Android, Suro also tries the jump from an app's own browser to the browser by itself. | v1 | Trial | [Review of 2026-12-08][c-review], point 17 |
| Suro has 20 places and no invite code. A place is given automatically. | v1 | Decided | Map, [#15][t15]; Map, [#21][t21] |
| A Supabase hook runs before an account is created. It refuses a disposable domain, and an address whose base form is already in use. | v1 | Decided | ADR 0007, consequences |
| Cloudflare Turnstile on the sign-in form is the bot check. | v1 | Decided | ADR 0007, consequences |
| One person with two real emails is an accepted risk. | v1 | Decided | Map, [#21][t21] |
| The owner removes a learner who is idle for 14 days. A learner who loses an idle place keeps the account and the records. | v1 | Decided | Map, [#21][t21]; ADR 0001, consequence of 2026-12-07 |
| When Suro is full, it offers a waitlist. | v1 | Decided | Map, [#21][t21] |
| A waitlist entry stays 3 months. | v1 | Trial | ADR 0007, consequences |
| Suro keeps a refused email and a "not eligible" mark for 12 months. | v1 | Decided | Map, [#21][t21] |

## Spending and limits

| Rule | v1 or later | Status | Held in |
|---|---|---|---|
| Suro's own Anthropic key pays for every learner, from the $100 of monthly API credits on the owner's plan. The owner adds no money. | v1 | Decided | Map, Notes; Map, [#14][t14] |
| The spending cap is $100 a month. Inside it, the learner pool is $80, and the owner's budget is $20. | v1 | Decided | Map, Notes |
| The credits reset on the 11th of each month. | v1 | Decided | Map, Notes |
| Each learner has a learner allowance of $4 a month, shown as a bar. | v1 | Decided | Map, [#15][t15] |
| A session that uses up the learner allowance pauses after the current step. | v1 | Decided | Map, [#15][t15] |
| When the learner pool reaches $80, Suro starts no new session until the reset. Every session in progress finishes its step and pauses. | v1 | Decided | Map, [#14][t14] |
| The page limit, the learner allowance, and the number of places are confirmed or changed from the ledger of the thin path, before the parts that show and enforce them are built. | v1 | Trial | Map, "A measurement for the build", note of 2026-12-09; [owner's reading][c-reading], change 4 |
| If Anthropic later says that plan credits may not pay for a public app, Suro stays a portfolio project that only the owner runs. | v1 | Decided | Map, Notes |

## Privacy and deletion

| Rule | v1 or later | Status | Held in |
|---|---|---|---|
| Suro builds its privacy work to the GDPR standard, with the duties of the Philippine Data Privacy Act on top. It publishes no compliance claim, and it does not market to the EU or the UK. | v1 | Decided | Map, Notes |
| v1 builds no duties from the privacy laws of other countries. The decision gets a review if Suro takes money, gets more than 20 places, or goes to other countries. | v1 | Decided | Map, [#26][t26] |
| Sign-up has one required consent checkbox. It also covers that the developer reads answers to check the judge, while Suro is in a test stage. | v1 | Decided | Map, [#45][t45] |
| Suro stores the text of each consent version with its date. | v1 | Decided | Map, [#45][t45] |
| The consent text names Google as a recipient, for the reading of a scan and a photo. The text is ready before a tester gives Suro a scan or a photo. | v1 | Trial | ADR 0008, consequences of 2026-12-09; [later comment of 2026-12-09][c-later], point 3 |
| "Delete account" withdraws consent and removes the learner's data, except what the place rules keep. | v1 | Decided | Map, [#45][t45] |
| Suro keeps the email and the month's spending of a deleted account until the reset date. | v1 | Decided | Map, "Text or a task", line on the privacy notice |
| A privacy notice page names the developer's contact. The other rights go by email. | v1 | Decided | Map, [#45][t45] |
| After a copyright complaint, the developer deletes the material and its session. | v1 | Decided | Map, [#45][t45] |
| After a leak, the developer emails the affected learners within 72 hours. | v1 | Decided | Map, [#45][t45] |
| Archive keeps everything of a session, with both copies of the file, so that the session can come back. | v1 | Decided | [Round 4][c-sort4], point 3 |
| Delete removes everything of a session: Suro's copy of the file, the file at Anthropic, the answers, the records, the saved sources, and the cards of disputed statements. | v1 | Decided | [Round 4][c-sort4], point 3 |
| Suro deletes the file at Anthropic and its own copy together, when the learner deletes the session or the account. | v1 | Decided | ADR 0001, consequences of 2026-12-07 |
| Suro deletes the index with the material. | v1 | Trial | ADR 0008, consequences |
| Suro deletes the text layer with the material. | v1 | Agent's part | ADR 0008, consequences of 2026-12-09 |
| "Last use" is the last day on which the signed-in learner made any request to Suro's server. Suro's database records that date for each learner. | v1 | Decided | ADR 0007, consequences |
| 6 months after the last use, Suro deletes the whole account, and the place goes with it. | v1 | Trial | ADR 0007, consequence of 2026-12-08; Map, [#21][t21], note of 2026-12-08 |
| The daily scheduled request does the same work as "Delete account", and keeps what "Delete account" keeps. | v1 | Trial | ADR 0007, consequence of 2026-12-08; [review of 2026-12-08][c-review], point 20 |
| A warning by email comes 14 days before the deletion. The owner sends it by hand and marks it as sent. | v1 | Trial | ADR 0007, consequence of 2026-12-08; [review of 2026-12-08][c-review], point 21 |
| If the owner has not sent the warning by the end of that day, Suro's server sends it through Resend. | v1 | Trial | ADR 0007, consequence of 2026-12-08 |
| Suro's server sends the owner three reminders, 21, 15, and 14 days before the deletion. A reminder names no learner: it gives the number of accounts and the date. | v1 | Trial | ADR 0007, consequence of 2026-12-08; [review of 2026-12-08][c-review], point 23 |
| Suro deletes only when a warning went out 14 days or more before. A signed-in request after the warning stops the deletion. | v1 | Trial | ADR 0007, consequence of 2026-12-08 |
| Suro's server sends two kinds of email: the reminders to the owner, and the warning that the owner did not send. The owner sends every other email by hand. | v1 | Trial | Map, Out of scope, note of 2026-12-08 |
| The privacy notice names both copies of a material: Suro's storage on Google Cloud, and the file at Anthropic. It says that Suro deletes a file at Anthropic at once, and that Anthropic deletes what it received within 30 days, or keeps flagged content longer. | v1 | Decided | Map, "Text or a task", line on the privacy notice |
| The privacy notice says that Suro keeps each judged answer, and that the owner can read answers to check the judge. | v1 | Decided | Map, "Text or a task", line on the privacy notice |
| The privacy notice names Supabase, Resend, and each search service. It says that a search query goes to that service. | v1 | Decided | Map, "Text or a task", line on the privacy notice; ADR 0005, consequence of 2026-12-09 on the query |
| The privacy notice names Google for the reading of a scan and a photo. | v1 | Agent's part | ADR 0008, consequences of 2026-12-09 |
| The privacy notice states the waitlist, the periods of the place rules, the deletion of the whole account 6 months after the last use, and the warning 14 days before. | v1 | Decided | Map, "Text or a task", line on the privacy notice |
| The privacy notice says that Suro keeps notes on each page of a material, and deletes them with the material. | v1 | Decided | Map, "Text or a task", line on the privacy notice |
| The privacy notice asks a learner with a concern to contact the developer first. | v1 | Decided | Map, "Text or a task", line on the privacy notice |
| Suro's terms carry the notice that a fact in an answer can be wrong, and an acceptable-use rule. They say that Philippine law governs them, and they limit the developer's liability. | v1 | Decided | Map, "Text or a task", line on the terms; Map, [#26][t26] |

## Hosting and the admin page

| Rule | v1 or later | Status | Held in |
|---|---|---|---|
| The frontend is React with TypeScript, as a static build on Cloudflare Pages. | v1 | Decided | Map, Notes; ADR 0002 |
| The backend is Python with FastAPI, on Google Cloud Run in Singapore. | v1 | Decided | ADR 0002 |
| If Cloud Run fails a check of the first build issue, the next hosts are Railway Hobby and then Render Starter. | v1 | Decided | ADR 0002 |
| The Cloud Run cap is $20 a month, and it is set before any stranger gets the address. At the cap, Suro is offline until the first day of the next month, unless the owner lifts the cap. | v1 | Decided | ADR 0002 |
| The service runs at most one copy at a time. | v1 | Decided | ADR 0002, consequences |
| The server sleeps when idle. The frontend shows a waiting message and retries by itself, so that a learner never needs a refresh. | v1 | Decided | ADR 0002, consequences |
| One always-warm copy of the server goes on only if the measured wait is too long. | v1 | Decided | ADR 0002, consequences |
| The bucket for the materials is in Singapore, and it bills outside the Cloud Run cap. A budget alert at $10 on the billing account guards it. | v1 | Decided | ADR 0002, consequences |
| Hosting uses free plans. The exceptions are Cloud Run, which needs a payment card, and the domain for the email service. | v1 | Decided | Map, Notes |
| One Supabase project in Singapore, on the free plan, holds the sign-in and the Postgres database. | v1 | Decided | ADR 0007 |
| One scheduled request each day makes Suro run a small database query, so that Supabase does not pause the project. | v1 | Decided | ADR 0007, consequences |
| v1 has no scheduled backup. The owner exports the database by hand before each change to its structure. | v1 | Decided | ADR 0007, consequences |
| The owner does the admin actions on an admin page. Cloudflare Access is in front of it, lets in only the owner's email address, and asks for a one-time PIN by email. | v1 | Trial | ADR 0009, intro and point 2 |
| The admin page is a separate site on Cloudflare. It is not a part of the learner app. | v1 | Agent's part | ADR 0009, point 1 |
| The admin actions are under one admin path of Suro's server. One check there verifies the token of Cloudflare Access for every request. | v1 | Agent's part | ADR 0009, point 3 |
| The server refuses a request to the admin path with no valid token, also when the request goes straight to the address on Cloud Run. | v1 | Agent's part | ADR 0009, point 3 |
| The lists of the admin page are saved views in the database: the learners with "idle" and "at the limit", the waitlist, the flags, the accounts near their deletion, and the month's count of searches. | v1 | Agent's part | ADR 0009, point 4 |
| Admin functions in Suro's server code do the actions, and each one checks its own input. The page asks for a confirmation before a deletion. | v1 | Agent's part | ADR 0009, point 5 |
| Removing a learner deletes the files at Anthropic, the copies in the bucket, and the rows together, in one action. | v1 | Agent's part | ADR 0009, point 5 |
| Admin actions: remove a learner, clear a "not eligible" mark, review a flag, and change the number of places. | v1 | Decided | Map, "Text or a task", line on the admin actions |
| Admin actions from the place rules: see the idle places and the waitlist, remove a learner as idle or as a duplicate, and send each email by hand. | v1 | Decided | Map, "Text or a task", line on the admin actions |
| Admin actions from the source decision: see when the free searches of the month ended, and add a domain to the block list. | v1 | Decided | Map, "Text or a task", line on the admin actions |
| Admin actions from the decision of 2026-12-08: see the accounts that are near their deletion, and mark a warning as sent. | v1 | Trial | Map, "Text or a task", line on the admin actions |
| Admin action: read the feedback of the learners. It comes with the feedback page. | After the testers | Trial | Map, "Text or a task", line on the admin actions |

## The model calls and their settings

| Rule | v1 or later | Status | Held in |
|---|---|---|---|
| A model call returns text or a verdict, and it never changes a record. Plain code saves each reply and applies the fixed rules. | v1 | Decided | ADR 0004; ADR 0005, consequences |
| Sonnet 5.5 does the split. | v1 | Decided | Map, [#24][t24] |
| The tutor runs on Sonnet 5.5 at medium effort. If the tutor does not teach well, the level goes to high. | v1 | Decided | ADR 0004, consequence of 2026-12-04 on the tutor |
| The judge runs on Sonnet 5.5 at high effort, until the build's comparison at low, medium, and high effort reports. If a lower effort passes the same lines, the owner decides the setting again. | v1 | Decided | ADR 0004, consequences of 2026-12-04 and 2026-12-09 on the effort |
| If the verdicts are not good in real sessions, Opus 5.5 becomes the judge. | v1 | Decided | ADR 0004, consequence of 2026-12-04 on the effort |
| The source writer runs on Haiku 5.5. | v1 | Trial | ADR 0005, note on the test of 2026-12-07 |
| The source checker runs on Sonnet 5.5, at low effort. | v1 | Decided | ADR 0005, note on the test of 2026-12-07 and consequence of 2026-12-07 on the paragraph |
| The reviewer runs on Sonnet 5.5, at low effort. | v1 | Trial | ADR 0005, note on the test of 2026-12-07 |
| Every tutor call in a session has one model, one system text, one effort level, and one reply format. The tutor cannot raise its effort for one hard message. | v1 | Decided | ADR 0004, point 6 and consequences |
| In a tutor call, the instruction for the job comes after the pages of the current objective and the index. | v1 | Trial | ADR 0004, note of 2026-12-08 on point 6 |
| The stored copy of a tutor call holds the pages of one objective and the index, so a new objective pays for one new write. | v1 | Trial | ADR 0008, consequences |
| No job uses the advisor tool in v1. Where a second opinion is needed, code calls a stronger model directly. | v1 | Decided | ADR 0004, point 7 |
| The tutor's reply has fields for the kind of a learner's question, the stand-alone question, the missing idea, and each marked outside fact. | v1 | Decided | ADR 0005, consequences |
| The tutor's reply has a field for a page that it lacks, and a field for a statement of the material that it doubts. | v1 | Trial | ADR 0004, consequences of 2026-12-08 and 2026-12-09 |
| Every tutor call carries every field, because a session has one reply format. | v1 | Decided | ADR 0005, consequences; ADR 0004, consequence of 2026-12-09 on the check |
| The judge can run on a different model than the tutor, because it does not share the stored copy. | v1 | Decided | ADR 0004, consequences |
| The build must enforce the length of the source writer's answer, which is one to three sentences. | v1 | Decided | Map, "Text or a task", line on the prompts |

## Tests and measurements for the build

| Test or measurement | What it decides | Held in |
|---|---|---|
| The checks of the first build issue on the first real deployment: a stream of several minutes, a 25 MB material, the wake-up time, and the effect of the Cloud Run cap on an always-warm copy. | Whether Cloud Run stays the host, and whether one always-warm copy goes on. | ADR 0002; [#17][t17] |
| The checks of the sign-in and the database: that Supabase counts the scheduled request as activity, what a pause does to sign-in, how long a restore takes, that the bot check is in the free plan, and that Cloud Run reaches the database through the shared pooler. | Whether the choice of Supabase's free plan holds. | Map, "A measurement for the build"; ADR 0007, consequences |
| The sign-in in Safari, which can end after 7 days with no visit, and the sign-in from a link opened in the Facebook app, with the code by email. | Whether the sign-in works for the first testers. | Map, "A measurement for the build"; [comment on ticket 17][t17-checks] |
| The first invoice of Google Cloud. | Whether the monthly credit pays for the bucket. | Map, "A measurement for the build" |
| Cloudflare Access with the token check on the admin path. | Whether the admin page is safe to use. | ADR 0009, consequences; [comment on ticket 17][t17-checks] |
| The table editor of the Supabase dashboard with the Data API off. | Whether the owner can read and correct a row when the admin page does not work. | ADR 0009, consequences; [comment on ticket 17][t17-checks] |
| The thin path, which is the second build issue. For the owner's account, it uploads a material, runs the reading check and the split, runs the check for doubted statements on one objective, teaches that objective, and gives its quiz. Every AI call writes a ledger line. | The page limit, the learner allowance, and the number of places. | [Owner's reading][c-reading], change 4; Map, "A measurement for the build" |
| The cost of a real session, with pauses over 5 minutes and work over several days. It also tests the 1-hour stored copy. | The page limit, the learner allowance, the number of places, and the allowed overrun of a session. | Map, "A measurement for the build"; ADR 0008, consequences |
| What bounds the cost of the OCR. | The guard on that cost, because the Cloud Run cap does not cover it. | ADR 0008, consequences of 2026-12-09 |
| A test set of real materials in English, Filipino, and mixed text, with phone photos. | The reading accuracy, the browser photo checks, the accuracy of the OCR, and how reliably the model reports a page that it could not read. | Map, "A measurement for the build"; ADR 0008, consequences of 2026-12-09 |
| Haiku 5.5 beside Google's OCR, on poor photos of pages with known text. The owner sets the pass line first. | The reader of a scan and a photo for the text layer. | ADR 0008, consequences of 2026-12-09; Map, "A measurement for the build" |
| How often the tutor names the right page from the index, for a question whose answer is outside its pages. The owner sets the pass line first. | Whether the index is enough, and whether embeddings are worth a test. | ADR 0008, consequences; Map, "A measurement for the build" |
| How often each way finds the page, and how often the model and the OCR disagree. | Whether Suro adds the call on the whole material or the embeddings. | ADR 0008, consequences of 2026-12-09 |
| The comparison of the pages of the concept with the quote as the judge's passage, at low, medium, and high effort, on 3 runs. It records the verdicts, how often 3 runs agree, the cost, and the time of a verdict. | The judge's passage, which is provisional, and the judge's effort level. | ADR 0004, consequence of 2026-12-09 on the effort; [#41][t41] |
| The stricter rule for the mastery criterion inside the split call, with the pages as the passage. | Whether the split prompt changes. | Map, Out of scope, line of [#41][t41] |
| A second look at other pages of the material, for a true statement that the judge cannot find on its pages. | Whether the second look goes into v1. It does if the build counts many such cases. | Map, Out of scope, line of [#40][t40]; [correction to round 3][c-corr3] |
| The two forms of the judge's reply on the same answers. The test also shows whether the list of doubted statements makes the judge lenient. | Which form of the reply v1 keeps, and whether the build trusts a verdict from the one-call reply. | ADR 0004, consequence of 2026-12-09 on the second form; Map, "A measurement for the build" |
| The judge with the pages of the concept, on a question that asks the learner to use the concept on a new case. | Whether the judge works for the questions of the final assessment. | ADR 0004, consequence of 2026-12-09; Map, "A measurement for the build" |
| The judge's input with Suro's explanation and the earlier tries, and a copy of a sentence other than the quote. | Whether point 4 of ADR 0004 stays. | ADR 0004, point 4 and considered options; Map, "A measurement for the build" |
| A check of the judge on fresh answers from real testers. It counts wrong move on verdicts and wrong denials. | Whether the judge's strictness and the way to write the mastery criterion hold. | Map, "A measurement for the build" |
| A joined question in the final assessment, with one verdict for each concept. The owner sets the pass line first. | Whether the owner can decide to use a joined question in v1. | ADR 0004, consequence of 2026-12-09 on the joined question |
| The writer of a question for a new try: the tutor in its conversation, against a separate call with no conversation. | Who writes a question for a new try. | ADR 0004, consequence of 2026-12-09 on the question writer; Map, "A measurement for the build" |
| How often the second verdict on a concept differs from the first in a quiz, for each kind of concept. | Whether an idea needs its second quiz question. | ADR 0003, note of 2026-12-09; Map, "A measurement for the build" |
| The parts of the required final assessment that no test covers: the one more question, and how many wrong gaps a learner gets. | Whether the one more question works. | Map, "A measurement for the build"; [review of 2026-12-08][c-review], point 12 |
| The note after a pause that plain code builds. | Whether point 8 of ADR 0004 stays. | Map, Out of scope, line of [#30][t30] |
| The check for doubted statements on a real material: how many statements it doubts, how many doubts are false alarms, how many searches it causes, and how often a real mistake finds no checked source. The thin path counts the doubts first. | Whether Suro changes to a narrower check, only for a statement that a mastery criterion rests on. | Map, "A measurement for the build"; ADR 0006, check section |
| A material with a planted mistake. After the learner takes the correction, an answer with the corrected value gets move on, and an answer with the old value does not. | Whether the rewrite and the judge rule on the learner's version work, and whether the material's old version counts as an error. | ADR 0006, check section, note on points 10 and 11; Map, "A measurement for the build" |
| How often a false statement that a learner added ends as "Not confirmed". It waits with the search before the verdict, which is built after the testers. | Whether the rule on a statement that the learner added changes. | Map, "A measurement for the build"; ADR 0005, consequence of 2026-12-07 |
| A count of refusals on built requests, and whether Suro's rules get past a refusal. | Whether the trials of the refusal decision hold, and whether the replacement concept is worth building. | Map, Out of scope, line of [#46][t46] |
| The comparison of the search services, with the rule on what a query holds. It also counts the failed fetches. | The order of the services. | ADR 0005, consequence of 2026-12-09 on the order; Map, Out of scope, line of [#47][t47] |
| A count of the outside facts that the tutor states with no mark. | Whether the tutor's marks are enough. A checker call on each teaching message is the fallback. | Map, Out of scope, line of [#50][t50] |
| A sample of real search queries, counted for a personal detail. | Whether the rule on a query keeps personal details out. | ADR 0005, consequence of 2026-12-09 on the query |
| A guard against an instruction in a fetched page that does not name an AI. | Whether the guards of the source search are enough. | Map, "A measurement for the build" |
| How to measure whether the tutoring is good for real learners, after the testers start. | When the tutor's settings change. | Map, "A measurement for the build" |
| A softer rule for the split, such as "a quiz question has at most two parts". The owner considers it only if questions with several parts are a problem in real sessions. | Whether the split gets that rule. | Map, "A measurement for the build" |
| A Gotenberg test on Cloud Run, only if the owner wants slides and Word files. | Whether Suro can accept slides and Word files. | ADR 0002, consequences |

## Built after the testers

The rule tables hold each of these parts in a row with "After the testers". This list is an index.

- The search before the verdict for a statement that the learner added, with the verdict both ways. See "A doubted or disputed statement of the material".
- Three searches at the same time for one answer. See the same section.
- The control "Search again" on a "Not confirmed" card. See the same section.
- The fix with the label "Suro's suggestion". See the same section.
- The replacement concept after a refusal. See "Refusals by a model".
- The feedback page. See "Teaching and the session flow".
- The admin action "read the feedback of the learners". See "Hosting and the admin page".

Held in: Map, Out of scope, the line "Built after the testers" with its note of 2026-12-09, and the [list on ticket 42][t42-list].

Three parts wait in the records with no label "after the testers", so they have no row:

- Sign-in with Google. ADR 0007 says that it "waits".
- The second look at other pages of the material. The map moved its test to the build.
- Embeddings and the tutor's call on the whole material. ADR 0008 says that Suro adds them only if the build's counts call for them.

## Out of scope

From the map's section "Out of scope":

- Payments.
- A learner's own API key.
- The owner's own money for AI usage.
- Minors.
- Exam preparation.
- Learner-chosen topics without a material.
- A native mobile app.
- Scale.
- Handwritten materials.
- The owner's tasks outside the app.
- A page-range picker for a material over the page limit.
- Slides and Word files, for now.
- A comparison of models as the tutor.
- Reminders and review scheduling, in v1.
- Sign-in with Google, in v1.
- Embeddings and a vector search, in v1.
- The learner's choice of the number of questions in the final assessment, which is not decided.

The same section of the map also lists the tests that the owner moved to the build. They are under "Tests and measurements for the build" in this file.

[map]: https://github.com/calmxz/Suro/issues/1
[c-sort1]: https://github.com/calmxz/Suro/issues/1#issuecomment-7482413983
[c-sort3]: https://github.com/calmxz/Suro/issues/1#issuecomment-7482752562
[c-sort4]: https://github.com/calmxz/Suro/issues/1#issuecomment-7483053804
[c-corr]: https://github.com/calmxz/Suro/issues/1#issuecomment-7483528303
[c-corr3]: https://github.com/calmxz/Suro/issues/1#issuecomment-7483764978
[c-review]: https://github.com/calmxz/Suro/issues/1#issuecomment-7513991563
[c-text]: https://github.com/calmxz/Suro/issues/1#issuecomment-7538054535
[c-questions]: https://github.com/calmxz/Suro/issues/1#issuecomment-7539703720
[c-later]: https://github.com/calmxz/Suro/issues/1#issuecomment-7540070958
[c-reading]: https://github.com/calmxz/Suro/issues/1#issuecomment-7549436530
[t42-list]: https://github.com/calmxz/Suro/issues/42#issuecomment-7483516048
[t17-checks]: https://github.com/calmxz/Suro/issues/17#issuecomment-7549204830
[t8]: https://github.com/calmxz/Suro/issues/8
[t9]: https://github.com/calmxz/Suro/issues/9
[t10]: https://github.com/calmxz/Suro/issues/10
[t11]: https://github.com/calmxz/Suro/issues/11
[t12]: https://github.com/calmxz/Suro/issues/12
[t14]: https://github.com/calmxz/Suro/issues/14
[t15]: https://github.com/calmxz/Suro/issues/15
[t17]: https://github.com/calmxz/Suro/issues/17
[t18]: https://github.com/calmxz/Suro/issues/18
[t21]: https://github.com/calmxz/Suro/issues/21
[t24]: https://github.com/calmxz/Suro/issues/24
[t26]: https://github.com/calmxz/Suro/issues/26
[t30]: https://github.com/calmxz/Suro/issues/30
[t31]: https://github.com/calmxz/Suro/issues/31
[t32]: https://github.com/calmxz/Suro/issues/32
[t35]: https://github.com/calmxz/Suro/issues/35
[t36]: https://github.com/calmxz/Suro/issues/36
[t37]: https://github.com/calmxz/Suro/issues/37
[t40]: https://github.com/calmxz/Suro/issues/40
[t41]: https://github.com/calmxz/Suro/issues/41
[t43]: https://github.com/calmxz/Suro/issues/43
[t45]: https://github.com/calmxz/Suro/issues/45
[t46]: https://github.com/calmxz/Suro/issues/46
[t47]: https://github.com/calmxz/Suro/issues/47
[t50]: https://github.com/calmxz/Suro/issues/50
