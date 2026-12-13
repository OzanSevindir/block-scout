import type { Metadata } from "next";
import Link from "next/link";
import { Footnote, PanelB } from "../panels";

export const metadata: Metadata = { title: "Direction B, Survey sheet: Block Scout" };

export default function DirectionBOnly() {
  return (
    <main className="mx-auto w-full max-w-[760px] px-3 py-6 sm:px-6">
      <p className="mb-4 px-2 text-sm font-medium">
        <Link className="underline underline-offset-4" href="/design-directions">
          Both directions
        </Link>
      </p>
      <PanelB />
      <Footnote />
    </main>
  );
}
