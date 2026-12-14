"use client";

// When a screen breaks in the browser (the map, the re-ranking, the money check), the page says so in the
// report's own words and offers the way out, instead of the framework's bare error page.
import Link from "next/link";
import { useEffect } from "react";
import { ErrorState } from "@/components/core/states";

export default function Error({ error, reset }: { error: Error & { digest?: string }; reset: () => void }) {
  useEffect(() => {
    console.error(error);
  }, [error]);
  return (
    <main id="main" className="flex-1 py-16">
      <div className="wrap max-w-prose">
        <h1 className="text-h1">This screen stopped working</h1>
        <ErrorState title="Something on this screen failed to load." onRetry={reset} className="mt-6">
          The report itself is safe. Try again, or go back to the home page.
        </ErrorState>
        <p className="mt-6">
          <Link href="/" className="link inline-flex min-h-11 items-center font-medium">
            Go to the home page
          </Link>
        </p>
      </div>
    </main>
  );
}
