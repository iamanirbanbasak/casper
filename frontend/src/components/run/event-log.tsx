"use client";

import { useMemo, useState } from "react";
import {
  CheckCircle2,
  XCircle,
  AlertTriangle,
  Flag,
  Layers,
  Circle,
} from "lucide-react";
import type { RunEvent } from "@/lib/types";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { titleCase } from "@/lib/format";

type Filter = "all" | "verdict" | "error" | "stage";

function describe(e: RunEvent): { icon: React.ReactNode; text: string; tone: string } {
  switch (e.type) {
    case "verdict":
      return e.passed
        ? { icon: <CheckCircle2 className="h-4 w-4 text-good" />, text: `Passed — ${titleCase(e.category ?? "")}`, tone: "" }
        : { icon: <XCircle className="h-4 w-4 text-critical" />, text: `Failed — ${titleCase(e.category ?? "")}`, tone: "text-critical" };
    case "error":
      return { icon: <AlertTriangle className="h-4 w-4 text-warning" />, text: `Scenario error: ${e.error ?? "unknown"}`, tone: "text-warning" };
    case "stage":
      return { icon: <Layers className="h-4 w-4 text-primary" />, text: `Stage → ${titleCase(e.stage ?? "")}`, tone: "text-primary" };
    case "generated":
      return { icon: <Flag className="h-4 w-4 text-primary" />, text: `Generated ${e.total} scenarios`, tone: "" };
    case "complete":
      return { icon: <CheckCircle2 className="h-4 w-4 text-good" />, text: `Run complete — grade ${e.grade ?? "?"}`, tone: "text-good" };
    default:
      return { icon: <Circle className="h-4 w-4 text-muted-foreground" />, text: e.type, tone: "" };
  }
}

const FILTERS: { key: Filter; label: string; match: (e: RunEvent) => boolean }[] = [
  { key: "all", label: "All", match: () => true },
  { key: "verdict", label: "Verdicts", match: (e) => e.type === "verdict" || e.type === "complete" },
  { key: "error", label: "Errors", match: (e) => e.type === "error" },
  { key: "stage", label: "Stages", match: (e) => e.type === "stage" || e.type === "generated" },
];

export function EventLog({ events, connected }: { events: RunEvent[]; connected: boolean }) {
  const [filter, setFilter] = useState<Filter>("all");
  const matcher = FILTERS.find((f) => f.key === filter)!.match;
  const shown = useMemo(() => [...events].reverse().filter(matcher), [events, matcher]);

  return (
    <Card>
      <CardHeader className="flex-row items-center justify-between space-y-0 pb-3">
        <CardTitle className="flex items-center gap-2 text-base">
          Activity
          <span
            className={cn(
              "inline-block h-2 w-2 rounded-full",
              connected ? "bg-good animate-pulse" : "bg-muted-foreground",
            )}
            title={connected ? "Live" : "Reconnecting…"}
          />
        </CardTitle>
        <div className="flex gap-1">
          {FILTERS.map((f) => (
            <Button
              key={f.key}
              size="sm"
              variant={filter === f.key ? "secondary" : "ghost"}
              onClick={() => setFilter(f.key)}
            >
              {f.label}
            </Button>
          ))}
        </div>
      </CardHeader>
      <CardContent className="pt-0">
        <ScrollArea className="h-80 pr-3">
          {shown.length === 0 ? (
            <p className="py-8 text-center text-sm text-muted-foreground">
              {connected ? "Waiting for the first events…" : "No events yet."}
            </p>
          ) : (
            <ul className="space-y-1.5">
              {shown.map((e) => {
                const d = describe(e);
                return (
                  <li
                    key={e.seq}
                    className="flex items-center gap-2.5 rounded-md px-2 py-1.5 text-sm hover:bg-accent"
                  >
                    <span className="shrink-0">{d.icon}</span>
                    <span className={cn("flex-1", d.tone)}>{d.text}</span>
                    <span className="shrink-0 tabular-nums text-xs text-muted-foreground">
                      #{e.seq}
                    </span>
                  </li>
                );
              })}
            </ul>
          )}
        </ScrollArea>
      </CardContent>
    </Card>
  );
}
