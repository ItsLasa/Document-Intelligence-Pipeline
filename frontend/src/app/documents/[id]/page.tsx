"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { Suspense, useCallback, useEffect, useState } from "react";
import { formatSize, statusStyles } from "@/components/DocumentCard";
import {
  getDocument,
  getDocumentExtractions,
  getDocumentText,
  reprocessDocument,
  type DocumentItem,
  type DocumentText,
  type ExtractedField,
} from "@/lib/api";

interface DocumentView {
  document: DocumentItem;
  text: DocumentText | null;
  fields: ExtractedField[];
  error: string | null;
}

async function fetchDocumentView(documentId: string): Promise<DocumentView> {
  const data = await getDocument(documentId);
  if (data.status !== "completed") {
    return { document: data, text: null, fields: [], error: null };
  }

  try {
    const [textData, extractionData] = await Promise.all([
      getDocumentText(documentId),
      getDocumentExtractions(documentId),
    ]);
    return {
      document: data,
      text: textData,
      fields: extractionData.fields,
      error: null,
    };
  } catch (err) {
    return {
      document: data,
      text: null,
      fields: [],
      error:
        err instanceof Error ? err.message : "Could not load extracted data.",
    };
  }
}

export default function DocumentDetailPage() {
  return (
    <Suspense
      fallback={
        <p className="text-sm text-zinc-500 dark:text-zinc-400">
          Loading document...
        </p>
      }
    >
      <DocumentDetail />
    </Suspense>
  );
}

function DocumentDetail() {
  const params = useParams<{ id: string }>();
  const documentId = params.id;

  const [document, setDocument] = useState<DocumentItem | null>(null);
  const [text, setText] = useState<DocumentText | null>(null);
  const [fields, setFields] = useState<ExtractedField[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [isReprocessing, setIsReprocessing] = useState(false);

  const applyView = useCallback((view: DocumentView) => {
    setDocument(view.document);
    setText(view.text);
    setFields(view.fields);
    setError(view.error);
  }, []);

  const loadDocument = useCallback(async () => {
    if (!documentId) {
      return;
    }

    try {
      const view = await fetchDocumentView(documentId);
      applyView(view);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not load the document.",
      );
    } finally {
      setLoading(false);
    }
  }, [documentId, applyView]);

  useEffect(() => {
    if (!documentId) {
      return;
    }
    let cancelled = false;
    fetchDocumentView(documentId)
      .then((view) => {
        if (!cancelled) {
          applyView(view);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setError(
            err instanceof Error
              ? err.message
              : "Could not load the document.",
          );
        }
      })
      .finally(() => {
        if (!cancelled) {
          setLoading(false);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [documentId, applyView]);

  // Poll while the backend is still processing the document.
  useEffect(() => {
    if (!document) {
      return;
    }
    if (document.status !== "uploaded" && document.status !== "processing") {
      return;
    }

    const timer = setInterval(loadDocument, 2000);
    return () => clearInterval(timer);
  }, [document, loadDocument]);

  async function handleReprocess() {
    if (!documentId) {
      return;
    }

    setIsReprocessing(true);
    setActionError(null);

    try {
      const result = await reprocessDocument(documentId);
      setText(null);
      setFields([]);
      setDocument((current) =>
        current
          ? {
              ...current,
              status: result.status,
              error_message: null,
            }
          : current,
      );
    } catch (err) {
      setActionError(
        err instanceof Error ? err.message : "Could not start processing.",
      );
    } finally {
      setIsReprocessing(false);
    }
  }

  const hasText =
    text !== null && text.pages.some((page) => page.text.trim() !== "");
  const canReprocess =
    document !== null &&
    (document.status === "completed" || document.status === "failed");

  return (
    <div className="space-y-6">
      <Link
        href="/documents"
        className="text-sm font-medium text-blue-600 hover:underline dark:text-blue-400"
      >
        ← Back to documents
      </Link>

      {loading ? (
        <p className="text-sm text-zinc-500 dark:text-zinc-400">
          Loading document...
        </p>
      ) : !document ? (
        <p className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700 dark:border-red-900 dark:bg-red-950 dark:text-red-300">
          {error ?? "Document not found."}
        </p>
      ) : (
        <>
          <section className="rounded-xl border border-zinc-200 bg-white p-6 shadow-sm dark:border-zinc-800 dark:bg-zinc-900">
            <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
              <div className="min-w-0">
                <h1 className="break-words text-2xl font-semibold tracking-tight">
                  {document.filename}
                </h1>
                <p className="mt-1 text-sm text-zinc-500 dark:text-zinc-400">
                  {formatSize(document.file_size)} · Uploaded{" "}
                  {new Date(document.created_at).toLocaleString()}
                </p>
              </div>
              <span
                className={`w-fit rounded-full px-3 py-1 text-xs font-medium capitalize ${statusStyles[document.status]}`}
              >
                {document.status}
              </span>
            </div>

            {(document.status === "uploaded" ||
              document.status === "processing") && (
              <p className="mt-4 text-sm text-zinc-500 dark:text-zinc-400">
                Processing: extracting text (with OCR for scanned pages),
                analyzing with AI, and creating search embeddings...
              </p>
            )}

            {document.status === "failed" && (
              <p className="mt-4 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700 dark:border-red-900 dark:bg-red-950 dark:text-red-300">
                {document.error_message ?? "Processing failed."}
              </p>
            )}

            {document.document_type && (
              <p className="mt-4 text-sm">
                <span className="font-medium">Document type:</span>{" "}
                {document.document_type}
              </p>
            )}

            {document.ocr_pages && document.ocr_pages.length > 0 && (
              <p className="mt-4 text-sm">
                <span className="font-medium">OCR used on pages:</span>{" "}
                {document.ocr_pages.join(", ")}
              </p>
            )}

            {document.ocr_failures && document.ocr_failures.length > 0 && (
              <div className="mt-4 rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-800 dark:border-amber-900 dark:bg-amber-950 dark:text-amber-300">
                <p className="font-medium">OCR problems</p>
                <ul className="mt-1 list-disc space-y-1 pl-5">
                  {document.ocr_failures.map((failure, index) => (
                    <li key={`${failure.page_number}-${index}`}>
                      Page {failure.page_number}: {failure.message}
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {document.summary && (
              <div className="mt-4">
                <h2 className="text-sm font-semibold">AI summary</h2>
                <p className="mt-1 whitespace-pre-wrap text-sm text-zinc-700 dark:text-zinc-300">
                  {document.summary}
                </p>
              </div>
            )}

            {document.status === "completed" && !document.summary && (
              <p className="mt-4 text-sm text-zinc-500 dark:text-zinc-400">
                No AI summary yet. Click &quot;Re-run analysis&quot; to analyze
                this document.
              </p>
            )}

            {canReprocess && (
              <div className="mt-4 flex flex-wrap items-center gap-3">
                <button
                  type="button"
                  onClick={handleReprocess}
                  disabled={isReprocessing}
                  className="inline-flex items-center justify-center rounded-lg border border-zinc-300 bg-white px-4 py-2 text-sm font-medium text-zinc-800 transition-colors hover:bg-zinc-100 disabled:cursor-not-allowed disabled:opacity-50 dark:border-zinc-700 dark:bg-zinc-800 dark:text-zinc-100 dark:hover:bg-zinc-700"
                >
                  {isReprocessing ? "Starting..." : "Re-run analysis"}
                </button>
                {actionError && (
                  <p className="text-sm text-red-600 dark:text-red-400">
                    {actionError}
                  </p>
                )}
              </div>
            )}
          </section>

          {document.status === "completed" && fields.length > 0 && (
            <section>
              <h2 className="mb-3 text-lg font-semibold">Extracted fields</h2>
              <div className="overflow-x-auto rounded-xl border border-zinc-200 bg-white shadow-sm dark:border-zinc-800 dark:bg-zinc-900">
                <table className="min-w-full divide-y divide-zinc-200 text-sm dark:divide-zinc-800">
                  <thead className="bg-zinc-50 text-left text-xs uppercase tracking-wide text-zinc-500 dark:bg-zinc-800/60 dark:text-zinc-400">
                    <tr>
                      <th className="px-4 py-3">Field</th>
                      <th className="px-4 py-3">Value</th>
                      <th className="px-4 py-3">Page</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-zinc-200 dark:divide-zinc-800">
                    {fields.map((field, index) => (
                      <tr key={`${field.field_name}-${index}`}>
                        <td className="px-4 py-3 align-top font-medium">
                          {field.field_name.replaceAll("_", " ")}
                        </td>
                        <td className="whitespace-pre-wrap break-words px-4 py-3 align-top">
                          {field.field_value}
                        </td>
                        <td className="px-4 py-3 align-top text-zinc-500 dark:text-zinc-400">
                          {field.source_page ?? "—"}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <p className="mt-2 text-xs text-zinc-500 dark:text-zinc-400">
                AI-extracted values are suggestions. Check them against the
                original document.
              </p>
            </section>
          )}

          {document.status === "completed" && (
            <section>
              <h2 className="mb-3 text-lg font-semibold">
                Extracted text (including OCR)
              </h2>

              {error ? (
                <p className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700 dark:border-red-900 dark:bg-red-950 dark:text-red-300">
                  {error}
                </p>
              ) : !text ? (
                <p className="text-sm text-zinc-500 dark:text-zinc-400">
                  Loading extracted text...
                </p>
              ) : !hasText ? (
                <p className="rounded-xl border border-dashed border-zinc-300 p-8 text-center text-sm text-zinc-500 dark:border-zinc-700 dark:text-zinc-400">
                  No text could be extracted from this PDF. Check the OCR
                  details above.
                </p>
              ) : (
                <div className="space-y-4">
                  {text.pages.map((page) => (
                    <article
                      key={page.page_number}
                      className="rounded-xl border border-zinc-200 bg-white p-5 shadow-sm dark:border-zinc-800 dark:bg-zinc-900"
                    >
                      <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-zinc-500 dark:text-zinc-400">
                        Page {page.page_number}
                      </h3>
                      {page.text.trim() === "" ? (
                        <p className="text-sm italic text-zinc-400">
                          No text was found on this page.
                        </p>
                      ) : (
                        <pre className="whitespace-pre-wrap break-words font-sans text-sm leading-6">
                          {page.text}
                        </pre>
                      )}
                    </article>
                  ))}
                </div>
              )}
            </section>
          )}
        </>
      )}
    </div>
  );
}
