import Link from "next/link";
import { buttonPrimary } from "@/components/core/states";

// The report screens are built in the next step (R4). Until then this page points at the design system.
export default function Home() {
  return (
    <main className="mx-auto w-full max-w-[640px] px-4 py-16 sm:px-6">
      <h1 className="text-h1 sm:text-display">Block Scout</h1>
      <p className="mt-4 text-lead text-ink-muted">
        Local market reports for independent shop owners. The report screens are not built yet.
      </p>
      <p className="mt-8">
        <Link className={buttonPrimary} href="/design-system">
          See the design system
        </Link>
      </p>
    </main>
  );
}
