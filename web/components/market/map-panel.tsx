"use client";

// The map: MapLibre GL on free OpenStreetMap-based tiles (OpenFreeMap, no token), loaded after the page.
// It draws the outline the report uses as its area, the shops, and, for "Where to open", the
// neighborhood shapes shaded by score. If the map cannot start (no WebGL, tiles unreachable), the same
// outline and points are drawn as a plain diagram, so the panel never sits empty.
import { useEffect, useMemo, useRef, useState } from "react";
import type { Geometry } from "@/lib/report";
import { cx } from "@/lib/format";
import { EmptyState, ErrorState, Skeleton, type StateProps } from "@/components/core/states";

export type MapPoint = {
  id: string;
  name: string;
  lat: number;
  lon: number;
  /** read: we read its reviews. listed: on the map only. nearby: just outside the area. */
  kind: "read" | "listed" | "nearby";
};

export type MapShape = {
  name: string;
  geometry: Geometry;
  /** 1 (lowest) to 5 (highest) on the map scale. Null: not ranked, drawn hatched. */
  step: number | null;
  selected?: boolean;
};

const STYLE_URL = "https://tiles.openfreemap.org/styles/positron";
/** A wide screen (the lg breakpoint) starts the map once the page is idle; a phone when the map scrolls into view. */
const WIDE = "(min-width: 64rem)";
const IDLE_WAIT_MS = 2500;
/** MapLibre paints on a canvas and cannot read CSS variables, so the map's colours are typed here, each under
 *  the token it copies. tests/test_web_tokens.py checks every value against web/app/globals.css, and that no
 *  other colour is typed in this file. */
export const MAP_TOKENS = {
  "--map-1": "#ccebe6",
  "--map-2": "#8fd3c8",
  "--map-3": "#3fae9f",
  "--map-4": "#0f7f73",
  "--map-5": "#0b4f49",
  "--text-strong": "#0f172a",
  "--cobalt": "#1f2de6",
  "--page": "#ffffff",
} as const;
const SEQ = [MAP_TOKENS["--map-1"], MAP_TOKENS["--map-2"], MAP_TOKENS["--map-3"], MAP_TOKENS["--map-4"], MAP_TOKENS["--map-5"]];
const INK = MAP_TOKENS["--text-strong"];
const COBALT = MAP_TOKENS["--cobalt"];
const SHEET = MAP_TOKENS["--page"];

function bounds(points: MapPoint[], shapes: MapShape[], outline?: Geometry | null) {
  let w = 180, s = 90, e = -180, n = -90;
  const add = (lon: number, lat: number) => {
    w = Math.min(w, lon); e = Math.max(e, lon); s = Math.min(s, lat); n = Math.max(n, lat);
  };
  // with an area outline the view fits the area, so its shops spread out; a shop just outside may sit off the edge
  if (!outline) points.forEach((p) => add(p.lon, p.lat));
  [...shapes.map((x) => x.geometry), ...(outline ? [outline] : [])].forEach((g) =>
    g.coordinates.forEach((poly) => poly.forEach((ring) => ring.forEach(([lon, lat]) => add(lon, lat)))),
  );
  return w > e ? null : ([w, s, e, n] as [number, number, number, number]);
}

/** Width over height of a box of longitudes and latitudes as it looks on the ground. */
export function boxAspect([w, s, e, n]: [number, number, number, number]): number {
  const k = Math.cos((((s + n) / 2) * Math.PI) / 180);
  return ((e - w) * k || 0.01) / (n - s || 0.01);
}

/** The box that holds every shape, or null with none: what a map of them opens fitted to. */
export function shapesBox(shapes: { geometry: Geometry }[]): [number, number, number, number] | null {
  return bounds([], shapes as MapShape[], null);
}

/** The same picture without tiles: outline, shapes and points on the sheet. */
function StaticMap({ points, shapes, outline, box, label }: { points: MapPoint[]; shapes: MapShape[]; outline?: Geometry | null; box: [number, number, number, number]; label: string }) {
  const [w, s, e, n] = box;
  const k = Math.cos((((s + n) / 2) * Math.PI) / 180); // one degree of longitude is shorter than one of latitude
  const pad = 0.06;
  const width = (e - w) * k || 0.01, height = n - s || 0.01;
  const W = 1000, H = Math.max(360, Math.min(1000, (W * height) / width));
  const x = (lon: number) => (pad + ((lon - w) * k) / width * (1 - 2 * pad)) * W;
  const y = (lat: number) => (pad + ((n - lat) / height) * (1 - 2 * pad)) * H;
  const path = (g: Geometry) =>
    g.coordinates.map((poly) => poly.map((ring) => "M" + ring.map(([lon, lat]) => `${x(lon).toFixed(1)},${y(lat).toFixed(1)}`).join("L") + "Z").join("")).join("");
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="block h-full w-full" preserveAspectRatio="xMidYMid meet" role="img" aria-label={label}>
      <defs>
        <pattern id="map-hatch" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
          <line x1="0" y1="0" x2="0" y2="8" stroke={INK} strokeOpacity="0.5" strokeWidth="2" />
        </pattern>
      </defs>
      {shapes.map((sh) => (
        <path key={sh.name} d={path(sh.geometry)} fill={sh.step ? SEQ[sh.step - 1] : "url(#map-hatch)"} stroke={INK} strokeWidth={1.5} strokeOpacity={0.55} fillRule="evenodd" />
      ))}
      {/* the picked shape: cobalt on a light casing, so the line shows on the darkest fill too */}
      {shapes.filter((sh) => sh.selected).map((sh) => (
        <g key={sh.name} fill="none" fillRule="evenodd">
          <path d={path(sh.geometry)} stroke={SHEET} strokeWidth={9} />
          <path d={path(sh.geometry)} stroke={COBALT} strokeWidth={5} />
        </g>
      ))}
      {outline ? <path d={path(outline)} fill="none" stroke={INK} strokeWidth="2.5" strokeDasharray="10 7" fillRule="evenodd" /> : null}
      {points.map((p) => (
        <circle key={p.id} cx={x(p.lon)} cy={y(p.lat)} r={p.kind === "read" ? 9 : 7} fill={p.kind === "read" ? INK : SHEET} stroke={INK} strokeWidth="2.5" strokeDasharray={p.kind === "nearby" ? "4 3" : undefined} />
      ))}
    </svg>
  );
}

export function MapPanel({
  points = [],
  shapes = [],
  outline,
  label,
  onSelectShape,
  heightClass = "h-[340px] sm:h-[420px]",
  aspect,
  maxHeight = 620,
  bare = false,
  status = "ready",
  onRetry,
}: {
  points?: MapPoint[];
  shapes?: MapShape[];
  /** The area the report counts shops in. */
  outline?: Geometry | null;
  /** What the map shows, for a screen reader: "Map of 20 bubble tea shops in the University District". */
  label: string;
  onSelectShape?: (name: string) => void;
  heightClass?: string;
  /** Width over height. When set, the panel takes this shape (no taller than maxHeight) in place of heightClass,
   *  so a tall area is not shown as a wide strip with the region around it. */
  aspect?: number;
  maxHeight?: number;
  /** Inside a sheet: the empty and error states get no frame of their own. */
  bare?: boolean;
} & StateProps) {
  const holder = useRef<HTMLDivElement>(null);
  const frame = useRef<HTMLDivElement>(null);
  const [mode, setMode] = useState<"starting" | "live" | "plain">("starting");
  const [attempt, setAttempt] = useState(0);
  const [near, setNear] = useState(false);
  const box = useMemo(() => bounds(points, shapes, outline), [points, shapes, outline]);
  const shapesKey = JSON.stringify(shapes.map((s) => [s.name, s.step, !!s.selected]));
  const select = useRef(onSelectShape);
  useEffect(() => {
    select.current = onSelectShape;
  }, [onSelectShape]);
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const mapRef = useRef<any>(null);

  // the map library is fetched after the page, never with it: on a wide screen once the page has loaded and gone
  // idle, on a phone only when the map scrolls into view. Until then the still drawing holds its place (same box,
  // same outline and shops), so nothing moves when the street map takes over.
  useEffect(() => {
    const el = frame.current;
    if (!el || near) return;
    const go = () => setNear(true);
    let idle = 0;
    let timer = 0;
    let seen: IntersectionObserver | null = null;
    const start = () => {
      if (window.matchMedia(WIDE).matches || typeof IntersectionObserver === "undefined") {
        // Safari had no requestIdleCallback until recently: a plain wait does the same job there
        if (typeof window.requestIdleCallback === "function") idle = window.requestIdleCallback(go, { timeout: IDLE_WAIT_MS });
        else timer = window.setTimeout(go, IDLE_WAIT_MS);
      } else {
        seen = new IntersectionObserver((entries) => entries.some((x) => x.isIntersecting) && go(), { rootMargin: "0px 0px 160px 0px" });
        seen.observe(el);
      }
    };
    if (document.readyState === "complete") start();
    else window.addEventListener("load", start, { once: true });
    return () => {
      window.removeEventListener("load", start);
      seen?.disconnect();
      if (idle) window.cancelIdleCallback(idle);
      window.clearTimeout(timer);
    };
  }, [near, status]);

  useEffect(() => {
    if (status !== "ready" || !box || !holder.current || !near) return;
    let gone = false;
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    let map: any = null;
    const giveUp = window.setTimeout(() => !gone && setMode((m) => (m === "live" ? m : "plain")), 9000);
    (async () => {
      try {
        const lib = await import("maplibre-gl");
        await import("maplibre-gl/dist/maplibre-gl.css");
        if (gone || !holder.current) return;
        const maplibre = lib;
        maplibre.setWorkerUrl("/vendor/maplibre-gl-worker.mjs"); // copied there by scripts/copy-vendor.mjs
        map = new maplibre.Map({
          container: holder.current,
          style: STYLE_URL,
          bounds: [[box[0], box[1]], [box[2], box[3]]],
          fitBoundsOptions: { padding: 36 },
          attributionControl: { compact: true },
          cooperativeGestures: true, // a page scroll never gets trapped in the map
        });
        mapRef.current = map;
        map.addControl(new maplibre.NavigationControl({ showCompass: false }), "top-right");
        // MapLibre names its canvas a "region" called "Map": a landmark, and every map on a page would be the same
        // one. The panel around it already carries the map's own description (role group), so the canvas is what it
        // is to a keyboard: a thing you drive with the arrow keys.
        map.getCanvas().setAttribute("role", "application");
        map.on("error", () => !gone && setMode((m) => (m === "live" ? m : "plain")));
        map.on("load", () => {
          if (gone) return;
          const feature = (g: Geometry, props: Record<string, unknown>) => ({ type: "Feature" as const, geometry: g, properties: props });
          map.addSource("shapes", { type: "geojson", data: { type: "FeatureCollection", features: shapes.map((s) => feature(s.geometry, { name: s.name, step: s.step ?? 0, selected: !!s.selected })) } });
          map.addLayer({ id: "shapes-fill", type: "fill", source: "shapes", paint: { "fill-color": ["match", ["get", "step"], 1, SEQ[0], 2, SEQ[1], 3, SEQ[2], 4, SEQ[3], 5, SEQ[4], SHEET], "fill-opacity": ["case", ["==", ["get", "step"], 0], 0, 0.78] } });
          // the two marks the legend promises, drawn once on a canvas: hatching and a dashed ring
          const draw = (size: number, paint: (g: CanvasRenderingContext2D) => void) => {
            const c = document.createElement("canvas");
            c.width = c.height = size;
            const g = c.getContext("2d");
            if (!g) return null;
            paint(g);
            return g.getImageData(0, 0, size, size);
          };
          const hatch = draw(8, (g) => {
            g.strokeStyle = "rgba(27,24,20,0.5)";
            g.lineWidth = 1.4;
            for (const o of [-8, 0, 8]) {
              g.beginPath();
              g.moveTo(o - 1, 9);
              g.lineTo(o + 9, -1);
              g.stroke();
            }
          });
          const ring = draw(22, (g) => {
            g.beginPath();
            g.arc(11, 11, 7, 0, Math.PI * 2);
            g.fillStyle = SHEET;
            g.fill();
            g.setLineDash([3.2, 2.6]);
            g.strokeStyle = INK;
            g.lineWidth = 2;
            g.stroke();
          });
          if (hatch) {
            map.addImage("hatch", hatch);
            map.addLayer({ id: "shapes-hatch", type: "fill", source: "shapes", filter: ["==", ["get", "step"], 0], paint: { "fill-pattern": "hatch" } });
          }
          map.addLayer({ id: "shapes-line", type: "line", source: "shapes", filter: ["!", ["get", "selected"]], paint: { "line-color": INK, "line-width": 1, "line-opacity": 0.6 } });
          // the picked shape: cobalt on a light casing, so the line shows on the darkest fill too
          map.addLayer({ id: "shapes-picked-casing", type: "line", source: "shapes", filter: ["get", "selected"], paint: { "line-color": SHEET, "line-width": 6.5 } });
          map.addLayer({ id: "shapes-picked", type: "line", source: "shapes", filter: ["get", "selected"], paint: { "line-color": COBALT, "line-width": 3.5 } });
          if (outline) {
            map.addSource("outline", { type: "geojson", data: feature(outline, {}) });
            map.addLayer({ id: "outline-line", type: "line", source: "outline", paint: { "line-color": INK, "line-width": 2, "line-dasharray": [3, 2] } });
          }
          map.addSource("points", { type: "geojson", data: { type: "FeatureCollection", features: points.map((p) => ({ type: "Feature" as const, geometry: { type: "Point" as const, coordinates: [p.lon, p.lat] }, properties: { name: p.name, kind: p.kind } })) } });
          map.addLayer({ id: "points-dot", type: "circle", source: "points", paint: { "circle-radius": ["case", ["==", ["get", "kind"], "read"], 6.5, 5], "circle-color": ["case", ["==", ["get", "kind"], "read"], INK, SHEET], "circle-stroke-color": INK, "circle-stroke-width": 2, "circle-stroke-opacity": 1 }, filter: ["!=", ["get", "kind"], "nearby"] });
          if (ring) {
            map.addImage("ring-dashed", ring);
            map.addLayer({ id: "points-nearby", type: "symbol", source: "points", filter: ["==", ["get", "kind"], "nearby"], layout: { "icon-image": "ring-dashed", "icon-allow-overlap": true } });
          }
          map.on("click", "shapes-fill", (ev: { features?: { properties?: { name?: string } }[] }) => {
            const name = ev.features?.[0]?.properties?.name;
            if (name) select.current?.(name);
          });
          // a finger-sized target round each dot: the dot stays small, the tap area does not
          map.addLayer({ id: "points-hit", type: "circle", source: "points", paint: { "circle-radius": 22, "circle-opacity": 0 } });
          map.on("click", "points-hit", (ev: { features?: { properties?: { name?: string }; geometry: { coordinates: [number, number] } }[] }) => {
            const f = ev.features?.[0];
            if (!f?.properties?.name) return;
            const node = document.createElement("p");
            node.textContent = f.properties.name; // text only: a shop's name is never read as markup
            node.style.cssText = `margin:0;font:500 14px/20px var(--font-funnel-sans),sans-serif;color:${INK}`;
            new maplibre.Popup({ closeButton: false, offset: 10 }).setLngLat(f.geometry.coordinates).setDOMContent(node).addTo(map);
          });
          // the credit starts folded (its button opens it), so it never lies across a small map
          const credit = holder.current?.querySelector(".maplibregl-ctrl-attrib");
          credit?.classList.remove("maplibregl-compact-show");
          credit?.removeAttribute("open");
          window.clearTimeout(giveUp);
          setMode("live");
        });
      } catch {
        if (!gone) setMode("plain");
      }
    })();
    return () => {
      gone = true;
      window.clearTimeout(giveUp);
      mapRef.current = null;
      map?.remove();
    };
    // the map is built once per data set; a change of selection only repaints (below)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [status, near, box?.join(","), points.length, shapes.length, !!outline, attempt]);

  useEffect(() => {
    const src = mapRef.current?.getSource?.("shapes");
    if (!src) return;
    src.setData({ type: "FeatureCollection", features: shapes.map((s) => ({ type: "Feature", geometry: s.geometry, properties: { name: s.name, step: s.step ?? 0, selected: !!s.selected } })) });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [shapesKey]);

  if (status === "loading")
    return (
      <div role="status" className={cx("overflow-hidden rounded-card border border-rule", heightClass)}>
        <span className="sr-only">Loading the map. {label}</span>
        <Skeleton className="h-full w-full rounded-none" />
      </div>
    );
  if (status === "error")
    return (
      <ErrorState bare={bare} title="We could not load the map." onRetry={onRetry}>
        The shops are still listed below. Try again to see them on the map.
      </ErrorState>
    );
  if (status === "empty" || !box)
    return (
      <EmptyState bare={bare} title="Nothing to put on the map yet">The map fills in once the search has listed shops with a location.</EmptyState>
    );
  // with an aspect the panel is as wide as it can be without growing taller than maxHeight
  const shaped = aspect ? { aspectRatio: String(aspect), width: `min(100%, ${Math.round(maxHeight * aspect)}px)` } : undefined;
  return (
    <figure className="min-w-0">
      {/* a group, not an image: the live map keeps its own zoom buttons and links, each with its own name */}
      <div ref={frame} role="group" aria-label={label} style={shaped} className={cx("relative overflow-hidden rounded-card border border-rule bg-sunk", aspect ? "mx-auto" : heightClass)}>
        {mode !== "live" ? (
          <div className="absolute inset-0 p-2">
            <StaticMap points={points} shapes={shapes} outline={outline} box={box} label={label} />
          </div>
        ) : null}
        <div className={cx("absolute inset-0", mode !== "live" && "pointer-events-none opacity-0")} inert={mode !== "live"}>
          <div ref={holder} className="h-full w-full" />
        </div>
      </div>
      {mode === "plain" ? (
        <figcaption className="mt-2 flex flex-wrap items-center gap-x-3 text-small text-ink-muted">
          <span>The street map did not load, so this is a plain outline. The shapes and shops are in their true places.</span>
          <button
            type="button"
            className="link inline-flex min-h-11 cursor-pointer items-center font-medium text-ink"
            onClick={() => {
              setMode("starting");
              setAttempt((n) => n + 1);
            }}
          >
            Try the street map again
          </button>
        </figcaption>
      ) : null}
    </figure>
  );
}

/** What the marks on the map mean. Shape and fill carry it; the words say it. */
export function MapLegend({ items }: { items: ("read" | "listed" | "nearby" | "outline")[] }) {
  const mark = {
    read: <span className="size-3 rounded-full bg-ink" />,
    listed: <span className="size-3 rounded-full border-2 border-ink bg-sheet" />,
    nearby: <span className="size-3 rounded-full border-2 border-dashed border-ink-muted bg-sheet" />,
    outline: <span className="h-0 w-5 border-t-2 border-dashed border-ink" />,
  };
  const word = { read: "Reviews read", listed: "Listed only", nearby: "Just outside the area", outline: "The area's edge" };
  return (
    <ul className="mt-3 flex flex-wrap gap-x-5 gap-y-1.5 text-small text-ink-muted">
      {items.map((i) => (
        <li key={i} className="inline-flex items-center gap-2">
          <span aria-hidden="true" className="inline-flex">{mark[i]}</span>
          {word[i]}
        </li>
      ))}
    </ul>
  );
}
