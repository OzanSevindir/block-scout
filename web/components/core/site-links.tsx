"use client";

// The site menu's links. From a laptop up they sit in the header; on a phone they are behind "Menu", so the
// header stays one row above a report's own bar. The current one is cobalt, at medium weight, over a cobalt line
// under its label, and named to a screen reader. The others are in the text colour; a hovered or pressed one
// stands on a subtle pill the size of the link itself, so the label keeps its place.
import { useEffect, useRef } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { ExternalLink, Menu } from "lucide-react";
import { cx } from "@/lib/format";

export type SiteLink = {
  id: string;
  label: string;
  href: string;
  /** The link is current on these paths and below them ("/" only on itself). */
  under: string | readonly string[];
  /** Another site: it opens in a new tab and says so. */
  outside?: boolean;
};

function Item({ link, path }: { link: SiteLink; path: string | null }) {
  const under = typeof link.under === "string" ? [link.under] : link.under;
  const here = !link.outside && path !== null && under.some((u) => path === u || path.startsWith(`${u}/`));
  const look = cx(
    "flex min-h-11 items-center gap-1.5 rounded-control px-3 whitespace-nowrap transition-colors duration-(--duration-quick) hover:bg-surface-subtle active:bg-surface-subtle",
    here ? "font-medium text-cobalt" : "text-text hover:text-strong active:text-strong",
  );
  if (link.outside)
    return (
      <a href={link.href} target="_blank" rel="noreferrer" className={look}>
        {link.label}
        <ExternalLink aria-hidden="true" className="size-3.5" />
        <span className="sr-only">(opens in a new tab)</span>
      </a>
    );
  return (
    <Link href={link.href} aria-current={here ? (path === link.href ? "page" : "true") : undefined} className={look}>
      <span className="relative">
        {link.label}
        {/* the current link's second cue, beside its colour and weight: a line under the label */}
        {here ? <span aria-hidden="true" className="absolute inset-x-0 -bottom-1.5 h-0.5 rounded-full bg-cobalt" /> : null}
      </span>
    </Link>
  );
}

function Links({ links, path }: { links: readonly SiteLink[]; path: string | null }) {
  const menu = useRef<HTMLDetailsElement>(null);
  // the header outlives the page: close the phone menu when the page under it changes, on Escape, or on a press outside
  useEffect(() => {
    if (menu.current) menu.current.open = false;
  }, [path]);
  useEffect(() => {
    const el = menu.current;
    if (!el) return;
    const key = (e: KeyboardEvent) => {
      if (e.key === "Escape" && el.open) {
        el.open = false;
        el.querySelector("summary")?.focus();
      }
    };
    const press = (e: PointerEvent) => {
      if (el.open && e.target instanceof Node && !el.contains(e.target)) el.open = false;
    };
    document.addEventListener("keydown", key);
    document.addEventListener("pointerdown", press);
    return () => {
      document.removeEventListener("keydown", key);
      document.removeEventListener("pointerdown", press);
    };
  }, []);
  return (
    <>
      <ul className="-mr-3 hidden items-center gap-x-1 lg:flex">
        {links.map((l) => (
          <li key={l.id}>
            <Item link={l} path={path} />
          </li>
        ))}
      </ul>
      <details ref={menu} className="group relative lg:hidden">
        <summary className="-mr-3 flex min-h-11 cursor-pointer list-none items-center gap-2 rounded-control px-3 font-medium text-strong [&::-webkit-details-marker]:hidden">
          <Menu aria-hidden="true" className="size-5" />
          Menu
        </summary>
        <ul className="absolute right-0 z-50 mt-1 w-56 rounded-card border border-border bg-page p-1 shadow-md">
          {links.map((l) => (
            <li key={l.id}>
              <Item link={l} path={path} />
            </li>
          ))}
        </ul>
      </details>
    </>
  );
}

/** The page's own path. A static host serves a page as <path>/index.html (the Hugging Face copy), which is the
 *  same page: read as it stands, Home ("/") would not be the current link there, and the browser's first
 *  drawing would disagree with the server's HTML. */
export function pagePath(path: string): string {
  return path.replace(/\/(index\.html)?$/, "") || "/";
}

function Here({ links }: { links: readonly SiteLink[] }) {
  return <Links links={links} path={pagePath(usePathname())} />;
}

/** `fixed` draws the links for a known path (null: none current) without reading the address. */
export function SiteLinks({ links, fixed }: { links: readonly SiteLink[]; fixed?: string | null }) {
  return fixed === undefined ? <Here links={links} /> : <Links links={links} path={fixed} />;
}
