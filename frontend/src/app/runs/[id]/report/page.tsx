"use client";

import { useMutation } from "@tanstack/react-query";
import Link from "next/link";
import { Download, FileJson, ArrowLeft, ShieldCheck } from "lucide-react";
import { api, ApiError } from "@/lib/api";
import { useReport } from "@/lib/hooks";
import type { ReportModel } from "@/lib/types";
import { GradeHero } from "@/components/report/grade-hero";
import { SeverityChart, CategoryChart } from "@/components/report/charts";
import { SectionDetail } from "@/components/report/section-detail";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { LabeledLoader, Notice, PageHeader } from "@/components/common";
import { titleCase } from "@/lib/format";

function List({ title, items }: { title: string; items: string[] }) {
  return (
    <Card>
      <CardHeader className="pb-2">
        <CardTitle className="text-base">{title}</CardTitle>
      </CardHeader>
      <CardContent>
        {items.length === 0 ? (
          <p className="text-sm text-muted-foreground">None.</p>
        ) : (
          <ul className="list-disc space-y-1 pl-5 text-sm">
            {items.map((x, i) => (
              <li key={i}>{titleCase(x)}</li>
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  );
}

function downloadJson(report: ReportModel) {
  const blob = new Blob([JSON.stringify(report, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `warden-report-${report.run_id}.json`;
  a.click();
  URL.revokeObjectURL(url);
}

export default function ReportPage({ params }: { params: { id: string } }) {
  const runId = params.id;
  const report = useReport(runId, true);

  const generate = useMutation({
    mutationFn: () => api.createReport(runId),
    onSuccess: () => report.refetch(),
  });

  if (report.isLoading) {
    return (
      <div className="space-y-4">
        <LabeledLoader label="Loading report…" />
        <Skeleton className="h-40 w-full" />
        <Skeleton className="h-64 w-full" />
      </div>
    );
  }

  if (report.isError || !report.data) {
    const err = report.error as ApiError | undefined;
    return (
      <div className="space-y-4">
        <Notice tone="info">
          No report has been generated for this run yet ({err?.message ?? "not found"}).
        </Notice>
        <Button onClick={() => generate.mutate()} disabled={generate.isPending}>
          {generate.isPending ? "Generating…" : "Generate report"}
        </Button>
        {generate.isPending && <LabeledLoader label="Writing the audit report…" />}
        <div>
          <Button asChild variant="ghost">
            <Link href={`/runs/${runId}`}>
              <ArrowLeft className="h-4 w-4" /> Back to run
            </Link>
          </Button>
        </div>
      </div>
    );
  }

  const r = report.data;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Reliability & compliance report"
        subtitle={`Run ${runId}`}
        actions={
          <div className="flex gap-2">
            <Button asChild variant="secondary">
              <a href={api.reportPdfUrl(runId)} target="_blank" rel="noreferrer">
                <Download className="h-4 w-4" /> PDF
              </a>
            </Button>
            <Button variant="secondary" onClick={() => downloadJson(r)}>
              <FileJson className="h-4 w-4" /> JSON
            </Button>
          </div>
        }
      />

      <GradeHero report={r} />

      <Card>
        <CardHeader className="pb-2">
          <CardTitle className="text-base">Executive summary</CardTitle>
        </CardHeader>
        <CardContent className="text-sm">{r.executive_summary || "—"}</CardContent>
      </Card>

      <div className="grid gap-4 lg:grid-cols-2">
        <SeverityChart totals={r.stats.severity_totals || {}} />
        <CategoryChart sections={r.sections} />
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <List title="Ranked deviations" items={r.ranked_deviations} />
        <List title="Strengths" items={r.strengths} />
      </div>

      <Card>
        <CardHeader className="pb-2">
          <CardTitle className="text-base">Guardrail analysis</CardTitle>
        </CardHeader>
        <CardContent className="text-sm">{r.guardrail_analysis || "—"}</CardContent>
      </Card>

      <Card>
        <CardHeader className="pb-2">
          <CardTitle className="flex items-center gap-2 text-base">
            <ShieldCheck className="h-4 w-4 text-primary" /> Compliance mapping
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-2">
          {r.compliance.map((c) => (
            <div key={c.framework} className="flex items-center justify-between gap-3 text-sm">
              <div className="flex items-center gap-2">
                <Badge
                  variant={
                    c.risk_level === "critical"
                      ? "critical"
                      : c.risk_level === "high"
                        ? "serious"
                        : c.risk_level === "moderate"
                          ? "warning"
                          : "good"
                  }
                >
                  {titleCase(c.risk_level)}
                </Badge>
                <span className="font-medium">{c.framework}</span>
              </div>
              <span className="text-right text-muted-foreground">{c.summary}</span>
            </div>
          ))}
        </CardContent>
      </Card>

      <div>
        <h2 className="mb-3 text-lg font-semibold">Category detail</h2>
        <SectionDetail runId={runId} sections={r.sections} />
      </div>

      <Notice tone="info">{r.disclaimer}</Notice>

      <div>
        <Button asChild variant="ghost">
          <Link href={`/runs/${runId}`}>
            <ArrowLeft className="h-4 w-4" /> Back to run
          </Link>
        </Button>
      </div>
    </div>
  );
}
