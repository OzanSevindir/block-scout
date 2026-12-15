"use client";

// The last line of defence: an error in the root layout itself. It has to bring its own <html> and <body>,
// and it keeps to the paper, ink and type of the rest of the product.
import Link from "next/link";
import "./globals.css";

export default function GlobalError({ reset }: { error: Error & { digest?: string }; reset: () => void }) {
  return (
    <html lang="en">
      <body className="bg-page text-strong">
        <main className="wrap max-w-prose py-16">
          <h1 className="font-display text-h1">Block Scout stopped working</h1>
          <p className="mt-4 text-lead">Something failed before the page could load. The report itself is safe.</p>
          <p className="mt-6 flex flex-wrap gap-x-6 gap-y-2">
            <button type="button" onClick={reset} className="inline-flex min-h-11 cursor-pointer items-center rounded-control border border-border-strong bg-page px-4 font-medium">
              Try again
            </button>
            <Link href="/" className="link inline-flex min-h-11 items-center font-medium">
              Go to the home page
            </Link>
          </p>
        </main>
      </body>
    </html>
  );
}
