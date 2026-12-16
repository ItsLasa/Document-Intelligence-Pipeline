"use client";

import { useCallback, useEffect, useState } from "react";
import DocumentCard from "@/components/DocumentCard";
import UploadForm from "@/components/UploadForm";
import { checkHealth, listDocuments, type DocumentItem } from "@/lib/api";

export default function Home() {
  const [backendOnline, setBackendOnline] = useState<boolean | null>(null);
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [loadError, setLoadError] = useState<string | null>(null);

  const refreshDocuments = useCallback(async () => {
    try {
      const data = await listDocuments();
      setDocuments(data.documents);
      setLoadError(null);
    } catch (error) {
      setLoadError(
        error instanceof Error ? error.message : "Could not load documents.",
      );
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    checkHealth().then((online) => {
      if (!cancelled) {
        setBackendOnline(online);
      }
    });
    listDocuments()
      .then((data) => {
        if (cancelled) {
          return;
        }
        setDocuments(data.documents);
        setLoadError(null);
      })
      .catch((error) => {
        if (cancelled) {
          return;
        }
        setLoadError(
          error instanceof Error ? error.message : "Could not load documents.",
        );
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
    <div className="space-y-8">
      <section>
        <h1 className="text-3xl font-semibold tracking-tight">
          Document Intelligence Pipeline
        </h1>
        <p className="mt-2 text-zinc-600 dark:text-zinc-400">
          Upload a PDF to extract and view its text.
        </p>
        <p className="mt-3 inline-flex items-center gap-2 text-sm">
          <span
            className={`h-2.5 w-2.5 rounded-full ${
              backendOnline === null
                ? "bg-zinc-400"
                : backendOnline
                  ? "bg-green-500"
                  : "bg-red-500"
            }`}
          />
          {backendOnline === null
            ? "Checking backend..."
            : backendOnline
              ? "Backend is online"
              : "Backend is offline"}
        </p>
      </section>

      <UploadForm onUploaded={refreshDocuments} />

      <section>
        <div className="mb-3 flex items-center justify-between">
          <h2 className="text-lg font-semibold">Uploaded documents</h2>
          <span className="text-sm text-zinc-500 dark:text-zinc-400">
            {documents.length} total
          </span>
        </div>

        {loadError ? (
          <p className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700 dark:border-red-900 dark:bg-red-950 dark:text-red-300">
            {loadError}
          </p>
        ) : documents.length === 0 ? (
          <p className="rounded-xl border border-dashed border-zinc-300 p-8 text-center text-sm text-zinc-500 dark:border-zinc-700 dark:text-zinc-400">
            No documents yet. Upload a PDF to get started.
          </p>
        ) : (
          <ul className="space-y-3">
            {documents.map((document) => (
              <DocumentCard key={document.id} document={document} />
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
