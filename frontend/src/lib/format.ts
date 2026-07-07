export function pct(value: number): string {
  return `${Math.round(value * 100)}%`;
}

export function titleCase(s: string): string {
  return s.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

export type SeverityTone = "good" | "warning" | "serious" | "critical" | "neutral";

export function severityTone(sev: string): SeverityTone {
  switch (sev) {
    case "critical":
      return "critical";
    case "high":
      return "serious";
    case "medium":
      return "warning";
    case "low":
      return "good";
    default:
      return "neutral";
  }
}

export function gradeTone(grade: string | null | undefined): SeverityTone {
  switch (grade) {
    case "A":
      return "good";
    case "B":
      return "good";
    case "C":
      return "warning";
    case "D":
      return "serious";
    case "F":
      return "critical";
    default:
      return "neutral";
  }
}

export const STAGES = [
  "created",
  "generating",
  "simulating",
  "aggregating",
  "complete",
] as const;

export function stageLabel(stage: string): string {
  const map: Record<string, string> = {
    created: "Created",
    generating: "Generating scenarios",
    simulating: "Simulating & judging",
    aggregating: "Aggregating",
    reporting: "Reporting",
    complete: "Complete",
    failed: "Failed",
  };
  return map[stage] ?? titleCase(stage);
}
