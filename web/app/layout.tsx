import type { Metadata, Viewport } from "next";
import { Funnel_Display, Funnel_Sans } from "next/font/google";
import { MAIN_ID, SiteFooter, SiteHeader, SkipLink } from "@/components/core/site-header";
import { SITE_NAME, SITE_PITCH, SITE_URL } from "@/lib/site";
import "./globals.css";

// The two faces (DESIGN.md, Typography): Funnel Display for headings, Funnel Sans for everything else, figures
// included. Self-hosted by next/font.
const funnelDisplay = Funnel_Display({ subsets: ["latin"], variable: "--font-funnel-display" });
const funnelSans = Funnel_Sans({ subsets: ["latin"], variable: "--font-funnel-sans" });

export const metadata: Metadata = {
  title: "Block Scout",
  description: "Local market reports for independent shop owners.",
  // A shared link shows the hero image: app/opengraph-image.png (made by tools/make_hero.py, the same file as
  // docs/brand/hero.png) with its alt text beside it. metadataBase makes its address whole.
  metadataBase: new URL(SITE_URL),
  openGraph: { type: "website", siteName: SITE_NAME, title: SITE_NAME, description: SITE_PITCH, url: SITE_URL },
  twitter: { card: "summary_large_image", title: SITE_NAME, description: SITE_PITCH },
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
      className={`${funnelDisplay.variable} ${funnelSans.variable} h-full antialiased`}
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
