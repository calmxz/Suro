# Paid run

A paid run sends a real material through the final code, with the real key. The tests cannot show what the real AI does, so the run is the only proof of a paid call.

## Do a paid run

1. Estimate the cost of the run from earlier calls of the same jobs in the ledger. Then propose the number of runs and a spending ceiling with a margin, and wait for the owner's answer.
2. Do steps 1 to 3 of "Start Suro" in `README.md`.
3. Run `uv run --env-file ../.env uvicorn suro.main:app --port 8000` in `server/`.
4. Give a new material, or find a material in the state "ready" whose teaching has not started.
5. Send the requests of the ticket with `uv run python -m tests.paid_run` in `server/`.
6. Keep the server logs in the folder `suro-paid-<ticket>` in the temporary folder of the system.
7. Read the cost after each request with the action `cost <since id>` of `paid_run.py`.
8. Read each reply as the learner sees it. Note each fault, also a fault outside the ticket.
9. Stop the server that you started.
10. Write the results and each fault in a comment on the ticket.
11. Add each file that the run left at Anthropic to the cleanup list in `docs/local/owner-tasks.md`.

Do not continue after a result that you did not expect. Each new request costs money.

## Queries

Run a query with `docker compose exec -T database psql -U suro -d suro -c "<query>"` in the repo root.

- **Materials and their pages that Suro can read:** `select m.id, m.kind, m.status, count(p.number) filter (where p.unreadable_reason is null) as readable_pages from materials m left join pages p on p.material_id = m.id group by m.id order by m.id`
- **Files that the run left at Anthropic:** `select 'material ' || id, file_id from materials where file_id is not null union all select 'conversation of material ' || material_id, file_id from tutor_conversations order by 1`

## Good to know

- The test materials of earlier runs are in `server/materials/`. Git ignores that folder.
- To try a setting, put it before the command of step 3: `SURO_TUTOR_ADVISOR=on uv run ...`. A conversation keeps the setting of its start.
- An objective has one tutor conversation with turns, and nothing starts it again. After its quiz, the action `start` opens the next objective. A start that failed can leave a conversation with no turn.
- To show what the tutor does after a pause with no wait of an hour, move the times of the turns and of the answers back: `update tutor_turns set created_at = created_at - interval '2 hours' where conversation_id = <id>`, and the same for `quiz_answers`. Suro finds the turn of a quiz answer by its time, so move both by the same interval.
- A request to change the objectives deletes a conversation with no turn. Note its `file_id` first with the last query above, because the file stays at Anthropic.
- To give a material, send it to `POST /api/materials/text` or `POST /api/materials/pdf`. Then run the action `wait <id>` of `paid_run.py`, which ends when Suro has read the material.
- The file `server/tests/paid_run.py` lists its actions. It writes each request and each reply to `suro-paid-run/requests.jsonl` in the temporary folder of the system. If the ticket needs a new request, add an action.
- A long material does not give a long objective. The split gave a text of 26 pages six objectives of 5 pages or fewer. Read the pages of each objective before you start the teaching.
- Every route of the server is in `http://127.0.0.1:8000/openapi.json`.
- Before the first request, run the action `cost 0`, add `| tail -5` to print only its end, and note the `last_id`. Then `cost <that id>` shows only this run.
- To answer a whole quiz, write a JSON file that maps the ID of each question to an answer, and run the action `answers <id> <file>`.
- One try does not show that a fault in a model's text is gone. Report the number of tries before and after the change, say "not seen again" and not "fixed", and say whether the cause is known.
- A material with no readable page for the objective cannot be taught. Choose a material whose `readable_pages` is above 0.
