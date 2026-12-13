# Invoice Review Lab

A supplier bills **$518** against a **$480** purchase order. Which line triggered the exception, and can the invoice reach the export anyway?

Open the sample inbox to investigate. The app displays the original text beside the expected amount and blocks approval on the server. No cloud account or API key is needed.

**Python 3.12 · FastAPI · SQLite · PDF text extraction · Optional local AI**

## Try it in three minutes

Run these commands from the project folder. On Windows use `.venv\\Scripts\\activate` in Command Prompt instead of the `source` line.

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn app:app --host 127.0.0.1 --port 8000
```

Open [the inbox](http://127.0.0.1:8000) and select **Load four examples** on an empty database.

| Invoice | What to check | Expected result |
| --- | --- | --- |
| Cedar Print · CP-502 | $518 received versus $480 expected | Amount mismatch. Reject with a note. |
| Kite Paper · KP-118 | The same invoice appears twice | Only the original is eligible for approval. |
| Juniper Works · JW-103 | Supplier and amount match PO-206 | Add a note, approve and export the CSV. |

Exporting after approving just JW-103 produces one data row for $975. Reopening the browser preserves the review history.

## How a document reaches the export

```mermaid
flowchart TD
    A[Text or PDF] --> B{Choose extractor}
    B --> C[Label rules]
    B --> D[Local model selects lines]
    C --> E[Validate source and amounts]
    D --> E
    E --> F{PO and duplicate checks}
    F -->|Exception| G[Reject and resubmit]
    F -->|Match| H[Human review]
    H -->|Reject| G
    H -->|Approve| I[Approved CSV]
```

### Bring a sample

Use **Import invoice** with a text-based PDF or UTF-8 text. One invoice per file, one field per line, up to 2 MB and five pages. This corrected example matches the demo order. Reject the original CP-502 before importing it.

```text
Supplier: Cedar Print
Invoice: CP-502
PO: PO-205
Total: USD 480.00
```

The rules accept alternate labels such as Vendor, Invoice Number, Purchase Order and Amount Due. The reference orders are visible in the inbox and defined in `app.py`.

### Optional AI extraction

If Ollama is running locally with a model installed, set `OLLAMA_MODEL` to the exact installed model name before starting the server. On PowerShell, use `$env:OLLAMA_MODEL = "your-model-name"`. Select **Use local AI** during import.

The model proposes line numbers, never a price or an approval. The backend checks the indices and parses values from the corresponding source lines. Each selected line must still contain a colon. Incorrect line selection remains possible, so the reviewer checks the evidence. The default rules path works with Ollama turned off.

## Engineering decisions

- **Money:** parse with Decimal and store integer cents. Only positive USD amounts are supported. Unmarked amounts are assumed to be USD.
- **Duplicate prevention:** serialize the duplicate lookup and insert using SQLite BEGIN IMMEDIATE. A previously rejected invoice may be re-imported. Flags are recorded at import and do not auto-clear.
- **Review integrity:** require a non-blank note, block flagged approvals and prevent a second decision on a completed review. Each transition adds a timestamped event.
- **Data minimisation:** keep selected text lines and review notes locally in review.db. Uploaded PDF bytes are not saved to disk by the application.
- **Human control:** no payment or accounting entry is initiated.

## API and tests

Interactive API documentation is at [localhost:8000/docs](http://127.0.0.1:8000/docs). The import endpoint accepts raw file bytes, not multipart form data.

| Method | Route | Purpose |
| --- | --- | --- |
| POST | /api/invoices | Import raw invoice text or PDF. Add ?ai=true for local AI. |
| GET | /api/invoices | Inspect orders, source lines, exceptions and decisions. |
| POST | /api/invoices/{id}/decision | Supply action (approved or rejected) and a note. |
| GET | /api/export.csv | Download approved rows only. |

Run `python -m unittest -v`. Tests use temporary databases and mock the Ollama HTTP response. They cover ambiguous totals, blank PDFs, duplicate submissions, conflicting decisions, monetary validation and CSV output.

## Scope

This is a local portfolio project for fictional data. It compares supplier and total to a single purchase order. It does not implement OCR, line-item matching, cumulative balances, user authentication or a tamper-proof audit log. Do not expose the demo to the internet or use real financial records. A hosted version would need isolated PDF processing, access controls, retention limits and a transactional multi-user database.
