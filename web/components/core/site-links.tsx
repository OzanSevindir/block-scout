"use client";

// The site menu's links. From a laptop up they sit in the header; on a phone they are behind "Menu", so the
// header stays one row above a report's own bar. The current one is marked by weight and named to a screen reader.
import { useEffect, useRef } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { ExternalLink, Menu } from "lucide-react";
import { cx } from "@/lib/format";

export type SiteLink = {
  id: string;
  label: string;
  href: string;
  /** The link is current on this path and below it. */
  under: string;
  /** Another site: it opens in a new tab and says so. */
  outside?: boolean;
};

function Item({ link, path, block = false }: { link: SiteLink; path: string | null; block?: boolean }) {
  const here = !link.outside && path !== null && (path === link.under || path.startsWith(`${link.under}/`));
  const look = cx(
    "flex min-h-11 items-center gap-1.5 whitespace-nowrap transition-colors duration-(--duration-quick)",
    block ? "px-4" : "rounded-control px-3",
    here ? "font-medium text-strong" : "text-muted hover:text-strong",
    block && here && "bg-surface-subtle",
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
      {link.label}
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
      <ul className="hidden items-center gap-x-1 lg:flex">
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
        <ul className="absolute right-0 z-50 mt-1 w-56 overflow-hidden rounded-card border border-border bg-page py-1 shadow-md">
          {links.map((l) => (
            <li key={l.id}>
              <Item link={l} path={path} block />
            </li>
          ))}
        </ul>
      </details>
    </>
  );
}

function Here({ links }: { links: readonly SiteLink[] }) {
  return <Links links={links} path={usePathname()} />;
}

/** `fixed` draws the links for a known path (null: none current) without reading the address. */
export function SiteLinks({ links, fixed }: { links: readonly SiteLink[]; fixed?: string | null }) {
  return fixed === undefined ? <Here links={links} /> : <Links links={links} path={fixed} />;
}
