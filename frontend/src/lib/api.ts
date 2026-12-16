export const API_URL =
  process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export const MAX_UPLOAD_MB = 10;

export type DocumentStatus = "uploaded" | "processing" | "completed" | "failed";

export interface OcrFailure {
  page_number: number;
  message: string;
}

export interface DocumentItem {
  id: string;
  filename: string;
  file_size: number;
  status: DocumentStatus;
  created_at: string;
  summary: string | null;
  document_type: string | null;
  error_message: string | null;
  ocr_pages: number[] | null;
  ocr_failures: OcrFailure[] | null;
}

export interface DocumentListResponse {
  documents: DocumentItem[];
  total: number;
}

export interface UploadResponse {
  id: string;
  filename: string;
  status: DocumentStatus;
}

export interface ExtractedPage {
  page_number: number;
  text: string;
}

export interface DocumentText {
  document_id: string;
  filename: string;
  pages: ExtractedPage[];
  total_pages: number;
}

export interface ExtractedField {
  field_name: string;
  field_value: string;
  confidence: number | null;
  source_page: number | null;
}

export interface DocumentExtractions {
  document_id: string;
  fields: ExtractedField[];
}

async function parseError(response: Response): Promise<string> {
  try {
    const body = await response.json();
    if (typeof body?.detail === "string") {
      return body.detail;
    }
    if (Array.isArray(body?.detail) && body.detail[0]?.msg) {
      return String(body.detail[0].msg);
    }
  } catch {
    // Use the generic message below when the body is not JSON.
  }
  return `Request failed with status ${response.status}.`;
}

export async function checkHealth(): Promise<boolean> {
  try {
    const response = await fetch(`${API_URL}/api/v1/health`, {
      cache: "no-store",
    });
    if (!response.ok) {
      return false;
    }
    const body = await response.json();
    return body?.status === "ok";
  } catch {
    return false;
  }
}

export async function listDocuments(): Promise<DocumentListResponse> {
  const response = await fetch(`${API_URL}/api/v1/documents`, {
    cache: "no-store",
  });
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return response.json();
}

export async function uploadDocument(file: File): Promise<UploadResponse> {
  const form = new FormData();
  form.append("file", file);

  const response = await fetch(`${API_URL}/api/v1/documents`, {
    method: "POST",
    body: form,
  });
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return response.json();
}

export async function getDocument(id: string): Promise<DocumentItem> {
  const response = await fetch(`${API_URL}/api/v1/documents/${id}`, {
    cache: "no-store",
  });
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return response.json();
}

export async function getDocumentText(id: string): Promise<DocumentText> {
  const response = await fetch(`${API_URL}/api/v1/documents/${id}/text`, {
    cache: "no-store",
  });
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return response.json();
}

export async function getDocumentExtractions(
  id: string,
): Promise<DocumentExtractions> {
  const response = await fetch(`${API_URL}/api/v1/documents/${id}/extractions`, {
    cache: "no-store",
  });
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return response.json();
}

export async function reprocessDocument(id: string): Promise<{
  id: string;
  status: DocumentStatus;
  error_message: string | null;
}> {
  const response = await fetch(`${API_URL}/api/v1/documents/${id}/process`, {
    method: "POST",
  });
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return response.json();
}

export interface SearchResultItem {
  document_id: string;
  filename: string;
  page_number: number | null;
  chunk_index: number;
  content: string;
  similarity: number | null;
  keyword_score: number;
  score: number;
}

export interface SearchResponse {
  query: string;
  results: SearchResultItem[];
  total: number;
  semantic_used: boolean;
}

export interface ChatSource {
  document_id: string;
  filename: string;
  page_number: number | null;
  excerpt: string;
  similarity: number | null;
}

export interface ChatResponse {
  question: string;
  answer: string;
  sources: ChatSource[];
}

export async function searchDocuments(
  query: string,
  documentIds?: string[],
): Promise<SearchResponse> {
  const body: Record<string, unknown> = { query };
  if (documentIds && documentIds.length > 0) {
    body.document_ids = documentIds;
  }

  const response = await fetch(`${API_URL}/api/v1/search`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return response.json();
}

export async function askDocuments(
  question: string,
  documentIds?: string[],
): Promise<ChatResponse> {
  const body: Record<string, unknown> = { question };
  if (documentIds && documentIds.length > 0) {
    body.document_ids = documentIds;
  }

  const response = await fetch(`${API_URL}/api/v1/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return response.json();
}
