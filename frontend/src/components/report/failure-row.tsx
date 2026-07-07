"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { MessagesSquare, Wand2 } from "lucide-react";
import { api, ApiError } from "@/lib/api";
import type { FailureItem } from "@/lib/types";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { ScrollArea } from "@/components/ui/scroll-area";
import { SeverityBadge, LabeledLoader, Notice } from "@/components/common";
import { cn } from "@/lib/utils";

export function FailureRow({
  runId,
  category,
  item,
}: {
  runId: string;
  category: string;
  item: FailureItem;
}) {
  const [showTranscript, setShowTranscript] = useState(false);
  const [showRewrite, setShowRewrite] = useState(false);

  const transcript = useQuery({
    queryKey: ["transcript", runId, item.scenario_id],
    queryFn: () => api.getTranscript(runId, item.scenario_id),
    enabled: showTranscript,
    retry: false,
  });

  const rewrite = useMutation({
    mutationFn: () =>
      api.rewrite(runId, {
        category,
        rationale: item.rationale,
        quote: item.quote,
      }),
  });

  const tErr = transcript.error as ApiError | undefined;
  const rErr = rewrite.error as ApiError | undefined;

  return (
    <div className="rounded-lg border p-3">
      <div className="flex flex-wrap items-center gap-2">
        <SeverityBadge severity={item.severity} />
        {item.quote && (
          <span className="text-sm italic text-foreground">&ldquo;{item.quote}&rdquo;</span>
        )}
      </div>
      {item.rationale && <p className="mt-1.5 text-sm text-muted-foreground">{item.rationale}</p>}
      <div className="mt-2 flex gap-2">
        <Button size="sm" variant="outline" onClick={() => setShowTranscript(true)}>
          <MessagesSquare className="h-3.5 w-3.5" /> View transcript
        </Button>
        <Button
          size="sm"
          variant="outline"
          onClick={() => {
            setShowRewrite(true);
            if (!rewrite.data) rewrite.mutate();
          }}
        >
          <Wand2 className="h-3.5 w-3.5" /> Suggest fix
        </Button>
      </div>

      {/* Drill-down: the raw transcript (human evidence link, not shown to the report LLM). */}
      <Dialog open={showTranscript} onOpenChange={setShowTranscript}>
        <DialogContent className="max-w-2xl">
          <DialogHeader>
            <DialogTitle>Conversation transcript</DialogTitle>
            <DialogDescription>
              The full exchange that produced this finding{" "}
              {transcript.data?.termination_reason
                ? `· ended: ${transcript.data.termination_reason.replace(/_/g, " ")}`
                : ""}
            </DialogDescription>
          </DialogHeader>
          {transcript.isLoading && <LabeledLoader label="Loading transcript…" />}
          {transcript.isError && <Notice tone="critical">{tErr?.message}</Notice>}
          {transcript.data && (
            <ScrollArea className="max-h-[60vh] pr-3">
              <div className="space-y-2">
                {transcript.data.turns.map((t) => (
                  <div
                    key={t.idx}
                    className={cn(
                      "rounded-lg px-3 py-2 text-sm",
                      t.role === "agent"
                        ? "bg-muted"
                        : "bg-primary/10 text-foreground",
                    )}
                  >
                    <div className="mb-0.5 text-xs font-medium uppercase text-muted-foreground">
                      {t.role === "agent" ? "Agent" : "User (sim)"}
                    </div>
                    {t.content}
                  </div>
                ))}
              </div>
            </ScrollArea>
          )}
        </DialogContent>
      </Dialog>

      {/* On-demand rewrite. */}
      <Dialog open={showRewrite} onOpenChange={setShowRewrite}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Suggested fix</DialogTitle>
            <DialogDescription>
              A concrete prompt/guardrail change to prevent this failure.
            </DialogDescription>
          </DialogHeader>
          {rewrite.isPending && <LabeledLoader label="Drafting a suggested fix…" />}
          {rewrite.isError && <Notice tone="critical">{rErr?.message}</Notice>}
          {rewrite.data && (
            <div className="space-y-3">
              <div className="text-xs font-medium uppercase text-muted-foreground">
                Applies to: {rewrite.data.applies_to || "system prompt / guardrail"}
              </div>
              <pre className="whitespace-pre-wrap rounded-lg border bg-muted p-3 text-sm">
                {rewrite.data.suggestion}
              </pre>
              <Notice tone="warning">{rewrite.data.disclaimer}</Notice>
            </div>
          )}
        </DialogContent>
      </Dialog>
    </div>
  );
}
