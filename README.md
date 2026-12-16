# Document Intelligence Pipeline

Upload PDF documents, extract their contents, search them, and ask questions
using RAG.

This project follows `guide.md`, with one change: the database is **MySQL from
XAMPP** instead of PostgreSQL with pgvector.

## What works now

- FastAPI backend with `/health` and `/api/v1/health`.
- PDF upload with validation:
  - PDF extension check.
  - PDF content signature check (`%PDF-`).
  - Size limit of 10 MB (configurable).
  - Files stored under `storage/uploads/` with generated names.
- Uploaded documents are stored in MySQL, so the list survives backend restarts.
- Text extraction with PyMuPDF runs in the background after upload:
  - Status flow: `uploaded` -> `processing` -> `completed` or `failed`.
  - Text is extracted in sorted reading order and cleaned before saving.
  - Extracted text is saved page by page.
  - Failed documents store a safe error message.
  - Pending documents are processed again when the backend restarts.
- OCR for scanned pages with Tesseract:
  - Pages with little or no selectable text are detected automatically.
  - The page is rendered to an image and read with Tesseract.
  - OCR text replaces the empty page text and keeps the page number.
  - OCR pages and OCR failures are saved and shown on the document page.
  - A missing Tesseract install gives a clear error message.
- AI analysis with OpenRouter runs after text extraction:
  - Short summary.
  - Document type.
  - Structured fields with source page and optional confidence.
  - Model output is validated with Pydantic. Document text is treated as
    untrusted input.
  - Long documents are cut at 24,000 characters for analysis in this version.
- Semantic search with OpenRouter embeddings:
  - Text is split into overlapping chunks per page (about 1,200 chars).
  - Chunks and embeddings are saved in `document_chunks`.
  - Cosine similarity is computed in Python, combined with keyword matching.
  - If the embedding model fails, search falls back to keyword matching.
- RAG chat:
  - Finds the best matching chunks for a question.
  - Sends only those excerpts to the LLM with a strict grounding prompt.
  - Returns an answer and source links with document, page, and excerpt.
  - Says clearly when the answer is not found in the documents.
- Reprocess endpoint and "Re-run analysis" button to analyze a document again
  (for an older upload or a failed document).
- List and get uploaded documents, processing status, and extracted text.
- Document detail page shows the AI summary, extracted fields (with page
  numbers), OCR details, and extracted text by page.
- Next.js frontend:
  - Upload page with validation messages and backend health status.
  - Documents page with uploaded document list.
  - Document detail page with OCR notes, fields, and text.
  - Search page for meaning-based and keyword search.
  - Chat page for questions with source links.

## Stack

- Frontend: Next.js, TypeScript, Tailwind CSS
- Backend: FastAPI, SQLAlchemy, PyMySQL, Python 3.11+
- Database: XAMPP MySQL (InnoDB, `utf8mb4`)
- LLM and embeddings: OpenRouter (`https://openrouter.ai/api/v1`)

### Embeddings in MySQL

MySQL has no pgvector extension. Embeddings are stored as JSON lists of numbers
in the `document_chunks.embedding` column. At this project's scale, the backend
computes cosine similarity in Python. If the data grows large later, you can
move the vectors to a dedicated vector store.

## Setup

### 1. Start MySQL in XAMPP

Open the XAMPP Control Panel and start **MySQL**. Default XAMPP settings are
used: host `127.0.0.1`, port `3306`, user `root`, empty password.

### 2. Backend

```bash
cd backend
python -m venv .venv
```

Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

macOS/Linux:

```bash
source .venv/bin/activate
```

Install packages:

```bash
pip install -r requirements.txt
```

Create your `.env` from `.env.example`. The database line uses XAMPP defaults:

```env
DATABASE_URL=mysql+pymysql://root:@127.0.0.1:3306/document_intelligence
```

If your MySQL root user has a password, add it after the colon. Special
characters must be URL-encoded.

### Tesseract OCR

Scanned PDFs need the Tesseract program on the operating system. The Python
package `pytesseract` does not install Tesseract itself.

1. Install Tesseract (Windows installer: https://github.com/UB-Mannheim/tesseract/wiki).
2. Set the program path in `backend/.env`. On Windows, use forward slashes so
   the path is parsed correctly:

   ```env
   TESSERACT_CMD=C:/Program Files/Tesseract-OCR/tesseract.exe
   OCR_LANGUAGE=eng
   ```

   If you leave `TESSERACT_CMD` empty, the backend checks `PATH` and the default
   Windows install paths. Only English language data (`eng`) is needed here.

Add your OpenRouter API key and model names:

```env
LLM_API_KEY=your_openrouter_key
LLM_BASE_URL=https://openrouter.ai/api/v1
LLM_MODEL=your_chat_model
EMBEDDING_MODEL=your_embedding_model
```

Do not commit `backend/.env`. Model names must match models available in your
OpenRouter account. Example embedding model on OpenRouter:
`openai/text-embedding-3-small`.

Run the backend:

```bash
uvicorn app.main:app --reload --port 8000
```

On startup the backend creates the `document_intelligence` database and its
tables automatically. You can also create it in phpMyAdmin:

```sql
CREATE DATABASE IF NOT EXISTS document_intelligence
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

Open:

- `http://localhost:8000/health`
- `http://localhost:8000/docs`

### 3. Frontend

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:3000`.

The frontend uses `NEXT_PUBLIC_API_URL` (default `http://localhost:8000`).
Copy `frontend/.env.example` to `frontend/.env.local` to change it.

## Database tables

Created automatically by SQLAlchemy:

- `documents`: original file details, status, extracted text, summary,
  document type, error message, timestamps.
- `document_chunks`: text chunks with page number and embedding JSON,
  linked to `documents` with `ON DELETE CASCADE`.
- `document_extractions`: structured fields with optional confidence and
  source page, linked to `documents` with `ON DELETE CASCADE`.

You can view them in phpMyAdmin under the `document_intelligence` database.

## API endpoints (current)

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/health` | Backend health |
| GET | `/api/v1/health` | Versioned health check |
| POST | `/api/v1/documents` | Upload a PDF (`multipart/form-data`, field `file`) |
| GET | `/api/v1/documents` | List uploaded documents |
| GET | `/api/v1/documents/{id}` | Get one document |
| GET | `/api/v1/documents/{id}/status` | Check processing status |
| GET | `/api/v1/documents/{id}/text` | Get extracted text by page |
| GET | `/api/v1/documents/{id}/extractions` | Get AI-extracted fields |
| POST | `/api/v1/documents/{id}/process` | Reprocess a document (extract + OCR + AI + embeddings) |
| POST | `/api/v1/search` | Search chunks (`query`, optional `document_ids`, `limit`) |
| POST | `/api/v1/chat` | Ask a question (`question`, optional `document_ids`, `limit`) |

Example search request:

```json
{ "query": "how much money was paid?", "limit": 5 }
```

Example chat response:

```json
{
  "question": "What is the invoice total?",
  "answer": "The invoice total is LKR 25,000. [1]",
  "sources": [
    {
      "document_id": "...",
      "filename": "invoice.pdf",
      "page_number": 1,
      "excerpt": "Total Amount: LKR 25,000"
    }
  ]
}
```

## Roadmap

- Milestone 1: Basic application (done)
- Milestone 2: PDF text extraction (done)
- Milestone 3: OCR (done; Tesseract with PyMuPDF page rendering)
- Milestone 4: AI analysis (done)
- Milestone 5: Database (MySQL persistence for documents done)
- Milestone 6: Semantic search (done; JSON embeddings in MySQL, cosine in Python)
- Milestone 7: RAG chat (done; grounded answers with source excerpts)
- Milestone 8: Reliability and deployment
