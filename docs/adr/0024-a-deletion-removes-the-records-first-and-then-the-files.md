---
status: accepted
---

# A deletion removes the records first, and Suro tries the files again until they are gone

When the learner deletes a session, one transaction deletes all its records and lists its files. Suro then deletes each listed file: Suro's own copy, the file at Anthropic, and the file of each tutor conversation. A file whose deletion fails stays in the list, and Suro tries it again later. We chose this because the session is then gone for the learner at once, and because no file is forgotten when a service does not answer.

The owner decided points 1 to 5 on 2026-12-23, at the start of the work on [Keep, archive, and delete sessions](https://github.com/calmxz/Suro/issues/65). Point 1 answers the open point of ADR 0009 on a deletion that fails. The agent named points 6 to 10 before the build, and the owner did not object. The other points are the agent's part.

## The decision

1. **The records go in one transaction, and the files after it.** The table `files_to_delete` holds only the service that keeps a file and its name there. If the transaction fails, nothing changes, and the learner reads that Suro could not delete the session. If a file fails, the learner has nothing to repeat.
2. **Suro tries a listed file again at each start of the server and at each later deletion.** A file that is already gone counts as deleted.
3. **A material that the learner gives again continues its session, also an archived one.** Suro says so and pays nothing. If the earlier reading failed on Suro's side, Suro reads the material again in the same session. If the material was too long, or Suro could not read any page, Suro shows that message again, because a second reading would end in the same way. After a refused split, Suro waits for the choice of the learner: see ADR 0026. Since 2026-12-27, it does the same after a split that broke: see ADR 0012.
4. **A session has a name from the start:** the name of the file, or the first words of a text. The name from the split replaces it. The learner can rename the session at any time, and the split never replaces the learner's name.
5. **One real check proves the deletion at Anthropic,** with a small file that Suro made for it. On 2026-12-23, the file was gone after the deletion, and a second deletion of the same file passed.
6. **The browser checks the typed name, and the server does not.** The spec says that a check which only protects the learner's own session is advice. The check ignores capital letters, spaces around the name, and the form of quotes and dashes, because a keyboard does not type a curly quote. Suro also takes characters that nobody sees out of a name, such as the soft hyphen of a PDF.
7. **Suro refuses a deletion while a step of the learner runs,** also a step on another session. A step saves rows and uploads files.
8. **A judge call and a check for doubted statements do not stop a deletion.** When such a call ends after the deletion, only its ledger line is saved.
9. **The ledger keeps each line, with no link to the session.** The money already spent still counts for the month.
10. **A material from before this decision has no fingerprint.** If the learner gives it again, a new session starts.
11. **The fingerprint is a hash of the bytes and of the kind of the material.** It is in the row of the material, so it goes with the session.
12. **The deletion is the module `server/suro/sessions/deleting.py`.** A new table of a session joins `clear_session` there. A behavior test fails when a table keeps a row, or when the test has no row for a table.

## Considered options

- **Keep the session in the list until every part is gone.** It needs no new table. We rejected it because the learner must repeat the deletion, and a file stays at Anthropic for as long as the learner does not come back.
- **Delete the files first.** We rejected it because a failure after the first file leaves a session that looks whole and cannot continue.
- **Let the database delete the rows of a session by itself, with `ON DELETE CASCADE`.** We rejected it because it changes the constraints of about 15 tables, and the files need code in any case.
- **Show a button to read a failed material again.** The learner then needs one more step for what they asked for when they gave the material.

## Consequences

- **After a deletion, nobody can tell what that session cost.** Its ledger lines have no link to it, and its verdicts and doubted statements are gone, so the doubt report leaves it out. To keep a session for a measurement, such as [Measure real sessions and confirm the three limits](https://github.com/calmxz/Suro/issues/61), archive it.
- Nobody sees a file that stays in the list for a long time. The server log has an error for each try. [Warn and delete accounts with no use for 6 months](https://github.com/calmxz/Suro/issues/90) adds a daily request, which can try the list too.
- **A dump of the database still holds a deleted session,** with the text of the material and the answers. By ADR 0023, nothing deletes an old dump of `suro`. A nightly copy of the database online stays for 30 days: see ADR 0030. A restored dump brings the session back, and its files are gone. The time that a backup stays must be decided before the first testers: see [Open Suro to the first testers and review real sessions](https://github.com/calmxz/Suro/issues/107).
- **`suro` and `suro_dev` name the same files.** The deletion of a copied session in one database takes the files of the session in the other one. `docs/agents/paid-run.md` has the rule.
- A step that a server stop cut off blocks each deletion until it expires, after 2 hours at most: see ADR 0013.
- A change of the objectives now also lists the file of a conversation that a failed start left. Before, that file stayed at Anthropic with no record of it: see ADR 0020.
- Suro saves a file first and its name second. If the server stops between the two, or the database refuses the name, the file stays with no record of it, and no deletion finds it. This holds for a file at Anthropic, as in ADR 0014, and for Suro's own copy.
- A session that cannot go on does not start again when the learner gives its material again. The learner deletes it first. ADR 0022 has such a case.
- If the learner deletes a session while a call reads its file, that call can fail. The ledger then holds its line.
- Since 2026-12-28, Suro reads a PDF with no readable page again when the learner gives it again, because the OCR of ADR 0031 can read a scan that Suro refused before.
