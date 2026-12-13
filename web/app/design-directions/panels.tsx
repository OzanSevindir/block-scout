// The two direction panels: a short header (name, palette, type) and the same six cards.
import { DirectionA } from "@/components/directions/direction-a";
import { DirectionB } from "@/components/directions/direction-b";
import { pickContent } from "@/lib/sample";
import { fontsA, fontsB } from "./fonts";
import "./directions.css";

const content = pickContent();

function Swatches({ colors }: { colors: { name: string; hex: string }[] }) {
  return (
    <ul className="flex flex-wrap gap-x-4 gap-y-2 text-sm">
      {colors.map((c) => (
        <li key={c.name} className="flex items-center gap-2">
          <span
            aria-hidden="true"
            className="size-5 rounded-full border border-black/15"
            style={{ background: c.hex }}
          />
          <span>
            {c.name} <span className="text-muted-foreground">{c.hex}</span>
          </span>
        </li>
      ))}
    </ul>
  );
}

export function PanelA() {
  return (
    <section aria-labelledby="dir-a-title" className={`dir-a ${fontsA} rounded-3xl p-4 sm:p-6`}>
      <header className="px-2 pt-2 pb-6">
        <h2 id="dir-a-title" className="d-display text-3xl font-semibold">
          A. Corner advisor
        </h2>
        <p className="mt-2 max-w-[52ch] text-muted-foreground">
          Warm and rounded, with orange for emphasis and blue for actions. Generated with ui-ux-pro-max.
        </p>
        <p className="mt-4">
          <span className="d-display text-xl font-semibold">Outfit</span>{" "}
          <span className="text-muted-foreground">for headings,</span> <span className="text-xl">Work Sans</span>{" "}
          <span className="text-muted-foreground">for reading</span>
        </p>
        <div className="mt-4">
          <Swatches
            colors={[
              { name: "Ground", hex: "#FFF7ED" },
              { name: "Card", hex: "#FFFFFF" },
              { name: "Ink", hex: "#0F172A" },
              { name: "Primary", hex: "#EA580C" },
              { name: "Action", hex: "#2563EB" },
            ]}
          />
        </div>
      </header>
      <DirectionA content={content} />
    </section>
  );
}

export function PanelB() {
  return (
    <section aria-labelledby="dir-b-title" className={`dir-b ${fontsB} rounded-3xl p-4 sm:p-6`}>
      <header className="px-2 pt-2 pb-6">
        <h2 id="dir-b-title" className="d-display text-3xl font-normal tracking-[-0.03em]">
          B. Survey sheet
        </h2>
        <p className="mt-2 max-w-[52ch]">
          Cool and flat, with black ink and one cobalt accent. Dealt by the taste-skill.
        </p>
        <p className="mt-4">
          <span className="d-display text-xl tracking-[-0.03em]">Funnel Display</span>{" "}
          <span className="text-muted-foreground">for headings,</span>{" "}
          <span className="text-xl">Funnel Sans</span>{" "}
          <span className="text-muted-foreground">for reading,</span>{" "}
          <span className="d-mono text-lg">DM Mono</span> <span className="text-muted-foreground">for figures</span>
        </p>
        <div className="mt-4">
          <Swatches
            colors={[
              { name: "Ground", hex: "#EEF0F3" },
              { name: "Card", hex: "#E2E5EA" },
              { name: "Ink", hex: "#0B0C0E" },
              { name: "Muted", hex: "#5D6470" },
              { name: "Accent", hex: "#1F2DE6" },
            ]}
          />
        </div>
      </header>
      <DirectionB content={content} />
    </section>
  );
}

export function Footnote() {
  return (
    <p className="mt-8 max-w-[75ch] text-sm text-neutral-600">
      Sample content from the shipped report (bubble tea in the University District, snapshot 2026-12-12).{" "}
      {content.disclaimer}
    </p>
  );
}
