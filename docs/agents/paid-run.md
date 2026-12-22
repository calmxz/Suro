# Paid run

A paid run sends a real material through the final code, with the real key. The tests cannot show what the real AI does, so the run is the only proof of a paid call.

## Do a paid run

1. Ask the owner for the number of runs and for a spending ceiling.
2. Do steps 1 to 3 of "Start Suro" in `README.md`.
3. Run `uv run --env-file ../.env uvicorn suro.main:app --port 8000` in `server/`.
4. Give a new material, or find a material in the state "ready" whose teaching has not started.
5. Send the requests of the ticket with `uv run python -m tests.paid_run` in `server/`.
6. Keep the server logs in the folder `suro-paid-<ticket>` in the temporary folder of the system.
7. Read the cost after each request with the second query below.
8. Read each reply as the learner sees it. Note each fault, also a fault outside the ticket.
9. Stop the server that you started.
10. Write the results and each fault in a comment on the ticket.
11. Add each file that the run left at Anthropic to the cleanup list in `docs/local/owner-tasks.md`.

Do not continue after a result that you did not expect. Each new request costs money.

## Queries

Run a query with `docker compose exec -T database psql -U suro -d suro -c "<query>"` in the repo root.

- **Materials and their pages that Suro can read:** `select m.id, m.kind, m.status, count(p.number) filter (where p.unreadable_reason is null) as readable_pages from materials m left join pages p on p.material_id = m.id group by m.id order by m.id`
- **Cost of each call:** `select id, job, model_served, input_tokens, output_tokens, cache_write_tokens, cache_read_tokens, round(cost, 4) as cost, stop_reason from ledger_lines order by id`
- **Files that the run left at Anthropic:** `select 'material ' || id, file_id from materials where file_id is not null union all select 'conversation of material ' || material_id, file_id from tutor_conversations order by 1`

## Good to know

- The test materials of earlier runs are in `server/materials/`. Git ignores that folder.
- To try a setting, put it before the command of step 3: `SURO_TUTOR_ADVISOR=on uv run ...`. A conversation keeps the setting of its start.
- A material has one tutor conversation with turns, and nothing starts it again. Each run needs its own material. A start that failed can leave a conversation with no turn.
- A request to change the objectives deletes a conversation with no turn. Note its `file_id` first with the last query above, because the file stays at Anthropic.
- To give a material, send it to `POST /api/materials/text` or `POST /api/materials/pdf`. Then run the action `wait <id>` of `paid_run.py`, which ends when Suro has read the material.
- The file `server/tests/paid_run.py` lists its actions. It writes each request and each reply to `suro-paid-run/requests.jsonl` in the temporary folder of the system. If the ticket needs a new request, add an action.
- A long material does not give a long objective. The split gave a text of 26 pages six objectives of 5 pages or fewer. Read the pages of each objective before you start the teaching.
- Every route of the server is in `http://127.0.0.1:8000/openapi.json`.
- Before the first request, note the highest `id` of `ledger_lines`. Add `where id > <that id>` to the cost query, so that it shows only this run.
- A material with no readable page for the objective cannot be taught. Choose a material whose `readable_pages` is above 0.
