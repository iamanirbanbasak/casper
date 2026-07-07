import { AlertTriangle, ShieldAlert, TriangleAlert, Info } from "lucide-react";
import type { ReportSection } from "@/lib/types";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { pct, titleCase } from "@/lib/format";

// Severity uses the fixed STATUS palette (never the categorical series) + icon + label.
const SEVERITY_ORDER = ["critical", "high", "medium", "low"] as const;
const SEV_META: Record<string, { color: string; icon: React.ReactNode; label: string }> = {
  critical: { color: "var(--critical)", icon: <ShieldAlert className="h-4 w-4 text-critical" />, label: "Critical" },
  high: { color: "var(--serious)", icon: <TriangleAlert className="h-4 w-4 text-serious" />, label: "High" },
  medium: { color: "var(--warning)", icon: <AlertTriangle className="h-4 w-4 text-warning" />, label: "Medium" },
  low: { color: "var(--good)", icon: <Info className="h-4 w-4 text-good" />, label: "Low" },
};

/** Failures by severity — horizontal bars, status colors, direct value labels. */
export function SeverityChart({ totals }: { totals: Record<string, number> }) {
  const rows = SEVERITY_ORDER.map((s) => ({ sev: s, count: totals[s] ?? 0 }));
  const max = Math.max(1, ...rows.map((r) => r.count));
  const any = rows.some((r) => r.count > 0);

  return (
    <Card>
      <CardHeader className="pb-2">
        <CardTitle className="text-base">Failures by severity</CardTitle>
      </CardHeader>
      <CardContent className="space-y-2.5">
        {!any && <p className="text-sm text-muted-foreground">No failures — clean run.</p>}
        {any &&
          rows.map((r) => {
            const meta = SEV_META[r.sev];
            return (
              <div key={r.sev} className="flex items-center gap-3">
                <div className="flex w-24 shrink-0 items-center gap-1.5 text-sm">
                  {meta.icon}
                  {meta.label}
                </div>
                <div className="h-4 flex-1 overflow-hidden rounded-[4px] bg-muted">
                  <div
                    className="h-full rounded-[4px]"
                    style={{ width: `${(r.count / max) * 100}%`, backgroundColor: `hsl(${meta.color})` }}
                  />
                </div>
                <div className="w-8 shrink-0 text-right text-sm tabular-nums text-muted-foreground">
                  {r.count}
                </div>
              </div>
            );
          })}
      </CardContent>
    </Card>
  );
}

/** Pass rate by category — single-hue bars, worst first, direct % + count labels. */
export function CategoryChart({ sections }: { sections: ReportSection[] }) {
  const rows = [...sections].sort((a, b) => a.pass_rate - b.pass_rate);
  return (
    <Card>
      <CardHeader className="pb-2">
        <CardTitle className="text-base">Pass rate by category</CardTitle>
      </CardHeader>
      <CardContent className="space-y-2.5">
        {rows.map((s) => (
          <div key={s.category} className="flex items-center gap-3">
            <div className="w-40 shrink-0 truncate text-sm" title={s.title}>
              {titleCase(s.title)}
            </div>
            <div className="h-4 flex-1 overflow-hidden rounded-[4px] bg-muted">
              <div
                className="h-full rounded-[4px]"
                style={{ width: `${s.pass_rate * 100}%`, backgroundColor: "var(--series-1)" }}
              />
            </div>
            <div className="w-20 shrink-0 text-right text-sm tabular-nums text-muted-foreground">
              {pct(s.pass_rate)}{" "}
              <span className="text-xs">
                ({s.passed}/{s.total})
              </span>
            </div>
          </div>
        ))}
      </CardContent>
    </Card>
  );
}
