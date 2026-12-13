import Link from "next/link";

// No report screens yet (R2 is the design direction). This page only points at the comparison.
export default function Home() {
  return (
    <main className="mx-auto w-full max-w-[640px] px-6 py-16">
      <h1 className="text-2xl font-semibold tracking-tight">Block Scout</h1>
      <p className="mt-2 text-neutral-600">
        Local market reports for independent shop owners. The report screens are not built yet.
      </p>
      <p className="mt-6">
        <Link className="font-medium underline underline-offset-4" href="/design-directions">
          Compare the two design directions
        </Link>
      </p>
    </main>
  );
}
