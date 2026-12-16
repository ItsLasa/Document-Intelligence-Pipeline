import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import Link from "next/link";
import "./globals.css";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "Document Intelligence Pipeline",
  description:
    "Upload documents, extract their contents, search them, and ask questions.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="en"
      className={`${geistSans.variable} ${geistMono.variable} h-full antialiased`}
    >
      <body className="flex min-h-full flex-col bg-zinc-50 font-sans text-zinc-900 dark:bg-zinc-950 dark:text-zinc-100">
        <header className="border-b border-zinc-200 bg-white dark:border-zinc-800 dark:bg-zinc-900">
          <nav className="mx-auto flex w-full max-w-4xl items-center justify-between gap-4 px-4 py-4 sm:px-6">
            <Link href="/" className="font-semibold tracking-tight">
              Document Intelligence
            </Link>
            <div className="flex items-center gap-4 text-sm">
              <Link
                href="/"
                className="text-zinc-600 transition-colors hover:text-blue-600 dark:text-zinc-300"
              >
                Upload
              </Link>
              <Link
                href="/documents"
                className="text-zinc-600 transition-colors hover:text-blue-600 dark:text-zinc-300"
              >
                Documents
              </Link>
              <Link
                href="/search"
                className="text-zinc-600 transition-colors hover:text-blue-600 dark:text-zinc-300"
              >
                Search
              </Link>
              <Link
                href="/chat"
                className="text-zinc-600 transition-colors hover:text-blue-600 dark:text-zinc-300"
              >
                Chat
              </Link>
            </div>
          </nav>
        </header>
        <main className="mx-auto w-full max-w-4xl flex-1 px-4 py-8 sm:px-6">
          {children}
        </main>
      </body>
    </html>
  );
}
