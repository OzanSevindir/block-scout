// Direction B, "Survey sheet": design-system/block-scout/direction-b.md (taste-skill).
// Cool grey sheet, near-black ink, one cobalt accent. Flat cards with hairlines, Funnel Display at
// weight 400 with tight tracking, Funnel Sans for reading, DM Mono only for the column of prices.
import { ArrowRight } from "lucide-react";
import { Card } from "@/components/ui/card";
import { CopyButton, Dots } from "@/components/directions/shared";
import { count, money, monthLabel, sentenceCase, type DirectionContent } from "@/lib/sample";

const card =
  "gap-0 rounded-(--d-card-radius) border border-border bg-card p-6 text-base leading-6 shadow-none ring-0 sm:p-8";
const h3 = "d-display text-2xl leading-[1.2] font-normal tracking-[-0.03em] text-balance";
const label = "text-[13px] leading-5 font-medium text-muted-foreground";
const row = "border-t border-border py-3";
const primaryButton =
  "inline-flex h-11 cursor-pointer items-center gap-2 rounded-(--d-control-radius) bg-primary px-6 font-medium text-primary-foreground transition-transform duration-150 hover:-translate-y-px active:translate-y-px";
const secondaryButton =
  "inline-flex h-11 cursor-pointer items-center gap-2 rounded-(--d-control-radius) border border-(--line-strong) bg-background px-6 font-medium text-foreground transition-transform duration-150 hover:-translate-y-px active:translate-y-px";
const link =
  "underline decoration-(--line-strong) underline-offset-4 transition-colors duration-150 hover:decoration-foreground";

export function DirectionB({ content: c, anchor = "b" }: { content: DirectionContent; anchor?: string }) {
  const first = c.reason.proof.counts[0];
  return (
    <div className="grid gap-6">
      {/* verdict */}
      <Card className={card}>
        <p className="text-lg leading-7">{c.question}</p>
        <p className="d-display mt-3 text-[2.125rem] leading-[1.06] font-normal tracking-[-0.04em] text-balance sm:text-[2.75rem]">
          {c.verdictSentence}
        </p>
        <dl className="mt-8">
          <div className={`${row} grid gap-x-6 gap-y-1 sm:grid-cols-[9rem_1fr]`}>
            <dt className={label}>How sure we are</dt>
            <dd>
              <span className="font-medium">{c.confidenceWords}. </span>
              {c.confidenceReason}
            </dd>
          </div>
        </dl>
        <div className="mt-5">
          <a href={`#${anchor}-reason`} className={primaryButton}>
            See the three reasons
            <ArrowRight aria-hidden="true" className="size-4" />
          </a>
        </div>
      </Card>

      {/* one reason */}
      <Card id={`${anchor}-reason`} className={`${card} scroll-mt-6`}>
        <h3 className={h3}>{c.reason.headline}</h3>
        <div className="mt-6 flex flex-wrap items-center gap-x-6 gap-y-4">
          <Dots
            filled={first.value}
            total={first.out_of ?? first.value}
            label={first.text}
            className="grid w-fit grid-cols-10 gap-1.5"
            dotClassName="size-3.5 rounded-[3px] bg-(--bar-rest)"
            filledClassName="size-3.5 rounded-[3px] bg-primary"
          />
          <p className="max-w-[24ch] text-lg leading-7 font-medium">{sentenceCase(c.reason.number_phrase)}</p>
        </div>
        <p className="mt-5 max-w-[60ch]">{c.reason.meaning}</p>
        <div className="mt-8">
          <p className={label}>Proof</p>
          <p className="mt-1 mb-3">{c.reason.proof.summary}</p>
          <ul>
            {c.reason.proof.counts.map((x) => (
              <li key={x.text} className={row}>
                {x.text}
              </li>
            ))}
            <li className={`${row} flex flex-wrap gap-x-5 gap-y-1 pb-0`}>
              {c.reason.proof.sources.map((s) => (
                <a key={s.url} href={s.url} className={link} target="_blank" rel="noreferrer">
                  {s.title}
                </a>
              ))}
            </li>
          </ul>
        </div>
      </Card>

      {/* one rival */}
      <Card className={card}>
        <h3 className={h3}>{c.rival.name}</h3>
        {c.rivalGroup ? <p className="mt-1">{c.rivalGroup.label}</p> : null}
        <dl className="mt-6">
          <div className={`${row} flex items-baseline justify-between gap-6`}>
            <dt className={label}>Rating</dt>
            <dd className="text-right">
              <span className="font-medium">{c.rival.stars}</span> stars from {count(c.rival.reviews ?? 0)} Google reviews
            </dd>
          </div>
          {c.rival.price ? (
            <div className={`${row} flex items-baseline justify-between gap-6`}>
              <dt className={label}>Price</dt>
              <dd className="text-right">{c.rival.price}</dd>
            </div>
          ) : null}
          <div className={`${row} flex items-baseline justify-between gap-6`}>
            <dt className={label}>Hours</dt>
            <dd className="text-right">{c.rival.open_late ? "Open late" : "Closes by 10 PM"}</dd>
          </div>
          {c.rival.distance_text ? (
            <div className={`${row} flex items-baseline justify-between gap-6`}>
              <dt className={label}>Distance</dt>
              <dd className="text-right">{c.rival.distance_text}</dd>
            </div>
          ) : null}
        </dl>
        <div className="grid gap-x-8 border-t border-border sm:grid-cols-2">
          <div className="py-4">
            <p className={label}>What people love</p>
            <ul className="mt-2 grid gap-1.5">
              {c.rival.loves.map((x) => (
                <li key={x}>{sentenceCase(x)}</li>
              ))}
            </ul>
          </div>
          <div className="border-t border-border py-4 sm:border-t-0">
            <p className={label}>What they complain about</p>
            <ul className="mt-2 grid gap-1.5">
              {c.rival.complaints.map((x) => (
                <li key={x}>{sentenceCase(x)}</li>
              ))}
            </ul>
          </div>
        </div>
        <div className={`${row} grid gap-x-6 gap-y-1 pb-0 sm:grid-cols-[9rem_1fr]`}>
          <p className={label}>Lately</p>
          <p>{c.rival.status_plain}</p>
        </div>
      </Card>

      {/* a quote */}
      <Card className={card}>
        <blockquote className="d-display text-[1.75rem] leading-[1.15] font-normal tracking-[-0.03em] text-pretty">
          “{c.quote.text}”
        </blockquote>
        <p className={`${row} mt-8 flex flex-wrap gap-x-2 gap-y-1 pb-0`}>
          <span className="font-medium">{c.quote.rival}</span>
          <span aria-hidden="true">·</span>
          <span>
            {c.quote.source} review, {monthLabel(c.quote.month)}
          </span>
          {c.quote.sentiment === "con" ? (
            <>
              <span aria-hidden="true">·</span>
              <span>A complaint</span>
            </>
          ) : null}
        </p>
      </Card>

      {/* price bars */}
      <Card className={card}>
        <h3 className={h3}>{c.price.sentence}</h3>
        <div className="mt-6">
          {c.priceRows.map((r) => (
            <div key={r.name} className={row}>
              <div className="flex items-baseline justify-between gap-4">
                <p className={r.ours ? "font-medium" : ""}>
                  {r.name}
                  {r.fromDeliveryApp ? <span className="text-muted-foreground"> · delivery app</span> : null}
                </p>
                <p className={`d-mono ${r.ours ? "font-medium" : ""}`}>{money(r.price)}</p>
              </div>
              <div className="relative mt-2 h-2">
                <div
                  className={`h-full rounded-[2px] ${r.ours ? "bg-primary" : "bg-(--bar-rest)"} ${r.fromDeliveryApp ? "d-hatch" : ""}`}
                  style={{ width: `${(r.price / c.priceMax) * 100}%` }}
                />
                <span
                  aria-hidden="true"
                  className="absolute -top-1.5 -bottom-1.5 w-px bg-foreground"
                  style={{ left: `${(c.price.typical_price / c.priceMax) * 100}%` }}
                />
              </div>
            </div>
          ))}
          <p className={`${row} flex items-center gap-2.5`}>
            <span aria-hidden="true" className="h-4 w-px bg-foreground" />
            <span>
              Typical price here: {money(c.price.typical_price)} for a {c.price.item}
            </span>
          </p>
          {c.price.caveat ? <p className={row}>{c.price.caveat}</p> : null}
          <div className={`${row} grid gap-x-6 gap-y-1 pb-0 sm:grid-cols-[9rem_1fr]`}>
            <p className={label}>To do</p>
            <p>{c.price.to_do}</p>
          </div>
        </div>
      </Card>

      {/* a caption */}
      <Card className={card}>
        <h3 className={h3}>{c.caption.title}</h3>
        <p className="mt-5 max-w-[52ch] text-lg leading-7">{c.caption.caption}</p>
        <dl className="mt-6">
          <div className={`${row} grid gap-x-6 gap-y-1 sm:grid-cols-[9rem_1fr]`}>
            <dt className={label}>When</dt>
            <dd>{c.caption.when}</dd>
          </div>
          <div className={`${row} grid gap-x-6 gap-y-1 sm:grid-cols-[9rem_1fr]`}>
            <dt className={label}>Sign for the counter</dt>
            <dd>{c.caption.sign}</dd>
          </div>
        </dl>
        <div className="mt-3">
          <CopyButton text={c.caption.caption} className={secondaryButton} />
        </div>
      </Card>
    </div>
  );
}
