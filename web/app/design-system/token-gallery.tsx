// The token half of /design-system: every colour, the type scale, spacing, shape, elevation, motion and voice.
import { Check, CircleAlert, CircleDashed, Clock, Equal, Heart, MapPin, MessageCircle, Minus, Scale, Star, Tag, TrendingDown, X } from "lucide-react";
import { StatusBadge, SureMeter } from "@/components/core/chips";
import { buttonPrimary, buttonSecondary, Sheet } from "@/components/core/states";
import { StakeTag } from "@/components/plan/stars-at-stake";
import { BREAKPOINTS, CHART, COLOR_ROLES, MOTION, RADII, SEMANTIC, SEQUENTIAL, SPACING, TYPE_SCALE, VOICE, type Swatch } from "./tokens";

function Chip({ swatch, style }: { swatch: Swatch; style?: React.CSSProperties }) {
  return (
    <li className="ruled grid grid-cols-[3.5rem_1fr] items-start gap-x-4 py-3">
      <span aria-hidden="true" className="h-12 w-14 rounded-control border border-rule" style={{ background: `var(${swatch.token})`, ...style }} />
      <div className="min-w-0">
        <p>
          <span className="font-medium">{swatch.name}</span> <span className="figure text-small text-ink-muted">{swatch.value}</span>
        </p>
        <p className="text-small text-ink-muted">
          {swatch.use} {swatch.contrast ? `${swatch.contrast}.` : null}
        </p>
        <p className="figure text-small text-ink-faint">{swatch.token}</p>
      </div>
    </li>
  );
}

function Block({ id, title, lead, children }: { id: string; title: string; lead?: string; children: React.ReactNode }) {
  return (
    <Sheet id={id} className="scroll-mt-24">
      <h3 className="text-h2">{title}</h3>
      {lead ? <p className="mt-1 max-w-[65ch] text-ink-muted">{lead}</p> : null}
      <div className="mt-4">{children}</div>
    </Sheet>
  );
}

export function TokenGallery() {
  return (
    <div className="grid grid-cols-[minmax(0,1fr)] gap-5">
      <Block id="color" title="Colour roles" lead="Warm paper, warm ink, white sheets. Cobalt is the only accent, kept for your shop and for the main action. Text always clears 4.5 to 1.">
        <ul className="grid gap-x-8 md:grid-cols-2">
          {COLOR_ROLES.map((s) => (
            <Chip key={s.token} swatch={s} />
          ))}
        </ul>
      </Block>

      <Block id="semantic" title="Colour that means something" lead="Each meaning has a word and a mark. Colour only repeats what they already say, so nothing is lost in greyscale or to a colour-blind reader.">
        <ul className="grid gap-x-8 md:grid-cols-2">
          {SEMANTIC.map((s) => (
            <li key={s.token} className="ruled py-3">
              <span className="inline-flex min-h-7 py-1 items-center gap-1.5 rounded-control px-2 text-small font-medium" style={{ color: s.value, background: s.bg }}>
                {s.name === "Praised" ? <Heart aria-hidden="true" className="size-3.5" /> : s.name === "Mixed" ? <Scale aria-hidden="true" className="size-3.5" /> : s.name === "Complaint" ? <MessageCircle aria-hidden="true" className="size-3.5" /> : <CircleDashed aria-hidden="true" className="size-3.5" />}
                {s.name}
              </span>
              <p className="mt-2 text-small text-ink-muted">
                {s.use} Always with: {s.word}. <span className="figure">{s.value}</span> on <span className="figure">{s.bg}</span>, {s.contrast}.
              </p>
            </li>
          ))}
        </ul>

        <div className="mt-6 grid gap-x-8 gap-y-6 md:grid-cols-3">
          <div>
            <p className="label">A rival’s last 30 days</p>
            <ul className="mt-2 grid gap-2">
              <li><StatusBadge value="steady" label="Steady" /></li>
              <li><StatusBadge value="possible_dip" label="Possible dip" /></li>
              <li><StatusBadge value="unusual_dip" label="Unusual dip" /></li>
              <li><StatusBadge value="quiet" label="Quiet" /></li>
            </ul>
          </div>
          <div>
            <p className="label">How sure we are</p>
            <ul className="mt-2 grid gap-2">
              {(["strong", "fair", "thin"] as const).map((l) => (
                <li key={l} className="inline-flex items-center gap-2">
                  <SureMeter level={l} />
                  {l === "strong" ? "Strong: 100 or more reviews and 4 or more shops, or a count of every shop" : l === "fair" ? "Fair: 30 or more reviews, or 3 shops" : "Thin: anything less, and the chip says why"}
                </li>
              ))}
            </ul>
          </div>
          <div>
            <p className="label">What costs stars</p>
            <ul className="mt-2 grid gap-2">
              <li><StakeTag group="fix_first" label="Fix first" /></li>
              <li><StakeTag group="must_match" label="Must match" /></li>
              <li><StakeTag group="low_stakes" label="Low stakes" /></li>
            </ul>
          </div>
        </div>
        <p className="ruled mt-6 pt-3 text-small text-ink-muted">
          <span className="inline-flex flex-wrap items-center gap-x-4 gap-y-1">
            The marks: <span className="inline-flex items-center gap-1"><Check aria-hidden="true" className="size-4" /> holds</span>
            <span className="inline-flex items-center gap-1"><Scale aria-hidden="true" className="size-4" /> mixed</span>
            <span className="inline-flex items-center gap-1"><X aria-hidden="true" className="size-4" /> does not hold</span>
            <span className="inline-flex items-center gap-1"><Minus aria-hidden="true" className="size-4" /> steady or low stakes</span>
            <span className="inline-flex items-center gap-1"><TrendingDown aria-hidden="true" className="size-4" /> a dip</span>
            <span className="inline-flex items-center gap-1"><CircleAlert aria-hidden="true" className="size-4" /> fix first</span>
            <span className="inline-flex items-center gap-1"><Equal aria-hidden="true" className="size-4" /> must match</span>
          </span>
        </p>
      </Block>

      <Block id="charts" title="Chart colours" lead="A colour-blind-safe set for categories, after Okabe and Ito, and one sequential scale that runs from quiet to busy and from a low score to a high one. The sequential scale is ink, so cobalt still means you.">
        <ul className="grid gap-x-8 md:grid-cols-2">
          {CHART.map((s) => (
            <Chip key={s.token} swatch={s} />
          ))}
        </ul>
        <p className="label mt-5">Sequential: busy hours and the neighborhood map</p>
        <ol className="mt-2 grid grid-cols-6 gap-1">
          {SEQUENTIAL.map((hex, i) => (
            <li key={hex} className="min-w-0">
              <span aria-hidden="true" className="block h-12 rounded-control" style={{ background: hex }} />
              <span className="figure mt-1 block text-small text-ink-muted">{i + 1}</span>
              <span className="figure hidden text-small text-ink-faint sm:block">{hex}</span>
            </li>
          ))}
        </ol>
        <p className="mt-2 text-small text-ink-muted">Step 1 is the quietest hour or the lowest score. A cell or shape with too little behind it is dotted or hatched as well.</p>
      </Block>

      <Block id="type" title="Type" lead="Funnel Display for headings, Funnel Sans for reading, DM Mono for figures only. A fixed scale: nothing people read is smaller than 14.">
        <ul>
          {TYPE_SCALE.map((t) => (
            <li key={t.role} className="ruled grid gap-x-6 gap-y-1 py-4 md:grid-cols-[14rem_1fr]">
              <div>
                <p className="font-medium">{t.role}</p>
                <p className="text-small text-ink-muted">{t.spec}</p>
              </div>
              <p className={`${t.cls} min-w-0 whitespace-pre-wrap [overflow-wrap:anywhere]`}>{t.sample}</p>
            </li>
          ))}
        </ul>
      </Block>

      <Block id="space" title="Spacing, shape, borders and depth">
        <div className="grid gap-x-10 gap-y-6 md:grid-cols-2">
          <div>
            <p className="label">Spacing scale, in pixels</p>
            <ul className="mt-2">
              {SPACING.map((n) => (
                <li key={n} className="ruled flex items-center gap-4 py-2">
                  <span className="figure w-8 text-small">{n}</span>
                  <span aria-hidden="true" className="h-3 rounded-[2px] bg-ink" style={{ width: n }} />
                </li>
              ))}
            </ul>
            <p className="mt-2 text-small text-ink-muted">Tight inside a group (4 to 12), a clear step between groups (24 to 32), and 48 or more between sections.</p>
          </div>
          <div>
            <p className="label">Corner radius</p>
            <ul className="mt-2 grid grid-cols-3 gap-3">
              {RADII.map((r) => (
                <li key={r.name}>
                  <span aria-hidden="true" className="block h-16 border border-rule-strong bg-sheet" style={{ borderRadius: r.value }} />
                  <p className="mt-1 font-medium">{r.name} <span className="figure text-small text-ink-muted">{r.value}</span></p>
                  <p className="text-small text-ink-muted">{r.use}</p>
                </li>
              ))}
            </ul>
            <p className="label mt-5">Borders</p>
            <ul className="mt-2">
              <li className="ruled py-2.5">A hairline rule between rows and round every sheet</li>
              <li className="border-t border-rule-strong py-2.5">A strong rule for resting buttons and chips</li>
              <li className="border-t border-rule-control py-2.5">A control rule for a field or an empty mark</li>
              <li className="border-t border-dashed border-rule-control py-2.5">A dashed rule for what is missing or thin</li>
            </ul>
            <p className="label mt-5">Depth</p>
            <div className="mt-2 grid grid-cols-2 gap-3">
              <p className="text-small text-ink-muted">Flat at rest. This block is a sheet: it lies on the page with a hairline round it and no shadow.</p>
              <div className="rounded-panel border border-rule-strong bg-sheet p-3 text-small shadow-overlay">One shadow, for what floats: a popover.</div>
            </div>
          </div>
        </div>
        <p className="label mt-6">Breakpoints</p>
        <ul className="mt-2 grid gap-x-8 md:grid-cols-2">
          {BREAKPOINTS.map((b) => (
            <li key={b.name} className="ruled flex items-baseline gap-4 py-2.5">
              <span className="figure w-24 shrink-0 text-small">{b.name === "Phone" ? b.value : `${b.name} ${b.value}`}</span>
              <span className="text-ink-muted">{b.use}</span>
            </li>
          ))}
        </ul>
      </Block>

      <Block id="motion" title="Motion" lead="Three durations and two easings. Motion shows a change of state and nothing else. With reduced motion switched on, everything rests.">
        <ul className="grid gap-x-8 md:grid-cols-3">
          {MOTION.map((m) => (
            <li key={m.name} className="ruled py-3">
              <p className="font-medium">{m.name} <span className="figure text-small text-ink-muted">{m.value}</span></p>
              <p className="text-small text-ink-muted">{m.use}</p>
            </li>
          ))}
        </ul>
        <p className="mt-3 text-small text-ink-muted">Easing: an exponential ease-out, <span className="figure">cubic-bezier(0.16, 1, 0.3, 1)</span>, for things that arrive; a standard curve, <span className="figure">cubic-bezier(0.2, 0, 0, 1)</span>, for colour.</p>
        <div className="mt-4 flex flex-wrap items-center gap-3">
          <button type="button" className={buttonPrimary}>The main action</button>
          <button type="button" className={buttonSecondary}>Every other action</button>
          <span className="text-small text-ink-muted">Point at a button and it steps up; press and it steps down.</span>
        </div>
      </Block>

      <Block id="icons" title="The small icons" lead="Six lucide icons mark what kind of fact a line holds. They sit beside the words, never in their place.">
        <ul className="flex flex-wrap gap-x-6 gap-y-2">
          {([[Star, "Rating"], [Tag, "Price"], [Clock, "Hours"], [MapPin, "Distance"], [Heart, "What people love"], [MessageCircle, "What they complain about"]] as const).map(([Icon, word]) => (
            <li key={word} className="inline-flex items-center gap-1.5">
              <Icon aria-hidden="true" className="size-4 text-ink-muted" strokeWidth={1.75} />
              {word}
            </li>
          ))}
        </ul>
      </Block>

      <Block id="voice" title="Voice and tone" lead="A plain-spoken local advisor. It says how sure it is, names what it does not know, and is fair to every shop it names.">
        <ul>
          {VOICE.map((v) => (
            <li key={v.rule} className="ruled grid gap-x-6 gap-y-1 py-3 md:grid-cols-[14rem_1fr]">
              <p className="font-medium">{v.rule}</p>
              <div className="min-w-0">
                <p className="inline-flex items-start gap-2">
                  <Check aria-hidden="true" className="mt-1 size-4 shrink-0" />
                  <span><span className="sr-only">Say: </span>{v.say}</span>
                </p>
                <p className="mt-1 flex items-start gap-2 text-ink-muted">
                  <X aria-hidden="true" className="mt-1 size-4 shrink-0" />
                  <span><span className="sr-only">Not: </span><span className="line-through decoration-rule-strong">{v.not}</span></span>
                </p>
              </div>
            </li>
          ))}
        </ul>
        <p className="mt-3 text-small text-ink-muted">Sentences stay under 20 words. No marketing terms outside the marketers’ block. Signs and captions never name a rival.</p>
      </Block>
    </div>
  );
}
