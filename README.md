# Live Kidz

A working crèche (childcare centre) management system built from the **Live Kidz specification v1.0** and the **Live Kidz Play — 24 Games** catalogue.

The application is a single-centre, multi-role web application with a friendly, accessible design system and a complete child play mode.

## Stack

- Python 3.12 + Flask 3
- SQLite via the standard-library `sqlite3` module
- Server-rendered Jinja templates
- Custom CSS and vanilla JavaScript (no build step, no external UI framework)
- Web Audio tones for game feedback; emoji visuals so no image assets are required

## Quick start

From this folder:

```powershell
python seed.py
python app.py
```

Then open <http://127.0.0.1:5000>.

Or use the helper script, which creates a virtual environment, installs Flask, seeds the database and starts the server:

```powershell
.\run.ps1
```

To reset the data, stop the server, delete `livekidz.db` (or run `python seed.py` again) and restart.

## Accounts

Every seeded account uses the password **`LiveKidz123!`**.

| Role | Email |
| --- | --- |
| Platform administrator | `platform@livekidz.co.za` |
| Centre administrator | `admin@livekidz.co.za` |
| Teacher (Rainbow Rascals / Smart Owls) | `teacher@livekidz.co.za` |
| Parent / guardian (Amara & Kganya) | `parent@livekidz.co.za` |

Additional seeded staff and parent accounts are visible in the centre admin’s **Staff** page. Sign in with the email and password above.

## What is implemented

| Requirement | Where to find it |
| --- | --- |
| **FR-01 Authentication & roles** | `/login`, role-aware navigation, password hashing, session auth, 403/404 handling |
| **FR-02 Role dashboards** | `/admin`, `/today`, `/parent`, `/platform` |
| **FR-03 Curriculum modules** | `/learning`, module detail, lessons, video links/uploads, AI studio drafts, publish workflow, family view |
| **FR-04 Parent checklist** | `/learning` → materials, “I have it” / “Need help” acknowledgements |
| **FR-05 Development portfolio** | `/observations`, `/progress/<child>` with draft → release workflow |
| **FR-06 Messaging** | `/messages`, private threads, participants, read state |
| **FR-07 Notifications** | Bell/inbox, unread counts, per-action notifications |
| **FR-08 Attendance & daily care** | `/attendance` — per-day class register with Present / Late / Absent / Expected, bulk save, arrival times and late reasons, check-in/out, daily timeline, absence notices |
| **FR-09 Health & safety** | `/health` — illness, allergy, injury and medication sessions with severity, action taken, guardian notifications and resolution; `/my-health` for families; allergies, incidents, consent and authorised pick-up |
| **FR-10 Calendar** | `/calendar`, events, RSVP, class audiences |
| **FR-11 Games** | `/games` catalogue, assignments, `/play` child mode, 24 games |
| **FR-12 CRUD** | Children, classes, staff, modules, lessons, invoices, events, observations |
| **FR-13 Finance & reporting** | `/admin/finance`, `/fees`, invoices, payments and invoice-status changes; `/admin/fee-plans` to create, edit, archive and assign fee plans; `/admin/reports` with class, date, status, domain and category filters, themed charts, CSV/XLSX exports |

### Daily register and health sessions

**Register** (`/attendance`, admin and teacher): choose a class and a day (arrows move to previous/next day), then use **Take the register** to set every child to Present, Late, Absent or Expected in one save. The arrival time and late reason are kept with the record. Individual cards also offer quick Check in, Mark late (with time and reason), Check out and Absent actions. Late status is preserved when a child is collected, and the day's totals show present, late, expected and absent separately. Guardians see the status on the family home screen and daily timeline.

**Health** (`/health`, admin and teacher; `/my-health`, parents): log an illness, allergy reaction, injury, medication or routine check against a child. Each session records symptoms, severity, temperature, action taken and medication, starts as Open (or Monitoring for severe cases), and can be resolved with an outcome. Guardians are notified in the portal when selected (always for severe cases) and see sessions on their health page, the child's profile, the daily timeline and "More". The staff board also shows an allergy register built from each child's recorded allergies. Sensitive entries are attributed through the audit log.

### Learning videos and generative studio

**Videos** (`/learning/<module>`): staff can add a safe http/https link (YouTube, Vimeo or direct MP4/WebM) or upload an MP4, WebM, OGG, MOV or M4V file up to 100 MB. Media can be attached to the whole module or a specific lesson, removed later, and is served only to the centre and its published-module guardians. Families see shared clips on `/learning/checklist` once the module is published.

**AI studio** (`/learning/<module>/studio`): describe a lesson, story/activity pack or playable game. When `OPENAI_API_KEY` (or `LIVEKIDZ_AI_API_KEY`) is set, the app requests a structured JSON draft from `gpt-4o-mini`; otherwise it uses a deterministic offline template generator. Drafts are previewed as JSON and only become a lesson or a game library entry after a teacher chooses **Use draft**. Generated games use the existing hint-friendly, timer-free child engine. No ad, chat, purchase, streak or ranking content is generated.

**Fee plan customization** (`/admin/fee-plans`, centre admin only): create, edit, archive, reactivate and delete fee plans. Each plan has a name, amount, billing cycle (daily, weekly, monthly, per term or annual) and description. Amounts accept friendly inputs such as `R 3,200.50`. Children can be assigned to active plans from the same page; new invoices use each child's assigned plan, while already-issued invoices keep their original amount. Archiving protects history, assigned plans cannot be deleted, and at least one active plan is always kept for invoicing. Existing databases gain the `status` column automatically on startup.

**Invoice status changes** (`/admin/finance`, centre admin only): each invoice can be moved between Due, Overdue, Paid and Cancelled from the invoice list. Every change is recorded in the audit log. Moving an invoice to Paid with no receipt automatically creates a manual receipt for the full amount so payment totals stay consistent; existing receipts are never deleted. Cancelled invoices are excluded from billed and outstanding totals, fee-ageing reports and guardian “Pay now” actions.

**Report filters and exports** (`/admin/reports`): narrow attendance, enrolment, fee ageing, module completion, development evidence and game engagement by class, date range, module status, development domain and game category. Filtered URLs are bookmarkable. The page shows themed “kid charts” (attendance rainbow donut, class/place bars, coin buckets, module progress tiles, sprouting evidence bars and playful game bars) and can be printed to PDF. **CSV** and **Excel (.xlsx)** buttons export the same filtered data as seven sheets/sections. All queries live in `reporting.py` so the page and both exports share exactly the same logic; the XLSX writer uses only the Python standard library.

### Roles

- **Platform administrator** — tenant overview, plans and service health.
- **Centre administrator** — full centre operations: children, classes, staff, attendance, learning, games, messages, calendar, finance, reports, settings and audit.
- **Teacher** — own classes, register, lesson plans, observations, games, messages and calendar.
- **Parent / guardian** — children’s profiles and timelines, learning and checklists, portfolio, messages, calendar, fees, consent and pick-up.
- **Restricted child play mode** — adult-launched, one child at a time. No ads, chat, purchases, external links, public rankings or streak pressure.

## The 24 games

All games use data-driven templates and short, hint-friendly rounds. Hints are always available; completion records participation and support level, never a public ranking.

| Code | Game | Template |
| --- | --- | --- |
| LK-01 | Alphabet Adventure | choice |
| LK-02 | Phonics Train | choice |
| LK-03 | Missing Letter | choice |
| LK-04 | Picture Word Match | choice |
| LK-05 | Counting Safari | count |
| LK-06 | Number Train | choice |
| LK-07 | Little Shopkeeper | count |
| LK-08 | Pattern Detective | pattern |
| LK-09 | Animal Kingdom | choice |
| LK-10 | Weather Explorer | choice |
| LK-11 | Space Adventure | choice |
| LK-12 | Growing Garden | sequence |
| LK-13 | Little Picasso | canvas |
| LK-14 | Music Maker | rhythm |
| LK-15 | Build a House | placement |
| LK-16 | Dress the Character | multi |
| LK-17 | Emotion Explorer | multi |
| LK-18 | Kindness Adventure | choice |
| LK-19 | Healthy Habits | sequence |
| LK-20 | Daily Routine Challenge | sequence |
| LK-21 | Puzzle World | placement |
| LK-22 | Maze Adventure | grid |
| LK-23 | Spot the Difference | spot |
| LK-24 | Treasure Hunt | choice |

The play engine lives in `static/js/games.js` and supports `choice`, `count`, `pattern`, `sequence`, `memory`, `canvas`, `rhythm`, `placement`, `multi`, `grid` and `spot` templates.

## Safety and privacy choices

- Child mode is launched and ended by an adult; it never exposes navigation, messaging, finance or account controls.
- No advertising, purchases, external links, child-to-child chat or public leaderboards.
- Observations are private drafts until a teacher releases them.
- Consent is per child and separate from enrolment; media consent can be withdrawn.
- Sensitive actions are written to an attributed audit log.
- Tenant-scoped queries keep centre data isolated.

## Project structure

```
live-kidz/
├─ app.py                 # Flask routes, auth, role checks, helpers
├─ reporting.py           # Reusable report queries, chart data, CSV/XLSX export
├─ schema.sql             # SQLite schema (36 tables)
├─ seed.py                # Sample data and all 24 game payloads
├─ requirements.txt
├─ run.ps1
├─ templates/
│  ├─ base.html           # shell, navigation, flashes
│  ├─ admin/ teacher/ parent/ learning/ games/ platform/
│  └─ ...
├─ static/
│  ├─ css/app.css         # design system, responsive layout, game styles
│  └─ js/
│     ├─ app.js           # menu, tabs, flash dismissal
│     └─ games.js         # data-driven play engine
└─ livekidz.db            # created by seed.py
```

## Design system

- Purple `#5638A5`, teal `#087E83`, sunshine `#FFD166`, coral `#FF826E`
- Rounded cards, friendly mascots, large touch targets and clear focus states
- Status is never communicated by colour alone — badges and text labels are always present
- Responsive layout with a mobile navigation drawer and print-friendly reports

## Integration notes

- Email, push delivery and hosted card payments are not configured yet; in-app notifications are live.
- The database is SQLite and seeded for one tenant/centre.
- Game media uses emoji and Web Audio rather than licensed artwork or recordings.
- Production runs Gunicorn behind nginx; set `LIVEKIDZ_SECRET` in `/etc/livekidz/livekidz.env` before real use.

## Production deployment

Live Kidz runs on a DigitalOcean Droplet at:

- <https://creche.infinityendconcepts.co.za>
- <https://www.creche.infinityendconcepts.co.za>

The `http://` addresses and the bare IP redirect to the canonical HTTPS domain.

| Piece | Location |
| --- | --- |
| Source (GitHub) | <https://github.com/infinityendconcepts-crypto/creche> |
| App directory | `/opt/live-kidz` |
| Python env | `/opt/live-kidz/.venv` |
| Database / uploads | `/opt/live-kidz/livekidz.db`, `/opt/live-kidz/uploads/videos` |
| Secret | `/etc/livekidz/livekidz.env` (`LIVEKIDZ_SECRET`) |
| Gunicorn | `127.0.0.1:8000`, systemd unit `livekidz` |
| nginx site | `/etc/nginx/sites-available/livekidz` |
| TLS | Certbot, auto-renewing |

Redeploy after a code change:

```bash
cd /opt/live-kidz
git pull
.venv/bin/pip install -r requirements.txt
chown -R www-data:www-data /opt/live-kidz
systemctl restart livekidz
curl -fsS http://127.0.0.1:8000/healthz
```

Deployment templates are kept in `deploy/` (`livekidz.service`, `nginx-livekidz.conf`). Database and uploaded videos are runtime data and are not committed to Git.
