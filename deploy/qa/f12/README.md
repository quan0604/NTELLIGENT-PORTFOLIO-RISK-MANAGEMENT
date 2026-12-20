# F12 isolated test turn (iprm-f12)

Artifacts and evidence for running the F12 clean-build/demo stack on the approved
`iprm-f12` WSL daemon without touching the protected IPRM stack.

> **Current product SHA & live staging verification (20/12/2026 evening):** Current product candidate is
> `16e84af509d506f093730775b3f519d166fee617` (includes SMTP fix `364fd67`, Register-tab Google button `09e2629`,
> and 30s Google ID token clock skew tolerance + safe `exception_type` logging `16e84af`), distinct from the final
> docs commit SHA. Verified live on isolated stack `iprm-f12-ngrok-oauth` (`iprm-f12`, subnets `10.201.0–2.0/24`,
> loopback `19502`, full `compose.v3.staging.yaml` overlay, digest-pinned images): Mailtrap STARTTLS 3/3 PASS,
> ngrok public Let's Encrypt TLS (`Verify return code: 0`, `--inspect=false`, upstream TLS verified, upload >3 MB
> `413 payload_too_large`), backup/restore/rollback rehearsal PASS (`1.89s`/`4.66s`/`3.37s`), ERD `0021` 42/42 match,
> and real Google OAuth PASS (`users=3|google_linked=2|password_only=1`, `sessions=2|revoked=2|active=0`, clean logs).
> CI for `16e84af` and final docs SHA is **CHỜ PUSH / CHƯA CÓ RUN** (prior CI: `0fc206b` run `50603082088`,
> `09e2629` run `50616691490` both 10/10 green). All `33ab6b1` and `364fd67` notes below remain strictly historical.
> See `docs/superpowers/nghiem-thu/giai-doan-9-ngoai-chatbot.md` for full table and remaining gates.

> **Product SHA update (F12-SMTP-CHỐT-HỒ-SƠ, historical):** Previous candidate was
> `364fd674798343b23f5fed7038bbe23c77d708d6` (includes SMTP `username`/`password`/`STARTTLS`
> forwarding for `evaluate_alerts`, worker and admin endpoint), distinct from the final
> record/guard commit sitting on top of `364fd67`. All `33ab6b1ff646f9c26ae8f8a019d709dca033aff3`
> live-stack, QA and CI results below are retained strictly as **historical evidence**;
> runtime for `364fd67`, Mailtrap staging, trusted TLS, real Google OAuth, and
> backup/restore/rollback staging remain **CHƯA KIỂM**.

Status (historical record handover on `33ab6b1`, 20/12/2026): **CHỜ ĐIỀU PHỐI REVIEW VÀ CHỦ DỰ ÁN DUYỆT PUSH**.
Clean build/up, core runtime, UI Step A (drawing create/autosave/reload/leave-return),
UI Step B (report form via UI → queue → terminal status → UI download → PDF verify),
Ctrl+K/offline checks and the automated 5/10-minute technical walk are **PASS** as
technical evidence. Independent QA (`F12-KIỂM CUỐI`) read candidate record
`228a021e99984423ed2ab8428d0636f3b8f0e54a` read-only and re-ran the key cases on the
live test stack built from product `33ab6b1ff646f9c26ae8f8a019d709dca033aff3`; it
independently reported **PASS** for report-job recovery, Ctrl+K/focus, password reset,
persistent drawings, UI report creation/download and offline/feed.

The Owner decided that the presenter-paced 5/10-minute demo is **BỎ QUA** (waived):
there was no complete presenter rehearsal, **no rehearsal duration** is recorded and the
presenter demo is **not PASS**. Automated walk timings remain technical evidence only.
Open gates remain **CHƯA KIỂM**: trusted staging TLS (the scoped `ignoreHTTPSErrors`
approval is a test-only bypass, not TLS evidence), real Google OAuth, real SMTP sandbox
(Mailpit is local evidence, not a real SMTP sandbox), backup/restore/rollback staging,
the F11 real-service matrix and CI for the final record SHA (**CHƯA CÓ RUN**). The
`iprm-f12` exception, `10.200.x` trial overlay and scoped Playwright bypass are recorded
below with their limits; none waives or accepts any open gate. No push or F12
self-acceptance has been performed; the final local record commit is a child of
`228a021e99984423ed2ab8428d0636f3b8f0e54a`.

## Final Owner decisions and QA evidence (20/12/2026)

1. **`iprm-f12` exception:** the Owner approved a separate WSL/daemon on the **same
   Windows host and physical disk** for the F12 clean build. Shared host, drive `C:`,
   WSL2 resources and localhost are explicit limits; this is not an independent
   machine or independent storage. Details are under "Target environment".
2. **Overlay subnets `10.200.x`:** accepted for the F12 trial only, **conditional on
   checking subnet, routes and listeners before running**. The actual used overlay and
   line-ending/hash distinction are recorded under "Why an overlay"; the product's
   default subnets were not repinned or changed.
3. **`ignoreHTTPSErrors`:** approved only for isolated Playwright contexts performing
   local UI checks on this test stack. It is a test-scope bypass, **not** trusted
   staging TLS evidence; the Windows trust store and stack TLS configuration were not
   changed.
4. **Presenter-paced 5/10-minute demo:** the Owner decided to **BỎ QUA** the rehearsal.
   There is no complete rehearsal duration and it is **not PASS**; the automated walk
   timings are retained strictly as technical evidence.
5. **Independent QA (`F12-KIỂM CUỐI`):** QA read record candidate
   `228a021e99984423ed2ab8428d0636f3b8f0e54a` and tested the live stack built from
   product `33ab6b1ff646f9c26ae8f8a019d709dca033aff3`. QA reported **PASS** for report
   recovery, Ctrl+K/focus, password reset, persistent drawings, UI report creation and
   download, and offline/feed. The record candidate SHA and product SHA are distinct.
6. **Open gates:** trusted staging TLS, real Google OAuth, real SMTP sandbox (Mailpit
   is local evidence only), and backup/restore/rollback staging remain **CHƯA KIỂM**.
   They are not waived or accepted by these decisions. CI for the final record SHA is
   **CHƯA CÓ RUN** until a real push triggers it.

## Target environment (verified in this turn)

| Item | iprm-f12 (exception) | Docker Desktop (protected) |
|---|---|---|
| Daemon ID | `8190974b-ab7b-486c-af24-c81dfd1895d3` | `63e8405b-9714-47cc-b03b-a2c662fe878b` |
| Endpoint | `unix:///var/run/docker.sock` | `npipe:////./pipe/dockerDesktopLinuxEngine` |
| Docker root | `/var/lib/docker-f12` | `/var/lib/docker` |
| Distro | `iprm-f12` (Ubuntu 24.04.5 LTS) | `docker-desktop` |
| VHDX | `C:\iprm-f12\wsl\ext4.vhdx` | `%LOCALAPPDATA%\Docker\wsl\main\ext4.vhdx` |

Host `MachineGuid`: `f3188b00-87b1-41e2-b043-58f74e78b1f9` (shared, approved).
Disk at survey: C: free ~40 GiB (start threshold 30, stop 20); VHDX dynamic ~2.5 GiB
before build, ~5 GiB after. No hard 20 GB quota was proven (no Hyper-V module to
read VHDX max size); `.wslconfig` sets only memory/swap.

**Owner approval and limits for the `iprm-f12` exception (20/12/2026):** approved for
the F12 clean build as a separate WSL daemon/distro **on the same Windows host and the
same physical disk**, not as an independent machine or independent storage. The
Windows host (`MachineGuid` above), physical drive `C:` (the distro VHDX
`C:\iprm-f12\wsl\ext4.vhdx` is a dynamic file on `C:`), WSL2 CPU/RAM/kernel resources
and the localhost/loopback interface (test ports `19491–19493`) are shared. Isolation
is logical only: separate WSL distro `iprm-f12`, Docker daemon
`8190974b-ab7b-486c-af24-c81dfd1895d3`, Docker root `/var/lib/docker-f12` and its own
daemon socket; Docker Desktop's `iprm-v3`, `desktop-linux` context and `/var/lib/docker`
were not changed or used for this stack.

## Why an overlay

The pinned subnets `10.98.1.0/24` and `10.98.2.0/24` are already used on Docker
Desktop by `iprm-v3_iprm_data` and `iprm-v3_iprm_web`, and localhost is shared
between Windows and WSL distros. The overlay moves the test stack to
`10.200.0.0/24` (api), `10.200.1.0/24` (data), `10.200.2.0/24` (web), a block that
was verified free against 186 routes/networks. Actual used-artifact SHA-256:
`e13b2ad13950e343efbe7750259fedda0a4e4f3b48e872e7fb70d05eb2410a68`.

**Owner acceptance of overlay `10.200.x` (20/12/2026):** accepted for the F12
trial **only**, conditional on checking subnet, routes and listeners before running
(the preflight guard checks the live daemon networks, WSL routes and listeners before
Build/Up). This does **not** repin, alter or waive the product's default subnets
(`10.98.x`); product network configuration remains unchanged.

Overlay hash note (rechecked 20/12/2026): the authoritative artifact actually passed
to Compose in this turn is the temp copy
`%TEMP%\opencode\f12-prep3\compose.f12-overlay.yaml` (SHA-256
`e13b2ad13950e343efbe7750259fedda0a4e4f3b48e872e7fb70d05eb2410a68`, LF, 453 bytes).
Git stores the LF content. On this record worktree (`core.autocrlf=true`) the tracked
file is checked out with CRLF: 469 bytes, worktree SHA-256
`67dfb47e88418140a59009808afd2bdd4fb494dc63db1ac24de4b2e4eb7f1928`. That CRLF hash
is a representation-specific byte hash, not a different overlay; normalising CRLF→LF
gives the same 453 bytes and the same used-artifact SHA-256 `e13b2ad1…410a68`. On an
LF checkout (as QA read), the worktree file hashes directly to `e13b2ad1…410a68`.

Set `IPRM_API_SUBNET=10.200.0.0/24` and `FORWARDED_ALLOW_IPS=10.200.0.0/24` only for
this F12 trial overlay, so the backend trusts the trial API range.

## Guard/preflight WSL adapter used for this turn

The standalone guard helper calls `docker --context $Context` from Windows. A Windows
Docker context with `host=unix:///var/run/docker.sock` cannot reach the WSL daemon
(`Cannot connect to the Docker daemon`), and `default`/`desktop-linux` both resolve
to Docker Desktop. Inside `iprm-f12` the default context is the approved socket.

For this turn, `deploy/qa/f12/preflight.ps1` overlays the working adapter on the
guard: run Docker through `wsl.exe -d iprm-f12 -e env <non-secret IPRM_/EDGE_/MAILPIT_/ALLOWED_ORIGINS vars> docker ...`,
translate `C:\...` path arguments to `/mnt/c/...`, and keep Git and registry checks on
Windows. The same preflight enforces the F12 `10.200.x` overlay, subnet/route/listener
inventory, disk thresholds and exception checks before Build/Up. No product code or
default subnet was repinned by this docs-only record; the overlay remains trial-only
as accepted above.

## Commands used (reproducible)

Non-secret environment: `IPRM_API_SUBNET=10.200.0.0/24`, `FORWARDED_ALLOW_IPS=10.200.0.0/24`,
`EDGE_HTTP_PORT=19491`, `EDGE_HTTPS_PORT=19492`, `MAILPIT_UI_PORT=19493`,
`IPRM_PUBLIC_BASE_URL=https://localhost:19492`, `ALLOWED_ORIGINS=https://localhost:19492`,
`IPRM_SMTP_URL=smtp://mailpit:1025`, `IPRM_FEED_MODE=simulated`, `IPRM_AI_PROVIDER=stub`.

Product checkout: separate clean clone at `33ab6b1ff646f9c26ae8f8a019d709dca033aff3`
(the source checkout `C:\iprm-w\v3` has untracked files and stays untouched).

Compose base (paths translated to `/mnt/c/...` inside WSL):
`docker compose --project-directory <deploy> -p iprm-f12-demo --env-file <deploy>/.env
 -f compose.yaml -f compose.mail.yaml -f compose.v3.yaml -f compose.v3.mail.yaml
 -f compose.f12-overlay.yaml <build|up -d --wait --no-build>`

`deploy/.env` is generated by `gen-secrets.sh` and is gitignored.

## Results

| Check | Result |
|---|---|
| Preflight (Build and Up phases, live daemon) | **PASS** |
| Image build | **PASS** (`BUILD_EXIT=0`) |
| Stack up `--wait` | **PASS** (`UP_EXIT=0`; 8 services healthy, migrate exited 0) |
| Networks | `10.200.0.0/24`, `10.200.1.0/24`, `10.200.2.0/24` |
| Health `https://localhost:19492/api/v1/health` | **200** `{"status":"ok"}` |
| Bundle | `/assets/index-DVnLXcr_.js` contains `mountV3`, not `mountV2` |
| DB head | `0021_password_reset_tokens` (test DB `iprm` only) |
| Password reset (Mailpit token -> confirm -> new login -> old password 401 -> old session 401) | **8/8 PASS** |
| Report job, normal path | **11/11 PASS**; downloaded file matches `file_sha256` and size |
| Report job, crash recovery | **24/24 PASS**; worker paused/killed with a job `running` (running_left=1), restarted, all jobs `done`, 15 files hash-matched |
| PowerShell 7 matrix | **PASS** at `C:\iprm-v2b1-qa\tools\pwsh\pwsh.exe` (7.7.0): 121 PASS / 0 FAIL / 1 SKIP |

Image IDs (local): backend `c7fc09875d43`, frontend `bce0c5886975`, edge `2593c4a09b06`.
These are local image IDs, not registry digests.

## TLS for UI checks (investigated 20/12/2026)

The edge serves a self-signed leaf: `CN=localhost`, SAN `DNS:localhost, IP:127.0.0.1`,
SHA-256 fingerprint `3EA4FC204AF44520A07521733DB71FD6031FD1D7645BF053671001BA29AA0189`,
valid to 2027-03-19. Read it with `docker exec iprm-f12-demo-edge-1 cat /etc/nginx/tls/cert.pem`.

Process-scoped trust verification (no OS store change), see `tls-check.sh`:

| Check | Result |
|---|---|
| `curl --cacert cert.pem https://localhost:19492/api/v1/health` | 200 |
| `curl --cacert cert.pem https://127.0.0.1:19492/api/v1/health` | 200 (SAN IP) |
| `--resolve wronghost.invalid:19492:127.0.0.1` with `--cacert` | hostname mismatch (verification is real) |
| no `--cacert` | self-signed error (what the browser shows) |

The in-app browser is Chromium on Windows, which reads the Windows root store; there is no
per-process/per-profile CA store, and the browser tool exposes no launch flags. Trusting the
test CA there would require changing the OS store (not allowed) or bypassing certificate
checks (not allowed). At investigation time neither route was approved, so **Ctrl+K and the
UI demo checks were not run in that pass**. Later on 20/12/2026 the Owner approved a
scope-limited `ignoreHTTPSErrors` for isolated automated contexts on this stack only; see the
next section.

Alternatives considered at that investigation time (historical; option 4 was later
approved only in the scoped test form recorded below):
1. Publicly trusted certificate (e.g. Let's Encrypt) for a hostname resolving to the test host
   (needs domain/DNS/ACME and approval).
2. Firefox profile with the test CA imported (Firefox has its own store) plus automation
   (needs Firefox/Playwright installed and approved).
3. Chromium inside WSL with a custom NSS DB plus Playwright (needs install).
4. Explicit approval of a scoped test-only bypass (`ignoreHTTPSErrors` /
   `--ignore-certificate-errors-spki-list`) - a bypass, not CA trust.
5. Defer UI checks to the 29/12 machine with trusted TLS.

## UI checks (approved scoped bypass, 20/12/2026)

Playwright/Chromium from the existing checkout's `node_modules` (nothing installed) with
`newContext({ ignoreHTTPSErrors: true, baseURL })` **only for this isolated context**. The
Windows root store was not changed and the setting is not used for the website or any other
environment. Login went through `context.request` in the same scoped context; no password,
token or cookie was written to logs.

| Check | Result |
|---|---|
| Ctrl+K on Overview: open, role=dialog/aria-modal/aria-hidden, initial focus, Tab trap, Shift+Tab trap, Esc focus return | **PASS (7/7)** |
| Ctrl+K on Chart board: same set | **PASS (7/7)** |
| Enter on "Mở trình soạn script" opens the script editor (`.ed`) from both screens | **PASS (2/2)** |
| Offline: app shell and palette stay interactive; recovers when online | **PASS** (1 console error recorded) |
| Feed source | `IPRM_FEED_MODE=simulated`; chart badge "Mô phỏng" |
| Earlier scripted navigation walk only (historical; superseded by the full walk below) | 5-min screens **2.11s**; 10-min **3.40s** |

The timed values are automated navigation, **not** a human-paced 5/10-minute
presentation rehearsal; the full automated technical walk is recorded separately below.

## Owner decision for scoped `ignoreHTTPSErrors` (approved 20/12/2026; test scope only)

The Owner approved `ignoreHTTPSErrors: true` **only inside isolated Playwright contexts
targeting `https://localhost:19492` on the `iprm-f12-demo` stack**, for local UI checks
and the demo-readiness evidence in this turn. This is a **test-scope bypass**, not CA
trust and **not evidence for trusted staging TLS**; that staging gate remains **CHƯA KIỂM**.

| Scope item | Decision / limit |
|---|---|
| Where it applies | Fresh isolated Playwright Chromium context per run (headless for automated checks; isolated persistent profile for the local presenter window), launched from the existing checkout `C:/iprm-w/v3/frontend/node_modules/playwright` (nothing installed), `newContext({ ignoreHTTPSErrors: true, baseURL: 'https://localhost:19492', viewport: { width: 1440, height: 900 }, acceptDownloads: true })`; scope guard allows only localhost:19492 and local Mailpit 127.0.0.1:19493 on demand |
| Why | Isolated stack edge uses a self-signed leaf (`CN=localhost`, SAN `localhost`/`127.0.0.1`, SHA-256 fingerprint `3EA4FC204AF44520A07521733DB71FD6031FD1D7645BF053671001BA29AA0189`, valid to 2027-03-19); Windows root store must not be changed |
| Not changed / not covered | Windows trust store, system/browser CA settings, Docker Desktop protected stack, `iprm-v3` project, ports 9443/8443, any other origin. This is a test-only bypass, **not** CA trust and **not** evidence for trusted staging TLS |
| Evidence | Process-scoped `curl --cacert` checks against the edge leaf still PASS (`tls-check.sh`); bundle `/assets/index-DVnLXcr_.js` SHA-256 `3C0FDE4E61C1FDC3F36BEBFB80E591CFFBDDA069F534872BF1829628879C17F9` (re-read via `--cacert` at 09:42 +07:00) |
| Secrets | No password, cookie, token, reset link or secret was written to logs/evidence/record. Scripts, JSON evidence, screenshots, PDFs and temp credential files live under `%TEMP%\opencode\f12-turn3\` (outside Git); credentials are only in temp `creds.json` / `creds-walk-reset.json` |

### Target identity before writes (20/12/2026, 09:41–09:42 +07:00)

| Item | Verified value |
|---|---|
| Stack | `iprm-f12-demo` on WSL distro `iprm-f12` only; URL `https://localhost:19492`; Mailpit `http://127.0.0.1:19493` |
| Docker daemon | ID `8190974b-ab7b-486c-af24-c81dfd1895d3`, root `/var/lib/docker-f12` (not Docker Desktop) |
| Health | `GET /api/v1/health` → 200 `{"status":"ok"}` (checked 09:41:24 and 09:42:20 +07:00) |
| Services | 8 healthy: `edge`, `maintenance`, `feed`, `backend`, `worker`, `postgres`, `frontend`, `mailpit`; worker up ~1h after the earlier crash test, others ~9h |
| Product SHA | `33ab6b1ff646f9c26ae8f8a019d709dca033aff3` (clean checkout); record parent `579da7cb2a1d34b35094dca1d11d9219440b38ca` |
| Local image IDs | edge `sha256:2593c4a09b06912f6864d42e6fac3643a2c93987244715bd0a1b7ebbebf58fdf`; frontend `sha256:bce0c58869750e3420921d818de1c87218775ccceae1a72742426bbe5fd327c1`; backend `sha256:c7fc09875d431e68d0bc1c1c9c2a81fb580cfc5874031ac49604920fabfa9c6d`; `postgres:17` `sha256:1b1eb5b6a5814539681da4115da7c68dba070af277f94e0a771b05d3b2ff4b3a`; `mailpit:v1.34.1` `sha256:1c0beb8db617aa61841cfbb166529a6c246f606059038e3b0bf08d609fbfb3d` |
| DB revision | Alembic `0021_password_reset_tokens` (rechecked 09:42 +07:00) |
| Runtime config | `IPRM_FEED_MODE=simulated`, `IPRM_AI_PROVIDER=stub`, `IPRM_SMTP_URL=smtp://mailpit:1025` (Mailpit is a local sandbox, not a real mail service) |
| Overlay | Used artifact SHA-256 `e13b2ad13950e343efbe7750259fedda0a4e4f3b48e872e7fb70d05eb2410a68` (see hash note above) |
| Disk | Host C: free 36.92 GiB; WSL `/` and `/var/lib/docker-f12` 951 GiB available (~5.4 GiB used by distro filesystem) |

Account preparation: the seeded demo account (`334c12ec-17fe-4ef5-b96e-666ae019df8b`,
4 portfolios) completed the real UI forgot/reset flow with local Mailpit (request
`POST /api/v1/auth/password-reset/request` 200, fresh mail latency 1201 ms, confirm
`POST /api/v1/auth/password-reset/confirm` 200, login 200, `/api/v1/auth/me` 200; evidence
`setup-account.json`). The new random password is only in temp `creds.json`. Google login
button count on the login page was 0 (real Google OAuth not configured here). A separate
disposable account (`d0a0c244-af24-4477-99df-5aaa7e4730ec`) was used for the walk's password
reset segment; its rotating password is only in temp `creds-walk-reset.json`. No account
email or password is recorded in Git.

## UI Step A - drawing create/autosave/reload/leave-return (PASS, 17/17 checks)

Evidence: `%TEMP%\opencode\f12-turn3\step-a-drawing.json` (run 02:29:20–02:29:36Z =
09:29:20–09:29:36 +07:00), screenshots `shots\a1-before.png` … `a4-after-leave-return.png`
(visually inspected; SHA-256, bytes and pixel-stroke stats recorded in JSON).

| Step | Observed result |
|---|---|
| Login via UI | POST login 200 in 1052 ms; landed on overview |
| Before | `GET /api/v1/instruments/1/drawings` 200, version 0, 0 drawings; `BTCUSDT` 1h chart loaded with source chip/status/legend `Mô phỏng` |
| Create via UI | Toolbar `Hình học` selected in 1064 ms (menu: Hình chữ nhật / Hình elip / Tam giác / Ghi chú chữ / Cờ đánh dấu); picked `Hình chữ nhật`; clicked canvas `CANVAS#cv` at CSS (408,344) and (586,494) → rectangle 178×150 CSS px |
| Autosave | `PUT /api/v1/instruments/1/drawings` → 200 in 1299 ms after second click (includes 800 ms debounce); request `base_version: 0`, drawing id `ad9f162d-f304-4a33-a813-c6e41af23fb8`, tool `rectangle`, points `[{t:1797483600000,p:46440.22151050549},{t:1797555600000,p:43332.09094529254}]`, style `{color:"#2BC4A4",width:1.6,dash:false}`, `locked:false`, `hidden:false`; response version 1, 1 drawing |
| Reload | `GET` 200, version 1, count 1; canvas accent strokes: +2 vertical side groups (x≈296–298 and 476–478, length≈155) and horizontal stroke groups 0→4 |
| Leave & return | Navigated to `#/tong-quan` and back; `GET` 200 version 1 count 1; same rendered rectangle present |
| DB (read-only) | `chart_drawings`: user `334c12ec-…`, instrument 1, version 1, 1 rectangle with the same id/points at the end of Step A; after the later walk runs, final state is version 4 with 4 rectangles (Step A id + 3 walk ids below) |

Limits: headless Chromium 1440×900, single isolated context, single user/browser; drawing
conflict (409) and multi-tab merge were **not** exercised; only the rectangle tool was
tested; pixel check is an accent-colour stroke heuristic corroborated by screenshots; the
simulated feed keeps updating the last candle so anchor positions can shift by a few pixels;
console had one expected 401 probe from the login page.

## UI Step B - report form → queue → terminal → download (PASS, 17/17 checks)

Evidence: `%TEMP%\opencode\f12-turn3\step-b-report.json` (run 02:33:13–02:33:33Z =
09:33:13–09:33:33 +07:00; run 1 is preserved as `step-b-report-run1.json` - it had a
verifier-only bug in `verify_pdf.py`, missing `import pymupdf` plus a cp1258 stdout encoding
error; the verifier was fixed and the run repeated with PASS), screenshots
`shots\b1-reports-before.png` … `b6-after-download.png`, PDF
`downloads\bao-cao-2026-10-01_2026-10-31.pdf`.

| Step | Observed result |
|---|---|
| Setup | Portfolio `Danh mục VN mẫu 2026` (`c82f90cb-2c5c-4cc5-8a16-082c27ae3c68`); reports page loaded in 1475 ms with 1 pre-existing ready row; form drawer opened in 708 ms |
| Form via UI | `#r1` selected `month` (`Báo cáo tháng`; options also quý/năm/tùy chọn kỳ), `#r2=01/10/2026`, `#r3=31/10/2026`, PDF `aria-pressed=true`, XLSX `false`, AI summary checkbox unchecked (provider is stub), submit `Tạo báo cáo` |
| Submit | `POST /api/v1/portfolios/c82f90cb-…/reports` → **202** in 105 ms; body `{period_kind:"month", period_start:"2026-10-01", period_end:"2026-10-31", format:"pdf", include_ai_summary:false}`; job id `b26b28fc-cab5-4680-8e3e-adaf3e6d9403`, status `queued`; row count 2 |
| Terminal status in UI | `Đang chờ` @7 ms → `Đang dựng` @4142 ms → `Sẵn sàng` @4987 ms (measured from POST response); wait POST→UI terminal 5004 ms, click→terminal 5109 ms; row text `Báo cáo tháng 01/10/2026 – 31/10/2026 PDF Sẵn sàng Tải về` |
| Job API (read-only) | 200: `status:"done"`, `error_code:null`, `file_size:50031`, `file_sha256:86e78ca64b7f9b7692267c7a525a47900d220eda55939c91aa7dc9eba6cffaa8`, finished `2026-12-20T02:33:26.786Z` |
| Download via UI | Row button `Tải về` produced `bao-cao-2026-10-01_2026-10-31.pdf`, trigger→saved 554 ms; 50031 bytes, SHA-256 matches the job |
| File verification | PyMuPDF opened the file: header `%PDF-1.4`, EOF marker true, `needs_pass=false`, 2 pages, 1793 text characters, producer `ReportLab PDF Library`; text starts "Báo cáo định kỳ tháng 2026-10-01 – 31/10/2026 … Dữ liệu mô phỏng: Có (dữ liệu mô phỏng) … Nguồn giá fixture …" |
| Independent API file | `GET …/reports/{job}/file` 200, `application/pdf`, 50031 bytes, same SHA-256 |

Limits: PDF only (XLSX button visible but not generated); AI summary intentionally unchecked;
success path only - failed-job/`error_code` UI rendering not exercised; wait time is for this
single run on the isolated stack and depends on worker load; login-page 401 console probe only.

## Automated technical demo walk (PASS 16/16; NOT a presenter rehearsal)

Evidence: `%TEMP%\opencode\f12-turn3\demo-walk.json` (final run 3, 02:40:36–02:41:14Z =
09:40:36–09:41:14 +07:00), script `demo-walk.js`, downloads under `walk-downloads\`, shots
under `shots\walk-*.png`. Runs 1 and 2 had harness-only failures and are preserved as
`demo-walk-run1.json` / `demo-walk-run2.json`: run 1 wrongly asserted the `Mô phỏng` badge on
the overview (it is on the chart/feed surfaces), run 2's pixel-growth check was false because
its new rectangle overlapped run 1's. The harness was fixed (assert landing hash; unique
rectangle area at 0.58–0.66 × 0.45–0.58) and run 3 passed 16/16. Earlier walk artifacts in DB
(run 1/2 rectangle and report job) remain.

| Segment (automated UI actions) | Result | Wall-clock |
|---|---|---|
| `5m-1-login` (UI login → `#/tong-quan`) | PASS | 1.12 s |
| `5m-2-overview` | PASS | 0.30 s |
| `5m-2-portfolio` (1 holding row MSA 1.000 @63.720, giá 66.610, +2,9 tr, 66,6 tr) | PASS | 0.45 s |
| `5m-2-transactions` (2 rows; first `21/09/2026 Nạp tiền — — 100.000.000 0`) | PASS | 0.33 s |
| `5m-3-risk` (1 row MSA 1,00, 8 numeric values, risk text present) | PASS | 1.23 s |
| `5m-3-reports-view-download` (4 rows at run 3 time, first ready; download 50031 bytes, SHA matches job, 382 ms) | PASS | 0.96 s |
| `5m-4-chart` (`Mô phỏng` in chip/status/legend; canvas present) | PASS | 2.41 s |
| `5m-4-ctrlk-script` (palette → `script` → Enter opens `.ed`, 180 chars) | PASS | 0.39 s |
| `5m-5-account-profile` (`#/ho-so`, 1828 body chars) | PASS | 0.89 s |
| **5-minute automated total** | **PASS** | **8.072 s** vs 300 s budget |
| `10m-6a-drawing-create-autosave` (tool 995 ms; click→PUT 200 1053 ms incl. 800 ms debounce; version 3→4, count 3→4; new rectangle `5c2e3a66-ab14-4d75-9182-7390b97f260e`) | PASS | 4.66 s |
| `10m-6b-drawing-reload-persist` (reload GET 200 v4 count 4, persisted true, pixel grew, 460 ms; legend `Mô phỏng`) | PASS | 2.92 s |
| `10m-7-alerts` (`#/canh-bao`; 2 alert rule chips `Email: Đang bật`, `Trong ứng dụng: Đang bật`; 0 triggered alert rows, "Chưa có cảnh báo nào"; create button present) | PASS | 1.04 s |
| `10m-8-report-create-download` (job `189447cb-72d5-4167-b548-beccbdbd238f`; POST 202; `Sẵn sàng` @2820 ms; download 168 ms; 50031 bytes; SHA matches; 2 pages, 1793 chars; 11/11 checks) | PASS | 13.94 s |
| `10m-9-password-reset-mailpit` (dedicated disposable account; request 200; fresh Mailpit mail 137 ms; reset page hash clean `#/dang-nhap`; pw2 visible; confirm 200; login 200; `/me` 200) | PASS | 2.73 s |
| **10-minute automated total (5-min + extras)** | **PASS** | **33.374 s** (extras 25.302 s) vs 600 s budget |
| `fallback-1-offline-shell-palette` (offline: shell visible, palette opens, `navigator.onLine=false`, retry keywords) | PASS | 3.40 s |
| `fallback-2-online-recover` (online: `navigator.onLine=true` after reload, 1418 ms) | PASS | 1.42 s |
| Fallback automated total | PASS | 4.822 s |

Run 3's created rectangle: points `[{t:1797595200000,p:44187.35768574608},{t:1797624000000,p:42264.27054098004}]`,
style `{color:"#2BC4A4",width:1.6,dash:false}`. Console entries recorded in run 3 (12):
1×401 (login probe), 2×404, 9×`ERR_INTERNET_DISCONNECTED` during the intentional offline
window; the 401/404 entries were not further triaged and none blocked a check.

Final DB/state after all runs (read-only checks at 09:42 +07:00): `alembic_version =
0021_password_reset_tokens`; `chart_drawings` has 1 row (demo account, instrument 1,
version 4, 4 rectangles: Step A `ad9f162d…` + walk runs `ebc6b248…`, `8109b626…`,
`5c2e3a66…`); `report_jobs` has 20 rows total (all `done`), of which 5 belong to the demo
account (all PDF, 50031 bytes, SHA-256 `86e78ca6…`, ids `92eb0bc9…`, `b26b28fc…`,
`290940a9…`, `6c75dc8b…`, `189447cb…`); demo account has 4 portfolios and 2 `price_change`
alert rules (threshold 5.0, active/armed) with no triggered alert rows; 2 used password-reset
tokens on the demo account from account setup, 4 used tokens on the disposable reset account.
Mailpit holds 9 local messages.

The timed values measure real UI operations in automation only; they include scripted wait
times (including the real ~2.8–5 s report build wait) and **exclude presenter narration and
pacing**. They are **not** a 5/10-minute rehearsal; the Owner subsequently **waived** the
presenter-paced demo (**BỎ QUA**). These timings remain technical evidence only.

## Independent QA final report (`F12-KIỂM CUỐI`) on record candidate `228a021`

Independent QA read record candidate `228a021e99984423ed2ab8428d0636f3b8f0e54a`
(read-only; QA's own worktree was at `579da7cb2a1d34b35094dca1d11d9219440b38ca`, and QA
flagged that milestone difference to coordination) and tested the live
`iprm-f12-demo` stack built from product `33ab6b1ff646f9c26ae8f8a019d709dca033aff3`.
Candidate `228a021` changes only the two docs files; the running stack was still the
product-SHA build. QA re-verified daemon `8190974b-…`/root `/var/lib/docker-f12`,
8 services healthy, health 200 at `https://localhost:19492`, bundle SHA-256
`3C0FDE4E…79C17F9`, images edge `2593c4a09b06` / frontend `bce0c5886975` / backend
`c7fc09875d43`, and DB head `0021_password_reset_tokens`. QA made no commit.

| QA case (independent re-run on test data) | QA result | QA evidence summary |
|---|---|---|
| Report-job recovery (kill worker while a job is `running`, restart) | **PASS** | `running_left=1` after kill; restart → 30 jobs `done`, 0 hash mismatches, 39 PASS / 0 FAIL |
| Ctrl+K / focus from Overview | **PASS** | opens, `role=dialog`/`aria-modal`/`aria-hidden`, initial focus, Tab trap, Shift+Tab trap, Esc returns focus |
| Ctrl+K / focus from Chart board | **PASS** | same check set |
| Password reset via UI + local Mailpit | **PASS** | request → mail token → confirm → re-login succeeded |
| Persistent drawing | **PASS** | instrument 1: before 0 → after 1 → reload still 1, version 1 (using the correct two-click rectangle flow, not drag) |
| Report creation/download via UI | **PASS** | job `ef6df246…` `done`; PDF downloaded via UI matched `file_sha256` and size (49,821 bytes) |
| Offline / simulated feed | **PASS** | `Mô phỏng` badge; shell + palette usable offline; online recovery |

QA recorded 16–17 console messages per run, mainly expected login-page 401 probes and
intentional `ERR_INTERNET_DISCONNECTED` during the offline window; none blocked a case.
QA also confirmed the external evidence files exist and contain the claimed IDs
(`ad9f162d`, `b26b28fc` + `86e78ca6`, `189447cb` + `86e78ca6`) and the candidate docs do
not claim a presenter-paced rehearsal PASS or invent a rehearsal duration. QA's final
verdict was **CHƯA ĐỦ ĐIỀU KIỆN TRÌNH KÝ** because the open staging gates and the record
CI run were still missing; this record does not self-accept or claim F12 sign-off.

## Earlier scripted automated pass (historical, 20/12/2026)

Timed with Playwright on the verified stack. The rehearsal user was seeded with
`seed-demo-v2` (4 portfolios, transactions, paper group, alert rules, news); no credential is
recorded here. Drawing menu: Hình chữ nhật / Hình elip / Tam giác / Ghi chú chữ / Cờ đánh dấu.

| Segment | Result | Time |
|---|---|---|
| m1 login (UI) | PASS | 0.67s |
| m2 overview / transactions | PASS | 1.23s / 1.23s (2 transaction rows) |
| m3 risk / reports / account | PASS | 1.23s each (risk row present) |
| m4 chart / Ctrl+K script | PASS | 1.89s / 0.12s (badge "Mô phỏng") |
| m6 chart reload / drawings | PASS | 1.43s / 3.31s (drag done, persistence NOT asserted) |
| m7 alerts | PASS | 1.23s |
| m8 report create (UI) | PARTIAL | 2.06s (control clicked, form not scripted; API path PASS) |
| m9 password reset (Mailpit UI) | PASS | 4.11s |
| offline steps 1-5 | PASS | shell and palette usable offline, online recovery |

Automated action time: **8.83s** for the 5-minute script and **20.97s** for the 10-minute script,
against the 300s/600s budgets. This earlier pass was not a presenter-paced rehearsal and is
kept as history. The Owner subsequently **waived** the presenter-paced 5/10-minute rehearsal
(**BỎ QUA**): no complete rehearsal duration exists and it is **not PASS**. At that earlier
point drawing persistence and the report form were **CHƯA KIỂM**; both later **PASS** in
Step A / Step B and were independently re-verified by QA (the earlier PARTIAL row is kept
as history). Trusted staging TLS remains **CHƯA KIỂM**.

## Final demo decision, handover and state

- The prepared 5-minute and 10-minute tables (presenter action, talk track, expected
  result, estimated time, measured automated time, fallback playbook and pre-brief
  reference) remain in `docs/v3/kich-ban-demo.md`, clearly marked as reference material.
- **Owner decision (20/12/2026): presenter-paced 5/10-minute demo is BỎ QUA.** The earlier
  "waiting presenter / rehearsal blocked" status is superseded. There is no complete
  presenter-paced rehearsal, no rehearsal duration and no presenter-demo PASS.
  Automated technical walk: PASS 16/16 (5-min actions 8.072 s; 10-min actions 33.374 s;
  fallback 4.822 s) — technical evidence only, never a presenter rehearsal time.
- A temporary presenter Chromium window had been opened earlier with a fresh isolated
  profile and scoped `ignoreHTTPSErrors`; it was closed after route-only browsing
  (09:56–10:11 +07:00) without any start/end markers. It produced no recorded rehearsal
  segment or duration and is **not** counted as a rehearsal/PASS; its profile was
  deleted. The Owner decision above supersedes the earlier waiting/blocked status.
- Do not present automated timings as rehearsal timings or invent a rehearsal duration.
  Because the rehearsal was waived, no human rehearsal timing log is required or claimed.
- Demo run notes: each full automated walk creates 1 rectangle (version increments by 1)
  and 1 done PDF report job in its run, and rotates the disposable reset account's
  password. The demo account itself remains at 4 rectangles (v4), 5 demo PDF report jobs
  (all 50031 bytes, same SHA-256), 2 active `price_change` alert rules and 0 triggered
  alerts. Independent QA later added separate test data to the same isolated stack
  (final read-only snapshot 10:32 +07:00: 30 report jobs all `done`, 2 `chart_drawings`
  rows, 11 local Mailpit messages; 8/8 services healthy, health 200); that QA data does
  not change the demo account state. Any rerun/reset stays on the isolated stack only
  after re-verifying target identity; do not run seed/migration on 9443 or any other
  unapproved target.
- Temp evidence path for handover/support: `%TEMP%\opencode\f12-turn3\` (scripts
  `setup-account.js`, `step-a-drawing.js`, `step-b-report.js`, `demo-walk.js`,
  `verify_pdf.py`; JSON evidence, screenshots, PDFs) and QA/record temp artifacts under
  `%TEMP%\opencode\f12-prep3\` / `f12-presenter\`. These are outside Git; evidence is
  not tracked in the repository. Temp credential files remain outside Git with ACL
  restricted to Owner + SYSTEM + Administrators, and the presenter browser profile was
  deleted after the window closed; credentials have not yet been deleted/rotated. Never
  commit passwords, cookies, tokens, reset links or credentials content.

## Not verified / open gates (unchanged)

- Presenter-paced full 5/10-minute demo rehearsal: **BỎ QUA** by Owner decision (no
  complete rehearsal duration, not PASS; only the automated technical walk is timed).
- Multi-user/multi-tab drawing conflict (HTTP 409/merge): **CHƯA KIỂM**; drawing tool coverage
  is rectangle only, single headless context at 1440×900.
- Report paths: XLSX generation, AI-summary enabled (provider is stub), failed-job/error UI
  rendering and retry: **CHƯA KIỂM**. PDF monthly success path, size/SHA/2-page verification
  and UI download: PASS (re-verified independently by QA on separate test data). Report wait
  time is a single isolated-stack measurement.
- Alert evaluation/trigger UI (actual notification firing): **CHƯA KIỂM** in this turn; walk
  only observed existing active rules and the empty triggered-alert table.
- Trusted staging TLS: **CHƯA KIỂM** (self-signed local edge + approved scoped
  `ignoreHTTPSErrors` test bypass is not evidence). Real Google OAuth: **CHƯA KIỂM**
  (button absent on this isolated config). Real SMTP sandbox: **CHƯA KIỂM** (local
  Mailpit PASS is a local sandbox, not evidence for a real mail service). Backup/restore/
  rollback on staging: **CHƯA KIỂM**. These open gates are not waived or accepted by the
  F12 decisions above.
- F11 real-service matrix: **CHƯA KIỂM**. CI for the final record SHA: **CHƯA CÓ RUN**.
- Hard 20 GB VHDX quota (no Hyper-V module to read max size): **CHƯA KIỂM**.
- Fallback already verified: the stack runs with `simulated` feed (no Binance dependency),
  stays interactive offline (shell + palette) and recovers online.

## Record commit and cleanup decision

- The prior record candidate was committed locally as
  `228a021e99984423ed2ab8428d0636f3b8f0e54a` (parent
  `579da7cb2a1d34b35094dca1d11d9219440b38ca`), not pushed. This final record update is a
  local child commit of `228a021e99984423ed2ab8428d0636f3b8f0e54a`; its resulting SHA
  is reported in the final commit result/handover because a commit cannot embed its own
  SHA. No F12 self-acceptance, no push.
- Cleanup decision: the isolated `iprm-f12-demo` stack is **left running** (8 services
  healthy, health 200 at 10:32 +07:00) for handover/review; no cleanup/down was performed.
  Only the project `iprm-f12-demo` on WSL `iprm-f12` may be stopped later; Docker Desktop's
  `iprm-v3` and ports 9443/8443 were not touched. Presenter temp browser profile was
  deleted; temp credentials/evidence remain outside Git under `%TEMP%\opencode\` for
  handover (lock down/delete and rotate after the session as required).

## Stop the test stack

`wsl -d iprm-f12 -e docker compose ... down` for project `iprm-f12-demo` only.
Do **not** touch Docker Desktop's `iprm-v3` project or the `9443` website.
