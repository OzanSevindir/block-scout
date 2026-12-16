// The two proof chips of Home's stage: half outside its top left corner, the four groups of shops as their marks
// with the number of shops in the area; under the answer's bottom edge, on the stage's right line, the heat scale
// with the week's busiest hour. Both stay 16 pixels or more clear of the question and the answer. Real text from
// the report, read after the answer; the drawings are decoration. Hidden on a phone, where the stage has no room
// for them.
import type { BusyHours, RivalGroup } from "@/lib/report";
import { BUSY_WORDS, busiestHour } from "@/lib/busy";
import { plural } from "@/lib/format";
import { ShopMark } from "@/components/market/markers";

const chip = "stage-chip absolute z-20 hidden h-8 items-center gap-2 rounded-chip border border-border-strong bg-page text-small font-medium whitespace-nowrap text-strong shadow-sm sm:inline-flex";

export function StageChips({ groups, shops, busy }: { groups: RivalGroup[]; shops: number; busy: BusyHours | null }) {
  const peak = busy?.available ? busiestHour(busy) : null;
  return (
    <>
      {/* the marks carry a two-pixel halo of their own, so the chip pads a little less on their side */}
      <p className={`${chip} stage-chip-a -top-4 -left-3 pr-3 pl-2.5 lg:-left-10`}>
        <span aria-hidden="true" className="inline-flex items-center">
          {groups.map((g) => (
            <ShopMark key={g.group} group={g.group} kind="read" />
          ))}
        </span>
        <span className="num">{plural(shops, "shop")}</span>
      </p>
      {peak ? (
        <p className={`${chip} stage-chip-b top-full -right-3 mt-7 px-3 lg:-right-8 lg:mt-12`}>
          {/* each step keeps its edge, as on the strip: the lightest would not show on white without it */}
          <span aria-hidden="true" className="inline-flex gap-0.5">
            {BUSY_WORDS.map((word, i) => (
              <span key={word} className="h-3.5 w-2.5 rounded-mark edge-in" style={{ background: `var(--heat-${i + 1})` }} />
            ))}
          </span>
          <span>
            <span className="font-normal text-muted">
              {BUSY_WORDS[5]}
              <span className="sr-only"> hour:</span>
            </span>{" "}
            {peak.day}, <span className="num">{peak.label}</span>
          </span>
        </p>
      ) : null}
    </>
  );
}
