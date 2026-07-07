import type { ReportSection } from "@/lib/types";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { FailureRow } from "@/components/report/failure-row";
import { pct, titleCase } from "@/lib/format";

export function SectionDetail({ runId, sections }: { runId: string; sections: ReportSection[] }) {
  const ordered = [...sections].sort((a, b) => a.pass_rate - b.pass_rate);
  return (
    <div className="space-y-4">
      {ordered.map((s) => (
        <Card key={s.category}>
          <CardHeader className="pb-3">
            <CardTitle className="flex flex-wrap items-center justify-between gap-2 text-base">
              <span>{titleCase(s.title)}</span>
              <Badge variant={s.pass_rate >= 0.9 ? "good" : s.pass_rate >= 0.6 ? "warning" : "critical"}>
                {pct(s.pass_rate)} pass · {s.passed}/{s.total}
              </Badge>
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            {s.summary && <p className="text-sm">{s.summary}</p>}
            {s.key_findings.length > 0 && (
              <ul className="list-disc space-y-0.5 pl-5 text-sm text-muted-foreground">
                {s.key_findings.map((f, i) => (
                  <li key={i}>{f}</li>
                ))}
              </ul>
            )}
            {s.recommendation && (
              <p className="text-sm">
                <span className="font-medium">Recommendation: </span>
                {s.recommendation}
              </p>
            )}
            {s.top_failures.length > 0 && (
              <div className="space-y-2 pt-1">
                <div className="text-xs font-medium uppercase text-muted-foreground">
                  Top failures ({s.top_failures.length})
                </div>
                {s.top_failures.map((f, i) => (
                  <FailureRow key={i} runId={runId} category={s.category} item={f} />
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      ))}
    </div>
  );
}
