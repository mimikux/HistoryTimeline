# History Atlas — GitHub Actions × Cloudflare Pages Deployment SOP

**Migration status: completed and verified on 2026-12-20.** The existing Pages project now uses GitHub Actions + pinned Wrangler for frontend releases. The GitHub release workflow is the normal path; historical Direct Upload rollback remains contingency only.

## Sources and preservation

- **GitHub:** [mimikux/HistoryTimeline](https://github.com/mimikux/HistoryTimeline), normal releases from `main`.
- **Cloudflare Pages:** existing **Direct Upload** project `history-timeline`, production branch `main`, original URL https://history-timeline-cfb.pages.dev/.
- **Backend:** existing Supabase project and Owner authentication. Keep user events, database schema, RLS, session/auth settings, and external integrations unchanged. No live event writes to verify a frontend release.
- **Frontend:** root `index.html` is canonical. Its entire content is embedded inside `deployment/_worker.js` which is an **advanced-mode Pages Worker**, not a static-only app. Keep both paired exactly. Any non-HTML API routes or Worker bindings require a separately reviewed update; do **not** assume the previous legacy Worker is recoverable from this repository.
- **Current archived baseline at migration preparation:** Cloud 1.9, Git blob of `index.html`: `4e11109a727e947d501fa4e4b67bbc07fc0d3f38`; `deployment/_worker.js`: `8aa44176ead60e224ce3ebfffde597fe478c8a05`. Previous last confirmed Cloudflare Production deployment: `87183b06-4b74-49ec-ad38-cb6c7b075a0c`. This is historical evidence and **not by itself proof that the December 20 live production still matches**.

## One-time GitHub repository Secrets — Owner action

Configure these **in the HistoryTimeline repo**, not in Travel OS. GitHub's repository secrets do not transfer to other repositories.

1. Open https://github.com/mimikux/HistoryTimeline/settings/secrets/actions .
2. Select **New repository secret**.
3. Name `CLOUDFLARE_ACCOUNT_ID` and paste the **Cloudflare Account ID**, then click **Add secret**.
4. Add `CLOUDFLARE_API_TOKEN` containing a **dedicated Cloudflare API Token** with **Account → Cloudflare Pages → Edit** for the intended account, and the ability to read Pages project/deployment metadata.
5. Never share these values in chat, issue comments, logs, or code. Prefer a separate token for this repository; set sensible rotation/expiration.

Verify that GitHub Actions is enabled in the repository (Settings → Actions → General). Do not use the old Supabase-to-Cloudflare release bridge and do not recreate the Pages project.

## Workflow

- `.github/workflows/cloudflare-pages.yml` is the only intended frontend publishing job.
- Triggers: push on `main`, push on migration branch for Preview-only, or manual dispatch on an allowed branch. `main` is the **only branch that can publish production**.
- `scripts/build-history-worker.mjs` validates exact pairing between `index.html` and `deployment/_worker.js`; with `--stage` copies **only** these to `dist/index.html` and `dist/_worker.js`. The advanced-mode Worker must never be missing from `dist`.
- `scripts/validate-history-atlas.py` parses and syntax-checks inline JS and the Worker, checks Supabase/auth presence, validates exactly the two staged files, verifies live HTML **byte-for-byte**, `x-history-build`, Content-Type, GET `/`, GET `/index.html`, and HEAD responses. This does not log in or change user data.
- **Before any Preview:** check the currently live HTML against the previous confirmed GitHub `main` version (on migration branch) or the pre-push `main` version (on `main`). A mismatch means **STOP** — reconcile the actual live source before anything is uploaded. Additional read-only Cloudflare control-plane checks verify original project/hostname, canonical production, and `uses_functions:true`.
- **Preview:** pinned `wrangler@4.176.0 pages deploy dist --project-name=history-timeline --branch=ci-<commit-prefix>`. Confirm API deployment `environment:preview`, matching branch/commit and `uses_functions:true`; validate public preview bytes and headers.
- **Production:** only after the Preview passes and only from `main`. Publish to `history-timeline` with `--branch=main` using the **same staged output**, confirm canonical deployment has `uses_functions:true`, and verify the original production domain and exact HTML bytes.
- If any check fails, no further publishing should occur. Inspect the failing job and fix the cause; do not circumvent rejected Cloudflare requests through Supabase, recreate Pages, or blindly retry.

## First migration release

1. Confirm current GitHub workflow source, Preview job and read-only live comparison via the GitHub Actions run. If the action requires Secrets, the owner adds them directly to HistoryTimeline repo.
2. Confirm Preview deploy + API + public HTML checks succeeded for the migration branch. **Do not deploy Production just because Preview was queued or a commit succeeded**.
3. Ensure repository `main` head has not changed since the migration branch was forked and ensure the live baseline is still the same as recorded. Incorporate the validated workflow/scripts/docs to `main` by safe fast-forward or reviewed merge.
4. Observe actual `main` Actions run, require every Preview/Production step to succeed, verify original domain. Do not claim authenticated Owner save tested unless explicitly carried out by an authorized real session.
5. Record the Actions run links, Preview branch/deployment ID, Production deployment ID, exact Git SHA, verification result and previous rollback snapshot below; then change the status at the top to **migrated and verified**.

## Future frontend updates

1. Inspect current `main`, previous green Actions run, and current production metadata/public HTML, then make only the requested code changes. Keep `index.html` and `deployment/_worker.js` synchronized. Build generator intentionally refuses to deploy if they differ. If rebuilding a new release Worker, regenerate the wrapper in the exact approved form, update both files and review the diff.
2. Push to a feature branch or Preview branch to validate. Production from `main` only; Preview and exact byte checks are mandatory.
3. Review actual Actions run and public production response before reporting completion. Do not clear local browser storage, reset Supabase, change domain, or break Owner auth.
4. A deployment regression requires a verified prior source and rollback under this same workflow or an authorized Cloudflare rollback, without touching Supabase data.

## Verified first GitHub Actions migration release (2026-12-20)

- GitHub `main` commit: `968447b37404622a9a48fb0814504b93a57c37b0`, safely fast-forwarded from the confirmed backup. No frontend HTML or Worker source changes were made by the migration.
- [Successful migration-branch Preview run](https://github.com/mimikux/HistoryTimeline/actions/runs/50615635337): all checks passed, including read-only live baseline, Cloudflare project and Functions preflight, Wrangler Preview deploy, API readback, exact public HTML bytes and build header. Production publish skipped on non-main branch as designed.
- [Successful main Production workflow](https://github.com/mimikux/HistoryTimeline/actions/runs/50615731435): all Preview and Production steps passed on first attempt.
- Main run Preview ID: `f984594e-f921-4a82-a303-74275704ec09`; preview alias: https://ci-968447b37404.history-timeline-cfb.pages.dev/ .
- Main run Production ID (Cloudflare canonical): `f393d9c2-0882-4135-a98c-19076b37ba0a`; original URL: https://history-timeline-cfb.pages.dev/ .
- API confirmed `uses_functions:true` on Preview and Production, deployment environment `production`, branch `main`, and canonical Production ID matches release.
- GET `/` and GET `/index.html` returned HTML **identical to the GitHub source at the byte level**, `x-history-build: v9.2-cloud-1.9`, `Content-Type: text/html`; HEAD build header matched.
- Source `index.html` and archived complete `deployment/_worker.js` were verified to match deterministically. No Supabase SQL, event modification, data migration or Owner-authenticated write test occurred.
- Previous confirmed rollback: Cloudflare Production `87183b06-4b74-49ec-ad38-cb6c7b075a0c` (Cloud 1.9 previous Direct Upload).
- Future releases: **GitHub Actions only** for frontend; no Cloudflare Connector direct upload and no Supabase bridge. Keep the same domain, preserve Worker and bindings. A new `main` push triggers preview validation before production.
- While the workflow verifies deployed Worker mode, full inventory of unrelated historical Pages Function endpoints and authenticated Owner UI testing were **not** independently established in this migration; investigate separately when modifying server-side behavior.

## Migration evidence

| Check | Result |
|---|---|
| Historical GitHub Cloud 1.9 frontend and Worker available | Confirmed at migration preparation |
| Matching Worker/HTML deterministic build script | Prepared |
| GitHub Actions Preview / Production workflow | Prepared |
| GitHub Actions secret configuration | **Verified in the HistoryTimeline repository, job passed** |
| Read-only live baseline via GitHub Actions | **Passed** (matched previous GitHub Cloud 1.9 HTML bytes and version header) |
| Preview API, Worker compilation and remote bytes | **Passed** (Preview `f984594e-f921-4a82-a303-74275704ec09`, Functions enabled) |
| Production deployment on original URL | **Passed** (Production `f393d9c2-0882-4135-a98c-19076b37ba0a`) |
| Production live byte verification and Owner UI smoke test | **HTML bytes, version header, GET `/`, GET `/index.html`, HEAD passed**; authenticated Owner save not performed |

**Rollback:** retain old historical Pages production deployment `87183b06-4b74-49ec-ad38-cb6c7b075a0c` as the last previously recorded Cloud 1.9 release, subject to verifying it remains available. Source repository history retains the pre-migration Worker and HTML.
