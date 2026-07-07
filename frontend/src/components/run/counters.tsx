import { Gauge, CheckCircle2, XCircle, Activity } from "lucide-react";
import type { RunCounters } from "@/lib/types";
import { Card, CardContent } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";

function Stat({
  label,
  value,
  sub,
  icon,
  tone,
}: {
  label: string;
  value: string | number;
  sub?: string;
  icon: React.ReactNode;
  tone?: string;
}) {
  return (
    <Card>
      <CardContent className="flex items-center gap-3 p-4">
        <div className="text-muted-foreground">{icon}</div>
        <div>
          <div className="text-xs text-muted-foreground">{label}</div>
          <div className={"text-xl font-semibold tabular-nums " + (tone ?? "")}>{value}</div>
          {sub && <div className="text-xs text-muted-foreground">{sub}</div>}
        </div>
      </CardContent>
    </Card>
  );
}

export function CountersGrid({ counters, elapsed }: { counters: RunCounters; elapsed: string }) {
  const s = counters.scenarios;
  const done = s.done + s.failed;
  const progress = s.total ? Math.round((done / s.total) * 100) : 0;

  return (
    <div className="space-y-4">
      {s.total > 0 && (
        <div className="space-y-1.5">
          <div className="flex justify-between text-sm">
            <span className="text-muted-foreground">
              {done}/{s.total} scenarios processed
            </span>
            <span className="tabular-nums text-muted-foreground">{progress}%</span>
          </div>
          <Progress value={progress} />
        </div>
      )}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <Stat
          label="Running now"
          value={s.running}
          sub={`peak ${counters.peak_concurrency} (throttle)`}
          icon={<Activity className="h-5 w-5" />}
        />
        <Stat
          label="Passed"
          value={counters.verdicts.passed}
          icon={<CheckCircle2 className="h-5 w-5 text-good" />}
          tone="text-good"
        />
        <Stat
          label="Failed"
          value={counters.verdicts.failed}
          icon={<XCircle className="h-5 w-5 text-critical" />}
          tone="text-critical"
        />
        <Stat label="Elapsed" value={elapsed} icon={<Gauge className="h-5 w-5" />} />
      </div>
    </div>
  );
}
