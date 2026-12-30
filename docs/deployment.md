# Deployment

The settings of Suro online are in [Development](development.md#settings).

## Put a new version online

The server runs on Google Cloud Run, the learner app on Cloudflare Pages, and the database at Supabase: see ADR 0030. The service, its settings, the bucket, the scheduled job, and the Pages project exist already, and a new version keeps them. You need Docker, `gcloud`, and a sign-in with `gcloud auth login` and `npx wrangler login`. `.env` holds the address of the database online, as `SURO_ONLINE_DATABASE_URL=postgresql+asyncpg://...:5432/postgres?ssl=require`. It is the session pooler of Supabase.

Before you deploy, do one learner run, for about $0.10 and at most $0.50, on the commit that goes online: see "Do a learner run" in [Paid run](agents/paid-run.md). It covers all tickets since the last version online, also the ones that had no run of their own, because it can find faults that no ticket looks for. Most tickets have no run of their own, so list the steps of the session that changed since that version, and choose a saved session that reaches as many of them as possible. Tell the owner which steps the run did not reach. Handle each fault that it finds, or let the owner accept it, before step 1.

Do not deploy while Suro reads a material or writes a reply. The old server stops, and the work is lost.

Use Git Bash. In Windows PowerShell, step 6 makes a learner app that asks `localhost`, because PowerShell cannot set an empty variable. Set `IMAGE` to `asia-southeast1-docker.pkg.dev/<project>/suro/server:<short commit>`.

1. Run `gcloud auth print-access-token | docker login -u oauth2accesstoken --password-stdin https://asia-southeast1-docker.pkg.dev`.
2. Run `docker build --platform linux/amd64 --provenance=false -t $IMAGE server` in the repo root.
3. Run `docker push $IMAGE`.
4. If the version has a new migration, run `docker compose up --detach --wait` in the repo root, and then `uv run --env-file ../.env migrate.py apply online` in `server/`. This command writes a dump to `docs/local/backups/` first. Then do step 5 immediately. Until step 5, the old server runs on the changed database.
5. Run `gcloud run services update suro --region asia-southeast1 --image $IMAGE`.
6. Run `VITE_API_URL= npm run build` in `web/`.
7. Run `npx wrangler pages deploy dist --project-name suro-learn --branch main` in `web/`.
8. Open the learner app, sign in, and open a session.

### The OCR service

The OCR runs as a second Cloud Run service, `suro-ocr`, and only the server can call it: see ADR 0031. Nobody has created it yet, so these steps were not tried. It deletes nothing, and it stores nothing, so nothing needs a backup. It runs only during a request, on at most one copy, and the Cloud Run cap covers it together with the server. Before you create it, tell the owner this and the highest cost for a month. It must exist before the first deployment of a server that reads scans, because that server does not start without `SURO_OCR_URL`.

Use Git Bash, and sign in with step 1 of [Put a new version online](#put-a-new-version-online). `<server account>` is the service account of the service `suro`.

1. Set `OCR_IMAGE` to `asia-southeast1-docker.pkg.dev/<project>/suro/ocr:<short commit>`.
2. Run `docker build --platform linux/amd64 --provenance=false -t $OCR_IMAGE ocr` in the repo root.
3. Run `docker push $OCR_IMAGE`.
4. Run `gcloud run deploy suro-ocr --region asia-southeast1 --image $OCR_IMAGE --no-allow-unauthenticated --cpu 1 --memory 2Gi --max-instances 1 --timeout 120`.
5. Run `gcloud run services add-iam-policy-binding suro-ocr --region asia-southeast1 --member serviceAccount:<server account> --role roles/run.invoker`.
6. Run `gcloud run services update suro --region asia-southeast1 --update-env-vars SURO_OCR_URL=<address of suro-ocr>`.
7. Send a request with no token to the address. Make sure that the answer is 403.

After a change in `ocr/`, do steps 1 to 4 again.

### Backups of the database online

Every night at 3:00 in Singapore, the job `suro-backup` copies Suro's tables to the private bucket `<project>-backups`. Google deletes each copy after 30 days. To see the copies, run `gcloud storage ls -l gs://<project>-backups`. To make a copy now, run `gcloud run jobs execute suro-backup --region asia-southeast1 --wait`. When a copy fails, the alert "Suro: the nightly backup failed" in Cloud Monitoring sends the owner an email.

After a change of `server/backup-job.yaml`, run this command in Git Bash, in the repo root:

`sed "s/PROJECT/<project>/" server/backup-job.yaml | gcloud run jobs replace - --region asia-southeast1`

### Go back to a backup of the database online

Use Git Bash, in the repo root, with Docker running. Do not continue after a step that fails. Step 7 replaces everything that the database online holds.

A copy also holds each session that was deleted after it. A restore brings such a session back without its files, so delete it again after the restore.

`<address>` is the value of `SURO_ONLINE_DATABASE_URL`, with `postgresql://` in place of `postgresql+asyncpg://`, and `sslmode=` in place of `ssl=`. The file of step 4 deletes every table first, because the database can have a table that the copy does not have. It keeps the function `rls_auto_enable`, which belongs to Supabase. On 2026-12-27, steps 4 to 6 were tried on local databases, also on one with a newer table and the function of Supabase. Steps 1, 7, and 9 were not tried online.

1. Stop the server: run `gcloud run services update suro --region asia-southeast1 --scaling=0`. The server finishes the requests that it already has, so wait until no reply is on its way. An answer that arrives after step 2 is lost.
2. Make a copy of the database online as it is now, with the command above.
3. Run `gcloud storage cp gs://<project>-backups/<file> docs/local/backups/`.
4. Make the file `docs/local/backups/restore.sql`:

   ```bash
   {
     cat <<'SQL'
   SET client_min_messages = warning;
   DO $$ DECLARE name text; BEGIN
     FOR name IN SELECT tablename FROM pg_tables WHERE schemaname = 'public' LOOP
       EXECUTE format('DROP TABLE public.%I CASCADE', name);
     END LOOP;
   END $$;
   SQL
     docker compose exec -T database pg_restore --schema=public --no-owner --no-acl -f - < docs/local/backups/<file> > docs/local/backups/restore.part &&
       sed 's/^CREATE FUNCTION/CREATE OR REPLACE FUNCTION/' docs/local/backups/restore.part
   } > docs/local/backups/restore.sql
   ```

5. Run `docker compose exec -T database psql -U suro -d postgres -c 'CREATE DATABASE suro_online_restore'`.
6. Run `docker compose exec -T database psql -U suro -d suro_online_restore --single-transaction -v ON_ERROR_STOP=1 -q -o /dev/null < docs/local/backups/restore.sql`. This tries the file on your computer first.
7. Run `docker compose exec -T database psql '<address>' --single-transaction -v ON_ERROR_STOP=1 -q -o /dev/null < docs/local/backups/restore.sql`. If this step fails, the database stays as it was.
8. Run `uv run --env-file ../.env migrate.py apply online` in `server/`, if the code has a newer migration than the copy. If that migration was the fault, correct it first.
9. Start the server: run `gcloud run services update suro --region asia-southeast1 --scaling=auto`. Then run `gcloud run services describe suro --region asia-southeast1`, and make sure that the service still has at most one instance.
10. Run `docker compose exec -T database psql -U suro -d postgres -c 'DROP DATABASE suro_online_restore'`, and delete the files of steps 3 and 4, `restore.part` too.
