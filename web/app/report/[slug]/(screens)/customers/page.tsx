// Customers: what people love first, in three lines; then what costs stars (Win here leads) beside what
// people wish for; then when they come and who they are.
import type { Metadata } from "next";
import { CustomersScreen } from "@/components/screens/customers";
import { loadReport, screenTitle, slugParams } from "../../frame";

export const generateStaticParams = slugParams;

export async function generateMetadata({ params }: PageProps<"/report/[slug]/customers">): Promise<Metadata> {
  const { report } = await loadReport((await params).slug);
  return { title: screenTitle("Customers", report) };
}

export default async function Customers({ params }: PageProps<"/report/[slug]/customers">) {
  const { report, screens, base } = await loadReport((await params).slug);
  return <CustomersScreen report={report} screens={screens} base={base} />;
}
