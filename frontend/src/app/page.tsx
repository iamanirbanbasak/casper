"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import Link from "next/link";
import { ArrowRight, KeyRound, PlugZap, Radar, FileBarChart } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";

const STEPS = [
  { icon: KeyRound, title: "Bring your engine", body: "Register your own LLM key — it powers scenario generation, simulation, and judging." },
  { icon: PlugZap, title: "Connect the agent", body: "Point us at the agent under test and describe what it should and shouldn't do." },
  { icon: Radar, title: "Run the crash test", body: "We generate hundreds of adversarial scenarios, drive them, and judge every turn." },
  { icon: FileBarChart, title: "Read the report", body: "An evidence-linked reliability & compliance report — grade, failures, and fixes." },
];

export default function Home() {
  const router = useRouter();
  const [runId, setRunId] = useState("");

  return (
    <div className="space-y-12">
      <section className="space-y-5 pt-6">
        <h1 className="max-w-2xl text-4xl font-semibold tracking-tight sm:text-5xl">
          The crash-test lab for AI agents.
        </h1>
        <p className="max-w-2xl text-lg text-muted-foreground">
          Point Warden Crash Testing Lab at any agent. We generate realistic, adversarial, and
          edge-case conversations, run them, and produce a scored report showing where the agent
          breaks, hallucinates, or violates policy — before it ships to real users.
        </p>
        <div className="flex flex-wrap gap-3 pt-1">
          <Button asChild size="lg">
            <Link href="/onboarding">
              Start a new test <ArrowRight className="h-4 w-4" />
            </Link>
          </Button>
        </div>
      </section>

      <section className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {STEPS.map((s, i) => {
          const Icon = s.icon;
          return (
            <Card key={s.title}>
              <CardContent className="pt-5">
                <div className="mb-3 flex h-9 w-9 items-center justify-center rounded-lg bg-primary/10 text-primary">
                  <Icon className="h-5 w-5" />
                </div>
                <div className="text-xs font-medium text-muted-foreground">Step {i + 1}</div>
                <h3 className="mt-0.5 font-medium">{s.title}</h3>
                <p className="mt-1 text-sm text-muted-foreground">{s.body}</p>
              </CardContent>
            </Card>
          );
        })}
      </section>

      <section>
        <Card className="max-w-md">
          <CardContent className="pt-5">
            <h3 className="font-medium">Open an existing run</h3>
            <p className="mt-1 text-sm text-muted-foreground">
              Have a run ID? Jump straight to its live view or report.
            </p>
            <form
              className="mt-3 flex gap-2"
              onSubmit={(e) => {
                e.preventDefault();
                if (runId.trim()) router.push(`/runs/${runId.trim()}`);
              }}
            >
              <Input
                placeholder="run id"
                value={runId}
                onChange={(e) => setRunId(e.target.value)}
              />
              <Button type="submit" variant="secondary" disabled={!runId.trim()}>
                Open
              </Button>
            </form>
          </CardContent>
        </Card>
      </section>
    </div>
  );
}
