# Paid run

A paid run sends a real material through the final code, with the real key. The tests cannot show what the real AI does, so the run is the only proof of a paid call.

## Keep the cost low

Use the first of these that can answer the question:

1. **Free proof.** For a fault in the code, write a test with scripted replies. For a fault in a text of the AI, such as a wrong language or a repeated question, first count it in the replies that `suro_dev` holds.
2. **One saved call, sent again.** To find out whether an instruction causes a fault, or whether a new one helps, send the same saved call with the old and the new instruction. A call of the tutor costs about $0.01 on a short material.
3. **A run through the app,** as described below.

For each of them:

- Start with 3 calls for each version. Stop when the result is clear, and send more only when it is mixed. Three calls can miss a rare fault, so a test that measures how often something happens needs more, and its proposal says how many.
- Use a saved session on a short material. On the long materials of #61, a reply of the tutor cost about three times as much. A new material also costs money before the first message.
- Send the calls directly, and not with the Batch API. A batch costs half, but it can take hours, and the work waits for it. The test set of the judge sends direct calls too: see ADR 0027.
- Set the ceiling of a run of the test set of the judge to its likely cost with a margin. `judge_set estimate` shows the likely cost and the worst cost. A full run probably costs about $1.60, with a ceiling of $2.50. The run stops at its ceiling, and can continue with a higher one.
- Set the ceiling of a run of the test set of the tutor in the same way, with `tutor_set estimate`. A normal run cost $1.15 on 2026-12-31, with a ceiling of $1.50.
- Send calls with the same start one after the other within 5 minutes, so that they reuse the stored text. Then stop as soon as the answer is there.

## Do a paid run

1. Estimate the cost of the run from earlier calls of the same jobs in the ledger. Then propose the number of runs and a spending ceiling with a margin, and wait for the owner's answer. A learner run of up to $0.50 needs no answer, and neither do the picture calls of `docs/agents/pull-request.md`.
2. Go to the main folder of the repo, with the branch of the ticket checked out. A worktree has no `.env`, and the agent must not open or copy that file.
3. Run `docker compose up --detach --wait` in the repo root.
4. Run `uv run migrate.py copy` in `server/`. The run uses the copy `suro_dev`, and never `suro`: see ADR 0023.
5. Run `uv run alembic upgrade head` in `server/`.
6. Run `uv run --env-file ../.env python -m tests.paid_run server` in `server/`. If port 8000 is in use, ask the owner to stop the other server.
7. Run `uv run python -m tests.paid_run sessions` in `server/`. It lists each session, its state, and the objective that opens next.
8. Choose a session in the state that the ticket needs, or give a new material.
9. Go through the steps that the ticket changes in the browser: see "Use the browser". Send the other requests, such as the ones that only reach the right state, with `uv run python -m tests.paid_run` in `server/`.
10. Do not delete a session that came with the copy, and do not change the objectives of one whose start failed. The copy and `suro` name the same files, so the deletion of a file breaks the session in `suro`. Delete only a session that you gave in this run.
11. Keep the server logs in the folder `suro-paid-<ticket>` in the temporary folder of the system.
12. Read the cost after each request with the action `cost <since id>` of `paid_run.py`.
13. Read each reply as the learner sees it. Note each fault, also a fault outside the ticket.
14. Stop each server that you started.
15. Write the results, the cost, and each fault in a comment on the ticket. The next copy removes the ledger lines of this run.
16. Add each file that the run left at Anthropic to the cleanup list in `docs/local/owner-tasks.md`.

Do not continue after a result that you did not expect. Each new request costs money.

## Use the browser

The learner sees the replies on the screen, so a request from a script does not show how a real reply arrives, how long the wait is, or how the text fits.

1. Run `npm run dev` in `web/`. The learner app then uses the server of step 6.
2. Open `http://localhost:5173/?material=<id>`. Do not use `127.0.0.1`, because the server accepts only this origin.
3. Click each step once. Each answer and each message to the tutor is a paid call.
4. Look at the screen while a reply arrives, and after it. Take a screenshot at a wide and at a narrow width.

The log `requests.jsonl` does not hold what the browser sends. Read the cost with the action `cost`, as after any other request.

## Do a learner run

A fresh subagent plays the learner in the browser, with the real AI. It knows nothing about the change, so it does not steer around a weak spot. `docs/agents/finish-ticket.md` says which tickets need a run, and `docs/deployment.md` asks for one before each new version.

1. Do steps 1 to 8 of "Do a paid run". Aim at about $0.10 for the whole run. In step 8, choose a saved session when one fits, because a new material costs about $0.07 before the learner starts. If the estimate is above $0.50, stop and ask the owner.
2. Bring the session to the state just before the changed step, with `paid_run.py`. These calls count toward the $0.50.
3. Start the learner app, as in "Use the browser".
4. Note the `last_id` of the ledger. Then start one fresh subagent with the brief below, and no other information about the ticket.
5. While it works, let a monitor read the cost with `cost <last_id>` about once a minute. It reports only when the cost reaches $0.40 or when it cannot read the cost, because each report wakes you. Stop the subagent at $0.40, because a call that already runs still costs money.
6. When it has reported, do steps 10 to 16 of "Do a paid run". In the comment on the ticket, name each fault that the tests and the reviews did not find, or say that there was none.

The brief of the learner:

- **Who you are:** a student who studies this material for the first time. Give it the text of the material, the address of the session, and the goal in the words of a learner, such as "find out what you still get wrong, and fix it".
- **What you use:** only the browser. Do not read the repo, the tickets, the database, or the logs.
- **What you do, where the screen allows it:** give an answer that is half right, say that you do not understand, ask a side question, write one message in another language, and reload the page while a reply arrives.
- **The limit:** send at most 10 messages and answers, also counting each click that makes Suro write. Click once, and wait for the reply.
- **What you report:** each reply that was wrong, confusing, in the wrong language, or did not react to what you wrote, with its exact words. Also each moment when you did not know what to do, and each text that did not fit. Take a screenshot of each one, and of the main screens at a wide and at a narrow width. Say what worked too, and do not guess at causes.

## Queries

Run a query with `docker compose exec -T database psql -U suro -d suro_dev -c "<query>"` in the repo root.

- **Materials and their pages that Suro can read:** `select m.id, m.kind, m.status, count(p.number) filter (where p.unreadable_reason is null) as readable_pages from materials m left join pages p on p.material_id = m.id group by m.id order by m.id`
- **Files that the run left at Anthropic:** `select 'material ' || id, file_id from materials where file_id is not null union all select 'conversation of material ' || material_id, file_id from tutor_conversations order by 1`
- **Questions of a material, with their IDs, also those that Suro did not ask yet:** `select 'quiz' as part, q.id, c.objective_id, q.question from quiz_questions q join concepts c on c.id = q.concept_id join objectives o on o.id = c.objective_id where o.material_id = <id> union all select 'assessment', q.id, c.objective_id, q.question from assessment_questions q join concepts c on c.id = q.concept_id join objectives o on o.id = c.objective_id where o.material_id = <id> order by 1, 2`

## Good to know

- The test materials of earlier runs are in `server/materials/`. Git ignores that folder.
- To try another model or effort level for a job, add it to the command of step 6: `server split=claude-sonnet-5-6:low tutor=claude-sonnet-5-6:medium`. The choice holds until that server stops, and the jobs are in `JOBS` in `server/tests/paid_run.py`. A conversation keeps the model and the effort of its start.
- To try a setting, put it before the command of step 6: `SURO_TUTOR_ADVISOR=on uv run ...`. A conversation keeps the setting of its start.
- An objective has one tutor conversation with turns, and nothing starts it again. After its quiz, the action `start` opens the next objective. A start that failed can leave a conversation with no turn.
- To show what the tutor does after a pause with no wait of an hour, move the times of the turns and of the answers back: `update tutor_turns set created_at = created_at - interval '2 hours' where conversation_id = <id>`, and the same for `quiz_answers`. Move all of them by the same interval, because Suro compares some of these times. After a final assessment, move `mastery_records.assessed_at` and the times of `assessment_questions` and `assessment_answers` too. Otherwise Suro takes an open new check for one that has its result, because it compares the start of the check with `assessed_at`, and the check is stuck.
- A real refusal does not come on purpose. To show what the tutor does after one, set the mark on the copy and then run the action `again <id> <concept id>`. For a concept with no quiz answer: `update concepts set unavailable = true where id = <concept id>`. For a new question after a refused verdict, take a concept with one quiz question, and remove its verdict: `delete from question_verdicts where answer_id = <answer id>`, `delete from mastery_records where concept_id = <concept id>`, and `update quiz_answers set verdict = null, failure = 'refused' where id = <answer id>`.
- A material that you give a second time continues its session, and makes no call. For a new reading, change one character of the text, or delete the session of this run first.
- To give a material, send it to `POST /api/materials/text` or `POST /api/materials/pdf`. Then run the action `wait <id>` of `paid_run.py`, which ends when Suro has read the material.
- The file `server/tests/paid_run.py` lists its actions. It writes each request that changes a session, and each `view`, with the reply, to `suro-paid-run/requests.jsonl` in the temporary folder of the system. If the ticket needs a new request, add an action.
- A long material does not give a long objective. The split gave a text of 26 pages six objectives of 5 pages or fewer. Read the pages of each objective before you start the teaching.
- Every route of the server is in `http://127.0.0.1:8000/openapi.json`.
- Before the first request, run the action `cost 0`, add `| tail -5` to print only its end, and note the `last_id`. Then `cost <that id>` shows only this run.
- To answer a whole quiz, write a JSON file that maps the ID of each question to an answer, and run the action `answers <id> <file>`. The section "Queries" has a query for the IDs. For the final assessment, the action `assess-answers <id> <file>` does the same for the objective in work, and for a new check. When the file has no answer for a question, the action prints the question with its ID, and stops. Add the answer, and run the action again. When something is left to do, the last line of the output says what.
- One try does not show that a fault in a model's text is gone. Report the number of tries before and after the change, say "not seen again" and not "fixed", and say whether the cause is known.
- A material with no readable page for the objective cannot be taught. Choose a material whose `readable_pages` is above 0.
