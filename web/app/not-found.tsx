import Link from "next/link";
import { AppShell, Band } from "@/components/core/app-shell";
import { buttonPrimary, EmptyState } from "@/components/core/states";

export default function NotFound() {
  return (
    <AppShell screens={[{ id: "how", label: "How it works", href: "/how-it-works" }]} navLabel="Block Scout">
      <Band>
      <div className="mx-auto w-full max-w-prose py-10">
        <h1 className="text-h1 sm:text-display">There is no page here</h1>
        <EmptyState title="For now there is the sample report" className="mt-6">
          If you were looking for a report or a comparison for another idea or neighborhood, it needs a live run. Live reports open in a later release.
        </EmptyState>
        <p className="mt-6">
          <Link href="/" className={buttonPrimary}>
            Go to the home page and the sample
          </Link>
        </p>
      </div>
      </Band>
    </AppShell>
  );
}
