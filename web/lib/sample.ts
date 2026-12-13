// The shipped sample report and the pieces the design-direction page shows.
// Everything here is read from the report: no number, name or quote is written in the UI.
import raw from "@/public/samples/bubble-tea-university-district.report.json";
import type { Caption, Excerpt, PriceTip, Reason, ReportView, Rival, RivalGroup } from "@/lib/report";

export const report = raw as unknown as ReportView;

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

/** "2025-11" -> "Nov 2025" */
export function monthLabel(month: string): string {
  const [year, m] = month.split("-");
  return `${MONTHS[Number(m) - 1] ?? m} ${year}`;
}

export function money(n: number): string {
  return `$${n.toFixed(2)}`;
}

export function count(n: number): string {
  return n.toLocaleString("en-US");
}

export function sentenceCase(s: string): string {
  return s.charAt(0).toUpperCase() + s.slice(1);
}

export type PriceRow = { name: string; price: number; ours: boolean; fromDeliveryApp: boolean };

export type DirectionContent = {
  question: string;
  verdictSentence: string;
  confidenceWords: string;
  confidenceReason: string;
  reason: Reason;
  rival: Rival;
  rivalGroup: RivalGroup | undefined;
  quote: Excerpt;
  price: PriceTip;
  priceRows: PriceRow[];
  priceMax: number;
  caption: Caption;
  disclaimer: string;
};

export function pickContent(r: ReportView = report): DirectionContent {
  const rival = r.rivals.find((x) => x.id === "boba-up") ?? r.rivals[0];
  const price = r.price_tip as PriceTip;
  const quote = r.recipe[1].proof.excerpts[0] ?? rival.excerpts[0];
  const priceRows: PriceRow[] = [
    ...price.rival_prices.map((p) => ({
      name: p.name,
      price: p.price,
      ours: false,
      fromDeliveryApp: p.from_delivery_app,
    })),
    { name: "Your shop", price: price.our_price, ours: true, fromDeliveryApp: false },
  ].sort((a, b) => a.price - b.price);
  return {
    question: r.question,
    verdictSentence: r.verdict_sentence,
    confidenceWords: r.confidence_words,
    confidenceReason: r.confidence_reason,
    reason: r.reasons[1],
    rival,
    rivalGroup: r.rival_groups.find((g) => g.group === rival.group),
    quote: quote as Excerpt,
    price,
    priceRows,
    priceMax: Math.max(...priceRows.map((p) => p.price)),
    caption: r.this_week.captions[0],
    disclaimer: r.proof.disclaimer,
  };
}
