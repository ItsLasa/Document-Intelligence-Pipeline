import Link from "next/link";
import type { DocumentItem } from "@/lib/api";

export const statusStyles: Record<DocumentItem["status"], string> = {
  uploaded: "bg-blue-50 text-blue-700 dark:bg-blue-950 dark:text-blue-300",
  processing:
    "bg-amber-50 text-amber-700 dark:bg-amber-950 dark:text-amber-300",
  completed:
    "bg-green-50 text-green-700 dark:bg-green-950 dark:text-green-300",
  failed: "bg-red-50 text-red-700 dark:bg-red-950 dark:text-red-300",
};

export function formatSize(bytes: number): string {
  if (bytes < 1024) {
    return `${bytes} B`;
  }
  if (bytes < 1024 * 1024) {
    return `${(bytes / 1024).toFixed(1)} KB`;
  }
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export default function DocumentCard({
  document,
}: {
  document: DocumentItem;
}) {
  return (
    <li className="flex flex-col gap-2 rounded-xl border border-zinc-200 bg-white p-4 shadow-sm sm:flex-row sm:items-center sm:justify-between dark:border-zinc-800 dark:bg-zinc-900">
      <div className="min-w-0">
        <Link
          href={`/documents/${document.id}`}
          className="block truncate font-medium hover:text-blue-600 hover:underline dark:hover:text-blue-400"
        >
          {document.filename}
        </Link>
        <p className="mt-1 text-xs text-zinc-500 dark:text-zinc-400">
          {formatSize(document.file_size)} ·{" "}
          {new Date(document.created_at).toLocaleString()}
        </p>
      </div>
      <div className="flex items-center gap-3">
        <span
          className={`w-fit rounded-full px-3 py-1 text-xs font-medium capitalize ${statusStyles[document.status]}`}
        >
          {document.status}
        </span>
        <Link
          href={`/documents/${document.id}`}
          className="text-sm font-medium text-blue-600 hover:underline dark:text-blue-400"
        >
          View
        </Link>
      </div>
    </li>
  );
}
