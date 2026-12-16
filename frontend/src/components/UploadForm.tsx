"use client";

import { useRef, useState } from "react";
import { MAX_UPLOAD_MB, uploadDocument } from "@/lib/api";

interface UploadFormProps {
  onUploaded: () => void;
}

export default function UploadForm({ onUploaded }: UploadFormProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [isUploading, setIsUploading] = useState(false);
  const [message, setMessage] = useState<{
    type: "error" | "success";
    text: string;
  } | null>(null);

  function chooseFile(file: File | null) {
    setMessage(null);

    if (!file) {
      setSelectedFile(null);
      return;
    }

    if (
      file.type !== "application/pdf" &&
      !file.name.toLowerCase().endsWith(".pdf")
    ) {
      setSelectedFile(null);
      setMessage({ type: "error", text: "Only PDF files are allowed." });
      return;
    }

    if (file.size > MAX_UPLOAD_MB * 1024 * 1024) {
      setSelectedFile(null);
      setMessage({
        type: "error",
        text: `The file is larger than the ${MAX_UPLOAD_MB} MB limit.`,
      });
      return;
    }

    setSelectedFile(file);
  }

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();

    if (!selectedFile) {
      setMessage({ type: "error", text: "Choose a PDF file first." });
      return;
    }

    setIsUploading(true);
    setMessage(null);

    try {
      const result = await uploadDocument(selectedFile);
      setMessage({
        type: "success",
        text: `Uploaded "${result.filename}".`,
      });
      setSelectedFile(null);
      if (inputRef.current) {
        inputRef.current.value = "";
      }
      onUploaded();
    } catch (error) {
      setMessage({
        type: "error",
        text: error instanceof Error ? error.message : "Upload failed.",
      });
    } finally {
      setIsUploading(false);
    }
  }

  return (
    <form
      onSubmit={handleSubmit}
      className="rounded-xl border border-zinc-200 bg-white p-6 shadow-sm dark:border-zinc-800 dark:bg-zinc-900"
    >
      <h2 className="text-lg font-semibold">Upload a PDF</h2>
      <p className="mt-1 text-sm text-zinc-500 dark:text-zinc-400">
        Allowed file type: PDF. Maximum size: {MAX_UPLOAD_MB} MB.
      </p>

      <div className="mt-4 flex flex-col gap-3 sm:flex-row sm:items-center">
        <input
          ref={inputRef}
          id="pdf-file"
          type="file"
          accept="application/pdf,.pdf"
          onChange={(event) => chooseFile(event.target.files?.[0] ?? null)}
          className="block w-full text-sm text-zinc-600 file:mr-4 file:rounded-lg file:border-0 file:bg-zinc-900 file:px-4 file:py-2 file:text-sm file:font-medium file:text-white hover:file:bg-zinc-700 dark:text-zinc-300 dark:file:bg-zinc-100 dark:file:text-zinc-900"
        />
        <button
          type="submit"
          disabled={isUploading || !selectedFile}
          className="inline-flex items-center justify-center rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {isUploading ? "Uploading..." : "Upload"}
        </button>
      </div>

      {message && (
        <p
          role="status"
          className={`mt-3 text-sm ${
            message.type === "error"
              ? "text-red-600 dark:text-red-400"
              : "text-green-700 dark:text-green-400"
          }`}
        >
          {message.text}
        </p>
      )}
    </form>
  );
}
