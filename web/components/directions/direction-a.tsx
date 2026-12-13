// Direction A, "Corner advisor": design-system/block-scout/MASTER.md (ui-ux-pro-max).
// Warm cream ground, white cards with soft shadows, orange for emphasis, blue for actions and links,
// Outfit headings over Work Sans.
import {
  ArrowRight,
  CalendarDays,
  CircleCheck,
  ClipboardCheck,
  Heart,
  MapPin,
  MessageCircle,
  Moon,
  Quote,
  Star,
  Tag,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Card } from "@/components/ui/card";
import { CopyButton, Dots } from "@/components/directions/shared";
import { count, money, monthLabel, sentenceCase, type DirectionContent } from "@/lib/sample";

const card =
  "gap-0 rounded-(--d-card-radius) p-6 text-base ring-0 [box-shadow:var(--d-shadow-md)] sm:p-7";
const h3 = "d-display text-[1.375rem] leading-snug font-semibold text-balance";
const primaryButton =
  "inline-flex h-11 cursor-pointer items-center gap-2 rounded-(--d-control-radius) bg-accent px-6 font-semibold text-accent-foreground transition-[opacity,transform] duration-200 hover:-translate-y-px hover:opacity-90 active:translate-y-0";
const secondaryButton =
  "inline-flex h-11 cursor-pointer items-center gap-2 rounded-(--d-control-radius) border-2 border-primary bg-transparent px-5 font-semibold text-foreground transition-colors duration-200 hover:bg-muted";
const link =
  "font-medium text-accent underline decoration-accent/40 underline-offset-4 transition-colors duration-200 hover:decoration-accent";

export function DirectionA({ content: c, anchor = "a" }: { content: DirectionContent; anchor?: string }) {
  const first = c.reason.proof.counts[0];
  return (
    <div className="grid gap-5">
      {/* verdict */}
      <Card className={card}>
        <p className="text-muted-foreground">{c.question}</p>
        <div className="mt-4 flex items-start gap-4">
          <span className="mt-1 grid size-11 shrink-0 place-items-center rounded-full bg-primary text-primary-foreground">
            <CircleCheck aria-hidden="true" className="size-6" />
          </span>
          <p className="d-display text-[1.75rem] leading-[1.15] font-semibold text-balance sm:text-[2.125rem]">
            {c.verdictSentence}
          </p>
        </div>
        <div className="mt-5 flex flex-wrap items-center gap-x-3 gap-y-2 rounded-(--d-control-radius) bg-muted px-4 py-3">
          <Badge className="h-7 rounded-full bg-card px-3 text-sm font-semibold text-foreground [box-shadow:var(--d-shadow-sm)]">
            {c.confidenceWords}
          </Badge>
          <p className="text-muted-foreground">{c.confidenceReason}</p>
        </div>
        <div className="mt-6">
          <a href={`#${anchor}-reason`} className={primaryButton}>
            See the three reasons
            <ArrowRight aria-hidden="true" className="size-4" />
          </a>
        </div>
      </Card>

      {/* one reason */}
      <Card id={`${anchor}-reason`} className={`${card} scroll-mt-6`}>
        <h3 className={h3}>{c.reason.headline}</h3>
        <div className="mt-5 flex flex-wrap items-center gap-x-5 gap-y-3">
          <Dots
            filled={first.value}
            total={first.out_of ?? first.value}
            label={first.text}
            className="grid w-fit grid-cols-10 gap-1.5"
            dotClassName="size-3.5 rounded-full bg-(--bar-rest)/45"
            filledClassName="size-3.5 rounded-full bg-primary"
          />
          <p className="d-display max-w-[22ch] text-lg leading-snug font-medium">
            {sentenceCase(c.reason.number_phrase)}
          </p>
        </div>
        <p className="mt-4 max-w-[60ch] leading-relaxed">{c.reason.meaning}</p>
        <div className="mt-5 border-t border-border pt-4">
          <p className="text-sm font-semibold text-muted-foreground">Proof</p>
          <p className="mt-1 text-muted-foreground">{c.reason.proof.summary}</p>
          <ul className="mt-3 grid gap-2">
            {c.reason.proof.counts.map((x) => (
              <li key={x.text} className="flex gap-2.5">
                <CircleCheck aria-hidden="true" className="mt-1 size-4 shrink-0 text-(--primary-text)" />
                <span>{x.text}</span>
              </li>
            ))}
          </ul>
          <p className="mt-4 flex flex-wrap gap-x-4 gap-y-1 text-sm">
            {c.reason.proof.sources.map((s) => (
              <a key={s.url} href={s.url} className={link} target="_blank" rel="noreferrer">
                {s.title}
              </a>
            ))}
          </p>
        </div>
      </Card>

      {/* one rival */}
      <Card className={card}>
        <div className="flex flex-wrap items-start justify-between gap-3">
          <h3 className={h3}>{c.rival.name}</h3>
          {c.rivalGroup ? (
            <Badge className="h-7 rounded-full bg-muted px-3 text-sm font-medium text-foreground">
              {c.rivalGroup.label}
            </Badge>
          ) : null}
        </div>
        <ul className="mt-3 flex flex-wrap gap-x-5 gap-y-2 text-muted-foreground">
          <li className="flex items-start gap-1.5">
            <Star aria-hidden="true" className="mt-1 size-4 shrink-0 fill-primary text-primary" />
            <span>
              <span className="font-semibold text-foreground">{c.rival.stars}</span> stars from{" "}
              {count(c.rival.reviews ?? 0)} Google reviews
            </span>
          </li>
          {c.rival.price ? (
            <li className="flex items-center gap-1.5">
              <Tag aria-hidden="true" className="size-4" />
              {c.rival.price}
            </li>
          ) : null}
          {c.rival.open_late ? (
            <li className="flex items-center gap-1.5">
              <Moon aria-hidden="true" className="size-4" />
              Open late
            </li>
          ) : null}
          {c.rival.distance_text ? (
            <li className="flex items-center gap-1.5">
              <MapPin aria-hidden="true" className="size-4" />
              {c.rival.distance_text}
            </li>
          ) : null}
        </ul>
        <div className="mt-5 grid gap-5 sm:grid-cols-2">
          <div>
            <p className="flex items-center gap-2 font-semibold">
              <Heart aria-hidden="true" className="size-4 text-(--primary-text)" />
              What people love
            </p>
            <ul className="mt-2 grid list-disc gap-1.5 pl-5 marker:text-primary">
              {c.rival.loves.map((x) => (
                <li key={x}>{sentenceCase(x)}</li>
              ))}
            </ul>
          </div>
          <div>
            <p className="flex items-center gap-2 font-semibold">
              <MessageCircle aria-hidden="true" className="size-4 text-muted-foreground" />
              What they complain about
            </p>
            <ul className="mt-2 grid list-disc gap-1.5 pl-5 marker:text-muted-foreground">
              {c.rival.complaints.map((x) => (
                <li key={x}>{sentenceCase(x)}</li>
              ))}
            </ul>
          </div>
        </div>
        <p className="mt-5 rounded-(--d-control-radius) bg-muted px-4 py-3 text-muted-foreground">
          <span className="font-semibold text-foreground">Lately. </span>
          {c.rival.status_plain}
        </p>
      </Card>

      {/* a quote */}
      <Card className={card}>
        <span className="grid size-10 place-items-center rounded-full bg-muted text-(--primary-text)">
          <Quote aria-hidden="true" className="size-5" />
        </span>
        <blockquote className="d-display mt-4 text-[1.375rem] leading-snug font-medium text-pretty">
          “{c.quote.text}”
        </blockquote>
        <p className="mt-4 flex flex-wrap items-center gap-x-2 gap-y-1 text-muted-foreground">
          <span className="font-semibold text-foreground">{c.quote.rival}</span>
          <span aria-hidden="true">·</span>
          {c.quote.source} review, {monthLabel(c.quote.month)}
          {c.quote.sentiment === "con" ? (
            <Badge className="ml-1 h-6 rounded-full bg-muted px-2.5 text-sm font-medium text-foreground">
              A complaint
            </Badge>
          ) : null}
        </p>
      </Card>

      {/* price bars */}
      <Card className={card}>
        <h3 className={h3}>{c.price.sentence}</h3>
        <div className="mt-6 grid gap-4">
          {c.priceRows.map((row) => (
            <div key={row.name}>
              <div className="flex items-baseline justify-between gap-3">
                <p className={row.ours ? "font-semibold" : ""}>
                  {row.name}
                  {row.fromDeliveryApp ? (
                    <span className="text-sm text-muted-foreground"> · delivery app</span>
                  ) : null}
                </p>
                <p className={`d-display tabular-nums ${row.ours ? "text-lg font-semibold" : "font-medium"}`}>
                  {money(row.price)}
                </p>
              </div>
              <div className="relative mt-1.5 h-3.5 rounded-full bg-muted">
                <div
                  className={`h-full rounded-full ${row.ours ? "bg-primary" : "bg-(--bar-rest)"} ${row.fromDeliveryApp ? "d-hatch" : ""}`}
                  style={{ width: `${(row.price / c.priceMax) * 100}%` }}
                />
                <span
                  aria-hidden="true"
                  className="absolute -top-1 -bottom-1 w-0.5 rounded-full bg-accent"
                  style={{ left: `${(c.price.typical_price / c.priceMax) * 100}%` }}
                />
              </div>
            </div>
          ))}
        </div>
        <p className="mt-4 flex items-center gap-2 text-sm text-muted-foreground">
          <span aria-hidden="true" className="h-4 w-0.5 rounded-full bg-accent" />
          Typical price here: {money(c.price.typical_price)} for a {c.price.item}
        </p>
        {c.price.caveat ? <p className="mt-4 text-muted-foreground">{c.price.caveat}</p> : null}
        <p className="mt-3 flex gap-2.5 rounded-(--d-control-radius) bg-muted px-4 py-3">
          <ClipboardCheck aria-hidden="true" className="mt-0.5 size-5 shrink-0 text-(--primary-text)" />
          <span>
            <span className="font-semibold">To do. </span>
            {c.price.to_do}
          </span>
        </p>
      </Card>

      {/* a caption */}
      <Card className={card}>
        <div className="flex flex-wrap items-start justify-between gap-3">
          <h3 className={h3}>{c.caption.title}</h3>
          <Badge className="h-7 rounded-full bg-muted px-3 text-sm font-medium text-foreground">
            <CalendarDays aria-hidden="true" data-icon="inline-start" />
            {c.caption.when}
          </Badge>
        </div>
        <p className="mt-4 rounded-(--d-card-radius) bg-muted px-5 py-4 text-lg leading-relaxed">
          {c.caption.caption}
        </p>
        <div className="mt-4 flex flex-wrap items-center justify-between gap-4">
          <p className="text-muted-foreground">
            <span className="font-semibold text-foreground">Sign for the counter: </span>
            {c.caption.sign}
          </p>
          <CopyButton text={c.caption.caption} className={secondaryButton} />
        </div>
      </Card>
    </div>
  );
}
