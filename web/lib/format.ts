// How the screens print what the report holds. Formatting only: no number is made here.

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

/** "2025-11" -> "Nov 2025" */
export function monthLabel(month: string): string {
  const [year, m] = month.split("-");
  return `${MONTHS[Number(m) - 1] ?? m} ${year}`;
}

/** "2026-12-13" -> "Dec 13, 2026" */
export function dayLabel(iso: string | null | undefined): string | null {
  if (!iso) return null;
  const [y, m, d] = iso.split("-").map(Number);
  if (!y || !m || !d) return iso;
  return `${MONTHS[m - 1]} ${d}, ${y}`;
}

export function money(n: number): string {
  return `$${n.toFixed(2)}`;
}

/** Whole dollars with thousands separators: 14774.76 -> "$14,775" */
export function dollars(n: number): string {
  return `$${Math.round(n).toLocaleString("en-US")}`;
}

export function count(n: number): string {
  return n.toLocaleString("en-US");
}

export function sentenceCase(s: string): string {
  return s.charAt(0).toUpperCase() + s.slice(1);
}

/** One decimal, for stars and rates: 4.5, 8.3 */
export function oneDecimal(n: number): string {
  return n.toFixed(1);
}

/** "1 shop", "6 shops": the count and the word that goes with it. */
export function plural(n: number, one: string, many: string = `${one}s`): string {
  return `${count(n)} ${n === 1 ? one : many}`;
}

/** A neighborhood's name as a sentence uses it: "the University District", but "Ballard" and "Capitol Hill". */
export function placeName(area: string): string {
  return /\bdistrict$/i.test(area.trim()) && !/^the\s/i.test(area.trim()) ? `the ${area.trim()}` : area.trim();
}

export function cx(...parts: (string | false | null | undefined)[]): string {
  return parts.filter(Boolean).join(" ");
}
