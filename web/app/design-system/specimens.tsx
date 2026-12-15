"use client";

// The specimens of /design-system that hold state: the two comboboxes of "Try your own idea".
import { useState } from "react";
import { Blank } from "@/components/home/start";

export function ComboSpecimen({ kinds, areas }: { kinds: string[]; areas: string[] }) {
  const [kind, setKind] = useState("");
  const [area, setArea] = useState(areas[0] ?? "");
  return (
    <div className="flex flex-col gap-3 sm:flex-row sm:flex-wrap">
      <Blank name="Kind of shop" value={kind} onChange={setKind} options={kinds} placeholder={`for example, ${kinds[0] ?? "coffee"}`} className="w-full sm:w-72" />
      <Blank name="Neighborhood" value={area} onChange={setArea} options={areas} placeholder="for example, Ballard" className="w-full sm:w-72" />
    </div>
  );
}
