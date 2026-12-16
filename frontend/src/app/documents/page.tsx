"use client";

import { useCallback, useEffect, useState } from "react";
import DocumentCard from "@/components/DocumentCard";
import { listDocuments, type DocumentItem } from "@/lib/api";

export default function DocumentsPage() {
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const refreshDocuments = useCallback(async () => {
    try {
      const data = await listDocuments();
      setDocuments(data.documents);
      setError(null);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not load documents.",
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    listDocuments()
      .then((data) => {
        if (cancelled) {
          return;
        }
        setDocuments(data.documents);
        setError(null);
      })
      .catch((err) => {
        if (cancelled) {
          return;
        }
        setError(
          err instanceof Error ? err.message : "Could not load documents.",
        );
      })
      .finally(() => {
        if (!cancelled) {
          setLoading(false);
        }
      });
    return () => {
      cancelled = true;
    };
  }, []);

  // Refresh the list while any document is still processing.
  useEffect(() => {
    const hasActive = documents.some(
      (document) =>
        document.status === "uploaded" || document.status === "processing",
    );
    if (!hasActive) {
      return;
    }

    const timer = setInterval(refreshDocuments, 2000);
    return () => clearInterval(timer);
  }, [documents, refreshDocuments]);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Documents</h1>
        <p className="mt-1 text-zinc-600 dark:text-zinc-400">
          All uploaded documents and their processing status.
        </p>
      </div>

      {loading ? (
        <p className="text-sm text-zinc-500 dark:text-zinc-400">
          Loading documents...
        </p>
      ) : error ? (
        <p className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700 dark:border-red-900 dark:bg-red-950 dark:text-red-300">
          {error}
        </p>
      ) : documents.length === 0 ? (
        <p className="rounded-xl border border-dashed border-zinc-300 p-8 text-center text-sm text-zinc-500 dark:border-zinc-700 dark:text-zinc-400">
          No documents yet. Upload a PDF from the upload page.
        </p>
      ) : (
        <ul className="space-y-3">
          {documents.map((document) => (
            <DocumentCard key={document.id} document={document} />
          ))}
        </ul>
      )}
    </div>
  );
}
