---
status: accepted
---

# A migration is tried on a copy, and the main database is dumped before it changes

Plain `alembic` commands reach only `suro_dev`, a copy of the main database `suro`. One command changes `suro`: `uv run migrate.py apply suro`. It writes a dump first. The data of the local databases is in a Docker volume with a name.

The owner decided this on 2026-12-23. During the build of [Go through every objective and continue after a pause](https://github.com/calmxz/Suro/issues/64), an agent wanted to try a migration on a copy. The setting that named the copy ended with one command, and the next command ran the migration on `suro`: up, down, and up again. Nothing was lost, but no dump existed.

## The decision

1. **Three kinds of local databases.** `suro` holds the owner's materials and the ledger of the paid runs. `suro_dev` is a throwaway copy with the same rows. The databases of the tests end with `_test`.
2. **The default is the safe one.** `migrations/env.py` ignores `SURO_DATABASE_URL`, and reaches `suro_dev` unless code names another database. So a forgotten setting cannot reach `suro`.
3. **The command wants the name.** `migrate.py apply` takes the name of the main database as an argument, to confirm it. If the dump fails, the database does not change.
4. **The dumps stay on this computer,** in `docs/local/backups/`, which git ignores. Nothing deletes an old one.
5. **The volume has a name.** Before, `docker compose down` and a new start brought up an empty database, and a prune of the volumes could delete the data.

## Considered options

- **A rule in `AGENTS.md` only.** We rejected it, because ADR 0007 already had the rule of the export, and the agent missed it.
- **Alembic refuses `suro`, with no copy.** We rejected it, because a migration that changes rows needs real rows to show a fault. The tests run the migrations on empty databases.
- **A copy with `CREATE DATABASE ... TEMPLATE suro`.** We rejected it, because Postgres refuses it while a server still uses `suro`.

## Consequences

- A dump protects against a wrong change, and not against a broken disk.
- A restore loses what `suro` got after the dump.
- A downgrade brings back the structure, and not the rows that a migration deleted. Only a dump does that.
- The volume with the name starts empty. On a computer with data in the old volume, dump `suro` before the change of `compose.yaml`, and restore it after. On the owner's computer, this was done on 2026-12-23.
- The command covers the databases of `compose.yaml` only. [Deploy Suro and make the hosting checks](https://github.com/calmxz/Suro/issues/55) decides how a migration reaches the production database at Supabase, with an export first: see ADR 0007.
