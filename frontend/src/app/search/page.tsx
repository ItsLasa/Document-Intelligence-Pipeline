"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";
import {
  searchDocuments,
  type SearchResponse,
} from "@/lib/api";

export default function SearchPage() {
  const [query, setQuery] = useState("");
  const [response, setResponse] = useState<SearchResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [searched, setSearched] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const cleanQuery = query.trim();
    if (!cleanQuery) {
      setError("Type a search phrase first.");
      return;
    }

    setLoading(true);
    setError(null);

    try {
      const data = await searchDocuments(cleanQuery);
      setResponse(data);
      setSearched(true);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not search documents.",
      );
      setResponse(null);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">
          Search documents
        </h1>
        <p className="mt-1 text-zinc-600 dark:text-zinc-400">
          Search by meaning or keywords. Results show the document and page.
        </p>
      </div>

      <form onSubmit={handleSubmit} className="flex flex-col gap-3 sm:flex-row">
        <input
          type="search"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          placeholder="For example: what is the closing balance?"
          className="flex-1 rounded-lg border border-zinc-300 bg-white px-4 py-2.5 text-sm outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20 dark:border-zinc-700 dark:bg-zinc-900"
        />
        <button
          type="submit"
          disabled={loading}
          className="rounded-lg bg-blue-600 px-5 py-2.5 text-sm font-medium text-white transition-colors hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {loading ? "Searching..." : "Search"}
        </button>
      </form>

      {error && (
        <p className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700 dark:border-red-900 dark:bg-red-950 dark:text-red-300">
          {error}
        </p>
      )}

      {response && !response.semantic_used && (
        <p className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-sm text-amber-800 dark:border-amber-900 dark:bg-amber-950 dark:text-amber-300">
          Meaning-based search is not available right now. Results use
          keyword matching only.
        </p>
      )}

      {searched && response && (
        <section className="space-y-3">
          <p className="text-sm text-zinc-500 dark:text-zinc-400">
            {response.total} result{response.total === 1 ? "" : "s"} for{" "}
            &quot;{response.query}&quot;
          </p>

          {response.results.length === 0 ? (
            <p className="rounded-xl border border-dashed border-zinc-300 p-8 text-center text-sm text-zinc-500 dark:border-zinc-700 dark:text-zinc-400">
              No matching passages were found.
            </p>
          ) : (
            <ul className="space-y-3">
              {response.results.map((result) => (
                <li
                  key={`${result.document_id}-${result.chunk_index}`}
                  className="rounded-xl border border-zinc-200 bg-white p-5 shadow-sm dark:border-zinc-800 dark:bg-zinc-900"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <Link
                      href={`/documents/${result.document_id}`}
                      className="font-medium text-blue-600 hover:underline dark:text-blue-400"
                    >
                      {result.filename}
                    </Link>
                    <span className="text-xs text-zinc-500 dark:text-zinc-400">
                      {result.page_number
                        ? `Page ${result.page_number}`
                        : "Page unknown"}
                      {" · "}
                      {result.similarity !== null
                        ? `Meaning match ${result.similarity.toFixed(2)}`
                        : "Keyword match"}
                    </span>
                  </div>
                  <p className="mt-3 whitespace-pre-wrap break-words text-sm leading-6 text-zinc-700 dark:text-zinc-300">
                    {result.content}
                  </p>
                </li>
              ))}
            </ul>
          )}
        </section>
      )}
    </div>
  );
}
