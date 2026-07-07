"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import Link from "next/link";
import { FileBarChart } from "lucide-react";
import { api, ApiError } from "@/lib/api";
import { useRunStatus } from "@/lib/hooks";
import { stageLabel } from "@/lib/format";
import { StageTimeline } from "@/components/run/stage-timeline";
import { CountersGrid } from "@/components/run/counters";
import { EventLog } from "@/components/run/event-log";
import { useRunEvents } from "@/components/run/use-events";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { LabeledLoader, Notice, GradeBadge, PageHeader } from "@/components/common";

function useElapsed(startIso: string | undefined, running: boolean) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (!running) return;
    const t = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(t);
  }, [running]);
  if (!startIso) return "—";
  const secs = Math.max(0, Math.floor((now - new Date(startIso).getTime()) / 1000));
  const m = Math.floor(secs / 60);
  const s = secs % 60;
  return `${m}:${s.toString().padStart(2, "0")}`;
}

export default function RunPage({ params }: { params: { id: string } }) {
  const runId = params.id;
  const router = useRouter();
  const status = useRunStatus(runId);
  const run = useQuery({ queryKey: ["run", runId], queryFn: () => api.getRun(runId) });

  const stage = status.data?.counters?.stage ?? status.data?.status ?? "created";
  const running = stage !== "complete" && stage !== "failed";
  const elapsed = useElapsed(run.data?.created_at, running);
  const { events, connected } = useRunEvents(runId, running);

  const genReport = useMutation({
    mutationFn: () => api.createReport(runId),
    onSuccess: () => router.push(`/runs/${runId}/report`),
  });

  const reportExists = useQuery({
    queryKey: ["report-exists", runId],
    queryFn: () => api.getReport(runId).then(() => true).catch(() => false),
    enabled: stage === "complete",
  });

  if (status.isLoading) {
    return (
      <div className="space-y-4">
        <LabeledLoader label="Loading run status…" />
        <Skeleton className="h-24 w-full" />
        <Skeleton className="h-72 w-full" />
      </div>
    );
  }

  if (status.isError) {
    const err = status.error as ApiError;
    return <Notice tone="critical">Couldn&apos;t load this run: {err.message}</Notice>;
  }

  const counters = status.data?.counters;
  const genErr = genReport.error as ApiError | undefined;

  return (
    <div className="space-y-6">
      <PageHeader
        title={run.data?.name ?? "Run"}
        subtitle={`Run ${runId}`}
        actions={
          <div className="flex items-center gap-2">
            <GradeBadge grade={status.data?.grade} />
            {stage === "complete" &&
              (reportExists.data ? (
                <Button asChild>
                  <Link href={`/runs/${runId}/report`}>
                    <FileBarChart className="h-4 w-4" /> View report
                  </Link>
                </Button>
              ) : (
                <Button onClick={() => genReport.mutate()} disabled={genReport.isPending}>
                  {genReport.isPending ? "Generating…" : "Generate report"}
                </Button>
              ))}
          </div>
        }
      />

      <Card>
        <CardContent className="space-y-5 pt-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <StageTimeline stage={stage} />
            {running && <LabeledLoader label={`${stageLabel(stage)}…`} />}
          </div>
          {counters && <CountersGrid counters={counters} elapsed={elapsed} />}
        </CardContent>
      </Card>

      {genReport.isError && <Notice tone="critical">Report generation failed: {genErr?.message}</Notice>}
      {stage === "complete" && genReport.isPending && (
        <Notice tone="info">
          <LabeledLoader label="Writing the audit report (map-reduce over verdicts)…" />
        </Notice>
      )}

      <EventLog events={events} connected={connected} />

      {stage === "failed" && (
        <Notice tone="critical">This run failed. Check the activity log above for the cause.</Notice>
      )}
    </div>
  );
}
