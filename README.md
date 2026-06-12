# Insurance Claim Agent

An automated agent that monitors your Gmail inbox for insurance claim emails, analyzes them with OpenAI, compares against your policy knowledge base (RAG), and sends a decision email back to the client.

## How it works

```mermaid
flowchart LR
    A[Gmail Inbox] --> B[Download Attachments]
    B --> C[Extract PDF / Image Text]
    C --> D[Parse Claim]
    D --> E[RAG Policy Lookup]
    E --> F[OpenAI Decision]
    F --> G[Send Reply Email]
```

1. **Gmail** — Polls for unread claim emails and downloads PDF/image attachments
2. **Attachments** — Extracts text from PDFs; uses OpenAI Vision for images and scanned PDFs
3. **Parser** — Combines email body + attachment text into structured claim data
4. **RAG** — Retrieves relevant policy chunks from ChromaDB
5. **Decision** — OpenAI decides: Approved / Partially Approved / Denied / Pending Info
6. **Reply** — Sends a professional decision email to the claimant

## Quick start

### 1. Install dependencies

```bash
cd "Insurance_Claim_Agent 2"
python -m venv .venv
.venv\Scripts\activate        # Windows
pip install -r requirements.txt
```

### 2. Configure OpenAI

Copy `.env.example` to `.env` and add your API key:

```bash
copy .env.example .env
```

Edit `.env`:

```
OPENAI_API_KEY=sk-your-actual-key
```

### 3. Set up Gmail (one-time)

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a project (or use existing)
3. **Enable** the **Gmail API**
4. **OAuth consent screen** → External → add your Gmail as a **Test user**
5. **Credentials** → Create **OAuth Client ID** → **Desktop app**
6. Download the JSON file and save it as:

   ```
   credentials/credentials.json
   ```

7. Run the OAuth setup (opens browser):

   ```bash
   python scripts/setup_gmail.py
   ```

   This saves `credentials/token.json` for future runs.

### 4. Build the RAG database

Add your own policy `.txt` files to `data/policies/` (sample auto, health, and guidelines are included), then:

```bash
python main.py ingest
```

### 5. Run the agent

**Continuous polling** (checks inbox every 60 seconds):

```bash
python main.py run
```

**Single check** (process once and exit):

```bash
python main.py run --once
```

## Testing

Send yourself an email with subject **"Insurance Claim"** from another account (or the same one). Example body:

```
Hi,

I am John Smith, policy number AUTO-12345. On March 10, 2026 my car was rear-ended
at Main St & 5th Ave. Repair estimate is $3,200. I have attached photos and the
police report.

Thank you,
John Smith
```

The agent will parse it, look up auto policy rules, decide, and reply with the outcome.

### Testing with attachments

You can also send claims with **PDF attachments** (police reports, repair estimates) or **images** (photos of handwritten forms, damage, medical bills). The agent will:

- **PDFs with text** — extract text directly
- **Scanned PDFs** — OCR each page via OpenAI Vision
- **Images (JPG, PNG, etc.)** — read handwritten/printed text via OpenAI Vision

Example: send an email with subject **"Insurance Claim"**, a short body like *"Please see attached claim form"*, and attach a PDF or photo of the claim details.

## Customization

| Setting | Location |
|---------|----------|
| Gmail search query | `GMAIL_CLAIM_QUERY` in `config.py` |
| Policy documents | `data/policies/*.txt` — re-run `python main.py ingest` after changes |
| OpenAI model | `OPENAI_MODEL` in `.env` |
| Vision/OCR model | `OPENAI_VISION_MODEL` in `.env` |
| Max attachment size | `MAX_ATTACHMENT_SIZE_MB` in `.env` (default 10 MB) |
| Max PDF pages for OCR | `MAX_PDF_PAGES_FOR_OCR` in `.env` (default 10) |
| Poll interval | `POLL_INTERVAL_SECONDS` in `.env` |

## Project structure

```
├── main.py                 # CLI entry point (Gmail agent)
├── backend/
│   └── app.py              # FastAPI claim validation API
├── knowledge_base/         # Markdown policies for the API RAG
├── config.py               # Settings
├── src/
│   ├── agent.py            # Main orchestrator
│   ├── email_client.py     # Gmail read/send + attachment download
│   ├── attachment_processor.py  # PDF text + image/scanned OCR
│   ├── claim_parser.py     # Extract claim from email + attachments
│   ├── rag_store.py        # ChromaDB vector store
│   └── decision_engine.py  # LLM decision + reply draft
├── data/policies/          # Your policy documents (Gmail agent RAG source)
├── scripts/
│   ├── setup_gmail.py      # OAuth authorization
│   └── ingest_policies.py  # Index policies into RAG
└── credentials/            # Gmail OAuth files (gitignored)
```

### Run the FastAPI backend (optional)

```bash
uvicorn backend.app:app --reload
```

Then open http://127.0.0.1:8000/docs to test `/validate-claim`.

## Requirements

- Python 3.10+
- OpenAI API key
- Gmail account with Google Cloud OAuth credentials

## Notes

- Processed email IDs are stored in `data/processed_emails.json` so the same claim is not handled twice.
- This is a demo/prototype — review decisions before production use and add human-in-the-loop if needed.
- For production, use a dedicated claims mailbox and tighten the Gmail search query.
