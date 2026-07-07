"use client";

import { useState } from "react";
import { ArrowLeft, ArrowRight } from "lucide-react";
import { Stepper } from "@/components/wizard/stepper";
import { EngineStep } from "@/components/wizard/engine-step";
import { TargetStep } from "@/components/wizard/target-step";
import { LaunchStep } from "@/components/wizard/launch-step";
import { Button } from "@/components/ui/button";
import { PageHeader } from "@/components/common";

const STEPS = ["Engine", "Target agent", "Launch"];

export default function Onboarding() {
  const [step, setStep] = useState(0);
  const [engineReady, setEngineReady] = useState(false);
  const [targetReady, setTargetReady] = useState(false);
  const [targetId, setTargetId] = useState<string | null>(null);

  const canAdvance = step === 0 ? engineReady : step === 1 ? targetReady : false;

  return (
    <div>
      <PageHeader
        title="Set up a crash test"
        subtitle="Three gated steps — each is validated against the backend before you can continue."
      />
      <Stepper steps={STEPS} current={step} />

      {step === 0 && <EngineStep onReady={setEngineReady} />}
      {step === 1 && <TargetStep onReady={setTargetReady} onTarget={setTargetId} />}
      {step === 2 && <LaunchStep targetId={targetId} />}

      {step < 2 && (
        <div className="mt-6 flex items-center justify-between">
          <Button variant="ghost" onClick={() => setStep((s) => Math.max(0, s - 1))} disabled={step === 0}>
            <ArrowLeft className="h-4 w-4" /> Back
          </Button>
          <Button onClick={() => setStep((s) => s + 1)} disabled={!canAdvance}>
            Continue <ArrowRight className="h-4 w-4" />
          </Button>
        </div>
      )}
      {step === 2 && (
        <div className="mt-6">
          <Button variant="ghost" onClick={() => setStep(1)}>
            <ArrowLeft className="h-4 w-4" /> Back
          </Button>
        </div>
      )}
    </div>
  );
}
