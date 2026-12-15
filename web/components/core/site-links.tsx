"use client";

// The site menu's links. The current one is marked by weight and an ink rule, and named to a screen reader.
import Link from "next/link";
import { usePathname } from "next/navigation";
import { cx } from "@/lib/format";

export type SiteLink = { id: string; label: string; href: string; /** The link is current on this path and below it. */ under: string };

export function navLink(here: boolean) {
  return cx(
    "flex min-h-11 items-center border-b-2 px-2.5 whitespace-nowrap transition-colors duration-(--duration-quick) focus-visible:-outline-offset-2 lg:min-h-14",
    here ? "border-ink font-medium text-ink" : "border-transparent text-ink-muted hover:text-ink active:border-rule-strong active:text-ink",
  );
}

function List({ links, path }: { links: readonly SiteLink[]; path: string | null }) {
  return (
    <ul className="-ml-2.5 flex w-max gap-x-1 pr-8 lg:ml-0 lg:pr-0">
      {links.map((l) => {
        const here = path !== null && (path === l.under || path.startsWith(`${l.under}/`));
        return (
          <li key={l.id}>
            <Link href={l.href} aria-current={here ? (path === l.href ? "page" : "true") : undefined} className={navLink(here)}>
              {l.label}
            </Link>
          </li>
        );
      })}
    </ul>
  );
}

function Here({ links }: { links: readonly SiteLink[] }) {
  return <List links={links} path={usePathname()} />;
}

/** `fixed` draws the links for a known path (null: none current) without reading the address. */
export function SiteLinks({ links, fixed }: { links: readonly SiteLink[]; fixed?: string | null }) {
  return fixed === undefined ? <Here links={links} /> : <List links={links} path={fixed} />;
}
