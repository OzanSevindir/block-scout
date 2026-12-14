// The shipped samples. Everything a screen shows is read from these: no number, name or quote is written in the UI.
import rawReport from "@/public/samples/bubble-tea-university-district.report.json";
import rawWhere from "@/public/samples/bubble-tea.where.json";
import type { ReportView } from "@/lib/report";
import type { WhereView } from "@/lib/where";

export const report = rawReport as unknown as ReportView;
export const where = rawWhere as unknown as WhereView;

export { count, money, monthLabel, sentenceCase } from "@/lib/format";
