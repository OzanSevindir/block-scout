"use client";

// The map: MapLibre GL on free OpenStreetMap-based tiles (OpenFreeMap's Liberty style, no token), loaded after
// the page. It draws the area the report counts shops in (a dashed cobalt edge), each shop as its group's mark,
// and, for "Where to open", the neighborhood shapes shaded by score with their ranks. The base map keeps its
// streets, parks and place names; its own pins, shop names and 3D buildings are hidden, so the only pins are ours.
// If the map cannot start (no WebGL, tiles unreachable), the same picture is drawn without tiles, so the panel
// never sits empty.
import { useEffect, useMemo, useRef, useState } from "react";
import type { Geometry } from "@/lib/report";
import { cx } from "@/lib/format";
import { EmptyState, ErrorState, Skeleton, type StateProps } from "@/components/core/states";
import { EdgeMark, MARK, markOf, RankBadge, shapePath, ShopMark, type MarkKind, type ShopGroup } from "@/components/market/markers";

export type MapPoint = {
  id: string;
  name: string;
  lat: number;
  lon: number;
  /** read: we read its reviews. listed: on the map only. nearby: just outside the area. */
  kind: MarkKind;
  /** The group of shops it falls in: its hue and shape. Null when it has no rating to group it by. */
  group?: ShopGroup | null;
};

export type MapShape = {
  name: string;
  geometry: Geometry;
  /** 1 (lowest) to 5 (highest) on the map scale. Null: not ranked, drawn hatched. */
  step: number | null;
  /** Its place in the ranking, shown as a badge. Null: not ranked. */
  rank?: number | null;
  selected?: boolean;
};

const STYLE_URL = "https://tiles.openfreemap.org/styles/liberty";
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
  "--chart-1": "#c2410c",
  "--chart-2": "#00735c",
  "--chart-3": "#a16207",
  "--chart-4": "#2f7fb5",
  "--text-strong": "#0f172a",
  "--border-strong": "#7d8799",
  "--cobalt": "#1f2de6",
  "--page": "#ffffff",
} as const;
const SEQ = [MAP_TOKENS["--map-1"], MAP_TOKENS["--map-2"], MAP_TOKENS["--map-3"], MAP_TOKENS["--map-4"], MAP_TOKENS["--map-5"]];
const INK = MAP_TOKENS["--text-strong"];
const NEUTRAL = MAP_TOKENS["--border-strong"];
const COBALT = MAP_TOKENS["--cobalt"];
const WHITE = MAP_TOKENS["--page"];
/** How much of a neighborhood's fill covers the street map under it: enough for the five steps to stay apart over a park or the water. */
const FILL_OPACITY = 0.7;
const AREA_FILL_OPACITY = 0.06;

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

/** A point inside a shape to hang its rank on: the centre of its largest ring, by area. */
export function shapeCentre(g: Geometry): [number, number] {
  let best: [number, number] = [0, 0], bestArea = -1;
  for (const poly of g.coordinates) {
    const ring = poly[0] ?? [];
    let a = 0, cx = 0, cy = 0;
    for (let i = 0; i < ring.length - 1; i++) {
      const [x0, y0] = ring[i], [x1, y1] = ring[i + 1];
      const f = x0 * y1 - x1 * y0;
      a += f; cx += (x0 + x1) * f; cy += (y0 + y1) * f;
    }
    if (Math.abs(a) > bestArea && a !== 0) {
      bestArea = Math.abs(a);
      best = [cx / (3 * a), cy / (3 * a)];
    }
  }
  return best;
}

/** The name of a mark's image on the map: one per shape, hue and kind. */
function iconName(p: MapPoint): string {
  const m = markOf(p.group);
  return `mark-${m.shape}-${p.kind === "nearby" ? "--border-strong" : m.token}-${p.kind}`;
}

/** The same picture without tiles: the shapes, the area's edge and the shops' marks, on the subtle surface. */
function StaticMap({ points, shapes, outline, box, label }: { points: MapPoint[]; shapes: MapShape[]; outline?: Geometry | null; box: [number, number, number, number]; label: string }) {
  const [w, s, e, n] = box;
  const k = Math.cos((((s + n) / 2) * Math.PI) / 180); // one degree of longitude is shorter than one of latitude
  const pad = 0.06;
  const width = (e - w) * k || 0.01, height = n - s || 0.01;
  const W = 1000, H = Math.max(360, Math.min(1000, (W * height) / width));
  const fx = (lon: number) => pad + (((lon - w) * k) / width) * (1 - 2 * pad);
  const fy = (lat: number) => pad + ((n - lat) / height) * (1 - 2 * pad);
  const path = (g: Geometry) =>
    g.coordinates.map((poly) => poly.map((ring) => "M" + ring.map(([lon, lat]) => `${(fx(lon) * W).toFixed(1)},${(fy(lat) * H).toFixed(1)}`).join("L") + "Z").join("")).join("");
  const at = (lon: number, lat: number) => ({ left: `${(fx(lon) * 100).toFixed(2)}%`, top: `${(fy(lat) * 100).toFixed(2)}%` });
  return (
    // the drawing keeps its own shape inside the panel, so a mark laid over it by percent sits on its true place
    <div className="flex h-full w-full items-center justify-center [container-type:size]">
      <div role="img" aria-label={label} className="relative" style={{ aspectRatio: `${W} / ${H}`, width: `min(100cqw, calc(100cqh * ${(W / H).toFixed(4)}))` }}>
        <svg viewBox={`0 0 ${W} ${H}`} className="absolute inset-0 block h-full w-full" preserveAspectRatio="none" aria-hidden="true">
          <defs>
            <pattern id="map-hatch" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
              <line x1="0" y1="0" x2="0" y2="8" stroke={NEUTRAL} strokeWidth="2" />
            </pattern>
          </defs>
          {shapes.map((sh) => (
            <path key={sh.name} d={path(sh.geometry)} fill={sh.step ? SEQ[sh.step - 1] : "url(#map-hatch)"} fillOpacity={sh.step ? 0.9 : 1} stroke={WHITE} strokeWidth={1.5} vectorEffect="non-scaling-stroke" fillRule="evenodd" />
          ))}
          {/* the picked shape: cobalt on a white casing, so the line shows on the darkest fill too */}
          {shapes.filter((sh) => sh.selected).map((sh) => (
            <g key={sh.name} fill="none" fillRule="evenodd">
              <path d={path(sh.geometry)} stroke={WHITE} strokeWidth={5} vectorEffect="non-scaling-stroke" />
              <path d={path(sh.geometry)} stroke={COBALT} strokeWidth={2} vectorEffect="non-scaling-stroke" />
            </g>
          ))}
          {outline ? (
            <g fillRule="evenodd">
              <path d={path(outline)} fill={COBALT} fillOpacity={AREA_FILL_OPACITY} stroke={WHITE} strokeWidth={4} vectorEffect="non-scaling-stroke" />
              <path d={path(outline)} fill="none" stroke={COBALT} strokeWidth={2.5} strokeDasharray="7 5" vectorEffect="non-scaling-stroke" />
            </g>
          ) : null}
        </svg>
        {shapes.filter((sh) => sh.rank).map((sh) => {
          const [lon, lat] = shapeCentre(sh.geometry);
          return <RankBadge key={sh.name} rank={sh.rank as number} picked={sh.selected} className="absolute -translate-1/2" style={at(lon, lat)} />;
        })}
        {/* listed first, read last: a shop we read is never under one we did not */}
        {[...points].sort((a, b) => Number(a.kind === "read") - Number(b.kind === "read")).map((p) => (
          <span key={p.id} className="absolute -translate-1/2" style={at(p.lon, p.lat)}>
            <ShopMark group={p.group} kind={p.kind} className="block" />
          </span>
        ))}
      </div>
    </div>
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
  const shapesKey = JSON.stringify(shapes.map((s) => [s.name, s.step, s.rank ?? 0, !!s.selected]));
  // the rank badges on the live map: what is placed, and the way to bring them in line with a new ranking
  const placed = useRef(new Map<string, { remove: () => void; el: HTMLElement }>());
  const badges = useRef<((list: MapShape[]) => void) | null>(null);
  const shapesNow = useRef(shapes);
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
          pitchWithRotate: false,
          dragRotate: false,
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
          // the base map keeps its streets, parks and place names. Its own pins, shop names and 3D buildings go,
          // so the only pins on the map are ours; a park keeps its name, without the pin
          for (const layer of map.getStyle().layers as { id: string; type: string; "source-layer"?: string; filter?: unknown }[]) {
            if (layer.type === "fill-extrusion" || layer.id === "poi_transit" || layer.id === "airport") {
              map.setLayoutProperty(layer.id, "visibility", "none");
            } else if (layer["source-layer"] === "poi") {
              map.setFilter(layer.id, ["all", layer.filter ?? true, ["==", ["get", "class"], "park"]]);
              map.setLayoutProperty(layer.id, "icon-image", "");
              map.setLayoutProperty(layer.id, "text-anchor", "center");
              map.setLayoutProperty(layer.id, "text-offset", [0, 0]);
            }
          }
          const feature = (g: Geometry, props: Record<string, unknown>) => ({ type: "Feature" as const, geometry: g, properties: props });
          map.addSource("shapes", { type: "geojson", data: { type: "FeatureCollection", features: shapes.map((s) => feature(s.geometry, { name: s.name, step: s.step ?? 0, selected: !!s.selected })) } });
          map.addLayer({ id: "shapes-fill", type: "fill", source: "shapes", paint: { "fill-color": ["match", ["get", "step"], 1, SEQ[0], 2, SEQ[1], 3, SEQ[2], 4, SEQ[3], 5, SEQ[4], WHITE], "fill-opacity": ["case", ["==", ["get", "step"], 0], 0.35, FILL_OPACITY] } });
          // marks drawn once on a canvas, at twice the size so they stay sharp on a dense screen
          const draw = (size: number, paint: (g: CanvasRenderingContext2D) => void) => {
            const c = document.createElement("canvas");
            c.width = c.height = size * 2;
            const g = c.getContext("2d");
            if (!g) return null;
            g.scale(2, 2);
            paint(g);
            return g.getImageData(0, 0, size * 2, size * 2);
          };
          const hatch = draw(8, (g) => {
            g.strokeStyle = NEUTRAL;
            g.lineWidth = 1.4;
            for (const o of [-8, 0, 8]) {
              g.beginPath();
              g.moveTo(o - 1, 9);
              g.lineTo(o + 9, -1);
              g.stroke();
            }
          });
          if (hatch) {
            map.addImage("hatch", hatch, { pixelRatio: 2 });
            map.addLayer({ id: "shapes-hatch", type: "fill", source: "shapes", filter: ["==", ["get", "step"], 0], paint: { "fill-pattern": "hatch" } });
          }
          // a white line between two neighborhoods
          map.addLayer({ id: "shapes-line", type: "line", source: "shapes", paint: { "line-color": WHITE, "line-width": 1.5 } });
          // the picked shape: cobalt on a white casing, so the line shows on the darkest fill too
          map.addLayer({ id: "shapes-picked-casing", type: "line", source: "shapes", filter: ["get", "selected"], paint: { "line-color": WHITE, "line-width": 5 } });
          map.addLayer({ id: "shapes-picked", type: "line", source: "shapes", filter: ["get", "selected"], paint: { "line-color": COBALT, "line-width": 2 } });
          if (outline) {
            // the area's edge: a dashed cobalt line on a white casing, and a breath of cobalt inside it
            map.addSource("outline", { type: "geojson", data: feature(outline, {}) });
            map.addLayer({ id: "outline-fill", type: "fill", source: "outline", paint: { "fill-color": COBALT, "fill-opacity": AREA_FILL_OPACITY } });
            map.addLayer({ id: "outline-casing", type: "line", source: "outline", paint: { "line-color": WHITE, "line-width": 4 } });
            map.addLayer({ id: "outline-line", type: "line", source: "outline", paint: { "line-color": COBALT, "line-width": 2.5, "line-dasharray": [2.6, 1.8] } });
          }
          // each shop's mark: its group's shape and hue, filled when we read it, a ring when it is only listed,
          // a dashed neutral ring just outside the area; a white halo keeps it readable on a park, water or a road
          for (const p of points) {
            const name = iconName(p);
            if (map.hasImage(name)) continue;
            const m = markOf(p.group);
            const colour = p.kind === "nearby" ? NEUTRAL : MAP_TOKENS[m.token as keyof typeof MAP_TOKENS];
            const size = p.kind === "read" ? MARK.read : MARK.listed;
            const whole = size + 2 * MARK.halo;
            const image = draw(whole, (g) => {
              const outer = new Path2D(shapePath(m.shape, whole / 2, size / 2));
              g.lineJoin = "round";
              g.strokeStyle = WHITE;
              g.lineWidth = 2 * MARK.halo;
              g.stroke(outer);
              g.fillStyle = p.kind === "read" ? colour : WHITE;
              g.fill(outer);
              if (p.kind !== "read") {
                const ring = new Path2D(shapePath(m.shape, whole / 2, size / 2 - MARK.ring / 2));
                if (p.kind === "nearby") g.setLineDash([2.6, 2.2]);
                g.strokeStyle = colour;
                g.lineWidth = p.kind === "nearby" ? 2 : MARK.ring;
                g.stroke(ring);
              }
            });
            if (image) map.addImage(name, image, { pixelRatio: 2 });
          }
          map.addSource("points", { type: "geojson", data: { type: "FeatureCollection", features: points.map((p) => ({ type: "Feature" as const, geometry: { type: "Point" as const, coordinates: [p.lon, p.lat] }, properties: { name: p.name, icon: iconName(p), order: p.kind === "read" ? 2 : p.kind === "listed" ? 1 : 0 } })) } });
          map.addLayer({ id: "points-mark", type: "symbol", source: "points", layout: { "icon-image": ["get", "icon"], "icon-allow-overlap": true, "icon-ignore-placement": true, "symbol-sort-key": ["get", "order"] } });
          map.on("click", "shapes-fill", (ev: { features?: { properties?: { name?: string } }[] }) => {
            const name = ev.features?.[0]?.properties?.name;
            if (name) select.current?.(name);
          });
          // a finger-sized target round each mark: the mark stays small, the tap area does not
          map.addLayer({ id: "points-hit", type: "circle", source: "points", paint: { "circle-radius": 22, "circle-opacity": 0 } });
          map.on("click", "points-hit", (ev: { features?: { properties?: { name?: string }; geometry: { coordinates: [number, number] } }[] }) => {
            const f = ev.features?.[0];
            if (!f?.properties?.name) return;
            const node = document.createElement("p");
            node.textContent = f.properties.name; // text only: a shop's name is never read as markup
            node.style.cssText = `margin:0;font:500 14px/20px var(--font-funnel-sans),sans-serif;color:${INK}`;
            new maplibre.Popup({ closeButton: false, offset: 12 }).setLngLat(f.geometry.coordinates).setDOMContent(node).addTo(map);
          });
          // each ranked neighborhood's place, as a badge at its centre. The badges are the page's own (so they take
          // its type and tokens), let a press through to the shape under them, and follow a re-rank (below)
          badges.current = (list: MapShape[]) => {
            const next = new Map<string, { remove: () => void; el: HTMLElement }>();
            for (const sh of list) {
              if (!sh.rank) continue;
              let b = placed.current.get(sh.name);
              if (!b) {
                // the marker's own element is MapLibre's to place; the badge is a child of it
                const holder = document.createElement("span");
                holder.setAttribute("aria-hidden", "true");
                holder.style.pointerEvents = "none";
                const el = holder.appendChild(document.createElement("span"));
                const marker = new maplibre.Marker({ element: holder }).setLngLat(shapeCentre(sh.geometry)).addTo(map);
                b = { el, remove: () => marker.remove() };
              }
              b.el.className = sh.selected ? "rank-badge rank-badge-picked" : "rank-badge";
              b.el.textContent = String(sh.rank);
              next.set(sh.name, b);
            }
            placed.current.forEach((b, name) => !next.has(name) && b.remove());
            placed.current = next;
          };
          badges.current(shapesNow.current);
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
      badges.current = null;
      placed.current = new Map();
      map?.remove();
    };
    // the map is built once per data set; a change of selection or of rank only repaints (below)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [status, near, box?.join(","), points.length, shapes.length, !!outline, attempt]);

  useEffect(() => {
    shapesNow.current = shapes;
    const src = mapRef.current?.getSource?.("shapes");
    if (!src) return;
    src.setData({ type: "FeatureCollection", features: shapes.map((s) => ({ type: "Feature", geometry: s.geometry, properties: { name: s.name, step: s.step ?? 0, selected: !!s.selected } })) });
    badges.current?.(shapes);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [shapesKey]);

  if (status === "loading")
    return (
      <div role="status" className={cx("overflow-hidden rounded-card border border-border", heightClass)}>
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
      <div ref={frame} role="group" aria-label={label} style={shaped} className={cx("relative overflow-hidden rounded-card border border-border bg-surface-subtle", aspect ? "mx-auto" : heightClass)}>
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
        <figcaption className="mt-2 flex flex-wrap items-center gap-x-3 text-small text-muted">
          <span>The street map did not load, so this is a plain outline. The shapes and shops are in their true places.</span>
          <button
            type="button"
            className="link inline-flex min-h-11 cursor-pointer items-center font-medium"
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

/** What the marks on the map mean, in the real shapes and colours: each group of shops filled (reviews read) and
 *  as a ring (listed only), then a shop just outside the area and the area's edge. The words say what the shapes do. */
export function MapLegend({
  groups,
  nearby = false,
  outline = false,
  className,
}: {
  groups: { group: ShopGroup; label: string }[];
  nearby?: boolean;
  outline?: boolean;
  className?: string;
}) {
  return (
    <div className={cx("mt-3 text-small text-muted", className)}>
      {groups.length > 0 ? (
        <table className="border-separate border-spacing-x-0 border-spacing-y-1">
          <caption className="sr-only">What each mark on the map means</caption>
          <thead>
            <tr>
              <th scope="col" className="pr-3 text-left align-bottom font-medium whitespace-nowrap">Reviews read</th>
              <th scope="col" className="pr-3 text-left align-bottom font-medium whitespace-nowrap">Listed only</th>
              <th scope="col" className="sr-only">Group of shops</th>
            </tr>
          </thead>
          <tbody>
            {groups.map((g) => (
              <tr key={g.group}>
                <td className="pr-3"><ShopMark group={g.group} kind="read" /></td>
                <td className="pr-3"><ShopMark group={g.group} kind="listed" /></td>
                <td>{g.label}</td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : null}
      {nearby || outline ? (
        <ul className="mt-1 flex flex-wrap gap-x-5 gap-y-1">
          {nearby ? (
            <li className="inline-flex items-center gap-2">
              <ShopMark kind="nearby" />
              Just outside the area
            </li>
          ) : null}
          {outline ? (
            <li className="inline-flex items-center gap-2">
              <EdgeMark />
              The area’s edge
            </li>
          ) : null}
        </ul>
      ) : null}
    </div>
  );
}
