# Paid run

A paid run sends a real material through the final code, with the real key. The tests cannot show what the real AI does, so the run is the only proof of a paid call.

## Do a paid run

1. Ask the owner for the number of runs and for a spending ceiling.
2. Do steps 1 to 3 of "Start Suro" in `README.md`.
3. Run `uv run --env-file ../.env uvicorn suro.main:app --port 8000` in `server/`.
4. Give a new material, or find a material in the state "ready" whose teaching has not started.
5. Write a short script that sends the requests of the ticket to `http://127.0.0.1:8000`.
6. Keep the script and the server logs in a temporary folder outside the repo.
7. Read the cost after each request with the second query below.
8. Stop the server that you started.
9. Write the results in a comment on the ticket.
10. Add each file that the run left at Anthropic to the cleanup list in `docs/local/owner-tasks.md`.

Do not continue after a result that you did not expect. Each new request costs money.

## Queries

Run a query with `docker compose exec -T database psql -U suro -d suro -c "<query>"` in the repo root.

- **Materials and their pages that Suro can read:** `select m.id, m.kind, m.status, count(p.number) filter (where p.unreadable_reason is null) as readable_pages from materials m left join pages p on p.material_id = m.id group by m.id order by m.id`
- **Cost of each call:** `select id, job, model_served, input_tokens, output_tokens, cache_write_tokens, cache_read_tokens, round(cost, 4) as cost, stop_reason from ledger_lines order by id`

## Good to know

- The test materials of earlier runs are in `server/materials/`. Git ignores that folder.
- To try a setting, put it before the command of step 3: `SURO_TUTOR_TWO_CALLS=on uv run ...`. A conversation keeps the settings of its start.
- A material has one tutor conversation, and nothing starts it again. Each run needs its own material.
- To give a material, send it to `POST /api/materials/text` or `POST /api/materials/pdf`. Then read `GET /api/materials/<id>` until its status is "ready".
- Every route of the server is in `http://127.0.0.1:8000/openapi.json`.
- Before the first request, note the highest `id` of `ledger_lines`. Add `where id > <that id>` to the cost query, so that it shows only this run.
- A material with no readable page for the objective cannot be taught. Choose a material whose `readable_pages` is above 0.
