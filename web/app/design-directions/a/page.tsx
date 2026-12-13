import type { Metadata } from "next";
import Link from "next/link";
import { Footnote, PanelA } from "../panels";

export const metadata: Metadata = { title: "Direction A, Corner advisor: Block Scout" };

export default function DirectionAOnly() {
  return (
    <main className="mx-auto w-full max-w-[760px] px-3 py-6 sm:px-6">
      <p className="mb-4 px-2 text-sm font-medium">
        <Link className="underline underline-offset-4" href="/design-directions">
          Both directions
        </Link>
      </p>
      <PanelA />
      <Footnote />
    </main>
  );
}
