import type { Metadata } from "next";
import Link from "next/link";
import { Footnote, PanelA, PanelB } from "./panels";

export const metadata: Metadata = {
  title: "Design directions: Block Scout",
  description: "The same six pieces of the sample report in two candidate design directions.",
};

export default function DesignDirections() {
  return (
    <main className="mx-auto w-full max-w-[1480px] px-4 py-8 sm:px-6 lg:py-10">
      <header className="mb-6 flex flex-wrap items-end justify-between gap-4 px-2">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Design directions</h1>
          <p className="mt-1 max-w-[70ch] text-neutral-600">
            The same six pieces of the sample report, in two directions: the verdict, one reason, one
            rival, a review excerpt, the price bars and a caption.
          </p>
        </div>
        <nav aria-label="Single direction" className="flex gap-4 text-sm font-medium">
          <Link className="underline underline-offset-4" href="/design-directions/a">
            A on its own
          </Link>
          <Link className="underline underline-offset-4" href="/design-directions/b">
            B on its own
          </Link>
        </nav>
      </header>
      <div className="grid items-start gap-6 lg:grid-cols-2">
        <PanelA />
        <PanelB />
      </div>
      <Footnote />
    </main>
  );
}
