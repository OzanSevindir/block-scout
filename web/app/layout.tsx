import type { Metadata, Viewport } from "next";
import { DM_Mono, Funnel_Display, Funnel_Sans } from "next/font/google";
import { MAIN_ID, SiteFooter, SiteHeader, SkipLink } from "@/components/core/site-header";
import "./globals.css";

// The three faces (DESIGN.md, Typography). Self-hosted by next/font.
const funnelDisplay = Funnel_Display({ subsets: ["latin"], variable: "--font-funnel-display" });
const funnelSans = Funnel_Sans({ subsets: ["latin"], variable: "--font-funnel-sans" });
const dmMono = DM_Mono({ subsets: ["latin"], weight: ["400", "500"], variable: "--font-dm-mono" });

export const metadata: Metadata = {
  title: "Block Scout",
  description: "Local market reports for independent shop owners.",
  // what kind of page this is, for the layout checker the finish gate runs
  other: { "page-type": "software", "site-kind": "software" },
};

// Before the first paint. html.js: "Show more" may hide cards only when script can show them again.
// html.chat-first: this browser session has not seen the chat answer arrive yet, so the stylesheet plays it once
// (components/core/chat-arrival.tsx notes that it has, under the same key).
const HEAD_SCRIPT =
  "var d=document.documentElement;d.classList.add('js');try{if(!sessionStorage.getItem('bs-chat-seen'))d.classList.add('chat-first')}catch(e){}";

export const viewport: Viewport = {
  themeColor: "#ffffff", // the page token (--page): a meta tag cannot read a CSS variable; tests/test_web_tokens.py keeps the two equal
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="en"
      suppressHydrationWarning
      data-type="software"
      className={`${funnelDisplay.variable} ${funnelSans.variable} ${dmMono.variable} h-full antialiased`}
    >
      <head>
        <script dangerouslySetInnerHTML={{ __html: HEAD_SCRIPT }} />
      </head>
      <body className="flex min-h-full flex-col">
        {/* The site's one main landmark. Next keeps the page you came from in the document, hidden, so a main
            drawn by a page would be there twice and "Skip to the page" could land on the hidden one. */}
        <SkipLink />
        <SiteHeader />
        <main id={MAIN_ID} tabIndex={-1} className="flex flex-1 flex-col focus:outline-none">
          {children}
        </main>
        <SiteFooter />
      </body>
    </html>
  );
}
