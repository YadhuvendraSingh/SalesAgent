# Free AI Sales Agent (`sales-agent`)

An open-source, **8-agent AI sales automation** system built for founders and agencies. It uses free-tier components and local SQLite, so you can run an entire autonomous sales department at near-zero software cost.

## What's included
- **8 specialized agents:** BDR, SDR, Account Executive, Account Manager, CSM, Sales Director, Sales Manager, Sales Ops
- **Streamlit dashboard:** lead sourcing, CRM, outreach queue, and agent logs
- **Free-tier integrations:** Gemini 2.0 Flash, Gmail SMTP, Google Sheets, and Apollo-style person search
- **No paid dependencies:** you supply your own API keys via `.env`

## Quick start
1. Clone and enter:
   ```bash
   git clone https://github.com/YadhuvendraSingh/SalesAgent.git
   cd SalesAgent
   ```
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Copy `.env.example` to `.env` and fill in:
   - `GEMINI_API_KEY`
   - `APOLLO_API_KEY`
   - `GMAIL_ADDRESS`
   - `GMAIL_APP_PASSWORD`
   - `GOOGLE_SHEET_ID`
   - `GOOGLE_SERVICE_ACCOUNT_JSON`
4. Launch:
   ```bash
   streamlit run project/app.py
   ```

## Data privacy / credentials
- **Never commit real keys.** `.gitignore` blocks `.env`, service account JSON, databases, and draft folders.
- If you cloned this and see a `.env`, delete it and create your own from `.env.example`.

## Project map
- `project/app.py` — Streamlit workspace
- `project/agents.py` — 8 autonomous agents
- `project/apollo_api.py` — Person search + generic AI fallback lead gen
- `project/gmail_sender.py` — SMTP + local draft fallback
- `project/google_sheets.py` — SQLite ↔ Sheets sync
- `project/orchestrator.py` — demo simulation runner

## Architecture
See `ROADMAP.md` for the full technical blueprint, phase-by-phase build plan, and agency pitching guide.

## License
MIT. Use privately, pitch it as a service, or extend it.
