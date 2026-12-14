import type { Metadata, Viewport } from "next";
import { DM_Mono, Funnel_Display, Funnel_Sans } from "next/font/google";
import "./globals.css";

// The survey sheet's three faces (DESIGN.md, Typography). Self-hosted by next/font.
const funnelDisplay = Funnel_Display({ subsets: ["latin"], variable: "--font-funnel-display" });
const funnelSans = Funnel_Sans({ subsets: ["latin"], variable: "--font-funnel-sans" });
const dmMono = DM_Mono({ subsets: ["latin"], weight: ["400", "500"], variable: "--font-dm-mono" });

export const metadata: Metadata = {
  title: "Block Scout",
  description: "Local market reports for independent shop owners.",
  // what kind of page this is, for the layout checker the finish gate runs
  other: { "page-type": "software", "site-kind": "software" },
};

export const viewport: Viewport = {
  themeColor: "#f3f0e8",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="en"
      data-type="software"
      className={`${funnelDisplay.variable} ${funnelSans.variable} ${dmMono.variable} h-full antialiased`}
    >
      <body className="flex min-h-full flex-col">{children}</body>
    </html>
  );
}
