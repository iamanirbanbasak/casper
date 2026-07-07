import type { ReportModel } from "@/lib/types";
import { Card, CardContent } from "@/components/ui/card";
import { pct, gradeTone } from "@/lib/format";
import { cn } from "@/lib/utils";

const GRADE_COLOR: Record<string, string> = {
  good: "text-good",
  warning: "text-warning",
  serious: "text-serious",
  critical: "text-critical",
  neutral: "text-muted-foreground",
};

export function GradeHero({ report }: { report: ReportModel }) {
  const tone = gradeTone(report.grade);
  const sev = report.stats.severity_totals || {};
  return (
    <Card>
      <CardContent className="flex flex-col gap-6 p-6 sm:flex-row sm:items-center">
        <div className="flex items-center gap-4">
          {/* Hero figure — a number, not a chart (per the dataviz form heuristic). */}
          <div className={cn("text-7xl font-semibold leading-none tracking-tight", GRADE_COLOR[tone])}>
            {report.grade}
          </div>
          <div className="text-sm text-muted-foreground">
            <div className="font-medium text-foreground">Reliability grade</div>
            <div>tested against {report.stats.total} scenarios</div>
          </div>
        </div>
        <div className="grid flex-1 grid-cols-2 gap-3 sm:grid-cols-4">
          <MiniStat label="Passed" value={report.stats.passed} tone="text-good" />
          <MiniStat label="Failed" value={report.stats.failed} tone="text-critical" />
          <MiniStat label="Pass rate" value={pct(report.stats.pass_rate)} />
          <MiniStat label="Critical" value={sev.critical ?? 0} tone={sev.critical ? "text-critical" : ""} />
        </div>
      </CardContent>
    </Card>
  );
}

function MiniStat({ label, value, tone }: { label: string; value: string | number; tone?: string }) {
  return (
    <div className="rounded-lg border bg-background/50 p-3">
      <div className="text-xs text-muted-foreground">{label}</div>
      <div className={cn("mt-0.5 text-2xl font-semibold tabular-nums", tone)}>{value}</div>
    </div>
  );
}
