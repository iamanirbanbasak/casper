import { Check, Loader2, CircleDashed, XCircle } from "lucide-react";
import { cn } from "@/lib/utils";
import { stageLabel } from "@/lib/format";

const ORDER = ["generating", "simulating", "aggregating", "complete"];

export function StageTimeline({ stage }: { stage: string }) {
  const failed = stage === "failed";
  const currentIdx = ORDER.indexOf(stage === "reporting" ? "aggregating" : stage);

  return (
    <ol className="flex flex-wrap items-center gap-x-2 gap-y-3">
      {ORDER.map((s, i) => {
        const done = currentIdx > i || stage === "complete";
        const active = currentIdx === i && stage !== "complete";
        const Icon = done ? Check : active ? Loader2 : CircleDashed;
        return (
          <li key={s} className="flex items-center gap-2">
            <div
              className={cn(
                "flex h-7 w-7 items-center justify-center rounded-full border",
                done && "border-good/40 bg-good/10 text-good",
                active && "border-primary bg-primary/10 text-primary",
                !done && !active && "border-border text-muted-foreground",
              )}
            >
              <Icon className={cn("h-4 w-4", active && "animate-spin")} />
            </div>
            <span
              className={cn(
                "text-sm",
                active ? "font-medium text-foreground" : "text-muted-foreground",
              )}
            >
              {stageLabel(s)}
            </span>
            {i < ORDER.length - 1 && (
              <div className={cn("h-px w-6", done ? "bg-good/40" : "bg-border")} />
            )}
          </li>
        );
      })}
      {failed && (
        <li className="flex items-center gap-2 text-critical">
          <XCircle className="h-4 w-4" />
          <span className="text-sm font-medium">Failed</span>
        </li>
      )}
    </ol>
  );
}
