"use client";

import Link from "next/link";
import { useEffect, useState, type FormEvent } from "react";
import {
  askDocuments,
  listDocuments,
  type ChatResponse,
  type DocumentItem,
} from "@/lib/api";

export default function ChatPage() {
  const [question, setQuestion] = useState("");
  const [history, setHistory] = useState<ChatResponse[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [documents, setDocuments] = useState<DocumentItem[]>([]);

  useEffect(() => {
    listDocuments()
      .then((data) => {
        setDocuments(data.documents.filter((d) => d.status === "completed"));
      })
      .catch(() => {
        setDocuments([]);
      });
  }, []);

  const mentionMatch = question.match(/(?:^|\s)@([^\s@]*)$/);
  const mentionQuery = mentionMatch ? mentionMatch[1].toLowerCase() : null;
  const suggestions =
    mentionQuery !== null
      ? documents
          .filter((d) => d.filename.toLowerCase().includes(mentionQuery))
          .slice(0, 6)
      : [];

  function addMention(filename: string) {
    setQuestion((current) => `${current.replace(/@[^\s@]*$/, "")}@${filename} `);
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const cleanQuestion = question.trim();
    if (!cleanQuestion) {
      setError("Type a question first.");
      return;
    }

    setLoading(true);
    setError(null);

    try {
      const data = await askDocuments(cleanQuestion);
      setHistory((current) => [...current, data]);
      setQuestion("");
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not get an answer.",
      );
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">
          Ask your documents
        </h1>
        <p className="mt-1 text-zinc-600 dark:text-zinc-400">
          Answers use only the uploaded documents. Each answer shows its
          source. Type @ to tag a file name and ask about that file only.
        </p>
      </div>

      <form onSubmit={handleSubmit} className="flex flex-col gap-3 sm:flex-row">
        <div className="relative flex-1">
          <input
            type="text"
            value={question}
            onChange={(event) => setQuestion(event.target.value)}
            placeholder="For example: @report.pdf what is the closing balance?"
            className="w-full rounded-lg border border-zinc-300 bg-white px-4 py-2.5 text-sm outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20 dark:border-zinc-700 dark:bg-zinc-900"
          />
          {suggestions.length > 0 && (
            <ul className="absolute z-10 mt-1 w-full overflow-hidden rounded-lg border border-zinc-200 bg-white shadow-lg dark:border-zinc-700 dark:bg-zinc-900">
              {suggestions.map((doc) => (
                <li key={doc.id}>
                  <button
                    type="button"
                    onClick={() => addMention(doc.filename)}
                    className="w-full px-4 py-2 text-left text-sm hover:bg-zinc-100 dark:hover:bg-zinc-800"
                  >
                    {doc.filename}
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
        <button
          type="submit"
          disabled={loading}
          className="rounded-lg bg-blue-600 px-5 py-2.5 text-sm font-medium text-white transition-colors hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {loading ? "Thinking..." : "Ask"}
        </button>
      </form>

      {error && (
        <p className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700 dark:border-red-900 dark:bg-red-950 dark:text-red-300">
          {error}
        </p>
      )}

      {history.length === 0 && !loading ? (
        <p className="rounded-xl border border-dashed border-zinc-300 p-8 text-center text-sm text-zinc-500 dark:border-zinc-700 dark:text-zinc-400">
          No questions yet. Ask a question about your uploaded PDFs.
        </p>
      ) : (
        <div className="space-y-4">
          {history.map((item, index) => (
            <article
              key={`${index}-${item.question}`}
              className="rounded-xl border border-zinc-200 bg-white p-5 shadow-sm dark:border-zinc-800 dark:bg-zinc-900"
            >
              <p className="text-sm font-semibold">{item.question}</p>
              <p className="mt-2 whitespace-pre-wrap text-sm leading-6 text-zinc-700 dark:text-zinc-300">
                {item.answer}
              </p>

              {item.sources.length > 0 && (
                <div className="mt-4 border-t border-zinc-200 pt-3 dark:border-zinc-800">
                  <p className="text-xs font-semibold uppercase tracking-wide text-zinc-500 dark:text-zinc-400">
                    Sources
                  </p>
                  <ul className="mt-2 space-y-3">
                    {item.sources.map((source, sourceIndex) => (
                      <li key={`${sourceIndex}-${source.document_id}`} className="text-sm">
                        <Link
                          href={`/documents/${source.document_id}`}
                          className="font-medium text-blue-600 hover:underline dark:text-blue-400"
                        >
                          {source.filename}
                        </Link>
                        <span className="text-zinc-500 dark:text-zinc-400">
                          {source.page_number
                            ? ` — page ${source.page_number}`
                            : ""}
                        </span>
                        <p className="mt-1 text-xs leading-5 text-zinc-600 dark:text-zinc-400">
                          {source.excerpt}
                        </p>
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </article>
          ))}
        </div>
      )}
    </div>
  );
}
