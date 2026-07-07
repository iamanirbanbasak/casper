"use client";

import { useMutation } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Rocket } from "lucide-react";
import { api, ApiError } from "@/lib/api";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { LabeledLoader, Notice } from "@/components/common";
import { cn } from "@/lib/utils";

const PRESETS = [
  { key: "quick", title: "Quick demo", detail: "~12 scenarios · a fast first look", target: 12, min: 1 },
  { key: "standard", title: "Standard", detail: "~200 scenarios · broad coverage", target: 200, min: 10 },
  { key: "thorough", title: "Thorough", detail: "~1200 scenarios · audit-grade", target: 1200, min: 20 },
] as const;

export function LaunchStep({ targetId }: { targetId: string | null }) {
  const router = useRouter();
  const [name, setName] = useState("");
  const [preset, setPreset] = useState<(typeof PRESETS)[number]["key"]>("quick");
  const chosen = PRESETS.find((p) => p.key === preset)!;

  const launch = useMutation({
    mutationFn: async () => {
      const run = await api.createRun({ name: name || "Untitled run", target_agent_id: targetId });
      await api.launchRun(run.id, { target_total: chosen.target, min_per_category: chosen.min });
      return run.id;
    },
    onSuccess: (id) => router.push(`/runs/${id}`),
  });

  const err = launch.error as ApiError | undefined;

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Rocket className="h-4 w-4 text-primary" /> Launch the crash test
        </CardTitle>
        <CardDescription>
          One click generates the scenario suite, drives every conversation, judges each turn, and
          scores the result. You&apos;ll watch it live on the next screen.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="space-y-1.5">
          <Label htmlFor="rn">Run name</Label>
          <Input id="rn" value={name} onChange={(e) => setName(e.target.value)} placeholder="Pre-release check — support agent" />
        </div>

        <div className="space-y-1.5">
          <Label>Suite size</Label>
          <div className="grid gap-3 sm:grid-cols-3">
            {PRESETS.map((p) => (
              <button
                key={p.key}
                type="button"
                onClick={() => setPreset(p.key)}
                className={cn(
                  "rounded-lg border p-3 text-left transition-colors",
                  preset === p.key ? "border-primary ring-2 ring-primary/20" : "hover:bg-accent",
                )}
              >
                <div className="font-medium">{p.title}</div>
                <div className="mt-0.5 text-xs text-muted-foreground">{p.detail}</div>
              </button>
            ))}
          </div>
        </div>

        {!targetId && (
          <Notice tone="warning">No target connected — go back and connect the agent first.</Notice>
        )}
        {launch.isError && <Notice tone="critical">{err?.message}</Notice>}

        <div className="flex items-center gap-3">
          <Button onClick={() => launch.mutate()} disabled={launch.isPending || !targetId}>
            {launch.isPending ? "Launching…" : "Launch test"}
          </Button>
          {launch.isPending && <LabeledLoader label="Creating the run and starting the pipeline…" />}
        </div>
      </CardContent>
    </Card>
  );
}
