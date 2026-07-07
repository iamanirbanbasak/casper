import { Loader2, AlertTriangle, CheckCircle2, Info } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import { severityTone, gradeTone, titleCase, type SeverityTone } from "@/lib/format";

/** A loading state that ALWAYS names what it is doing — never a bare spinner. */
export function LabeledLoader({
  label,
  className,
}: {
  label: string;
  className?: string;
}) {
  return (
    <div
      role="status"
      className={cn("flex items-center gap-2 text-sm text-muted-foreground", className)}
    >
      <Loader2 className="h-4 w-4 animate-spin text-primary" />
      <span>{label}</span>
    </div>
  );
}

const toneToVariant: Record<SeverityTone, "good" | "warning" | "serious" | "critical" | "secondary"> =
  {
    good: "good",
    warning: "warning",
    serious: "serious",
    critical: "critical",
    neutral: "secondary",
  };

export function SeverityBadge({ severity }: { severity: string }) {
  return <Badge variant={toneToVariant[severityTone(severity)]}>{titleCase(severity)}</Badge>;
}

export function GradeBadge({ grade }: { grade: string | null | undefined }) {
  return (
    <Badge variant={toneToVariant[gradeTone(grade)]}>{grade ? `Grade ${grade}` : "—"}</Badge>
  );
}

export function Notice({
  tone = "info",
  children,
}: {
  tone?: "info" | "critical" | "warning" | "good";
  children: React.ReactNode;
}) {
  const map = {
    info: { cls: "border-border bg-muted/50 text-foreground", Icon: Info },
    critical: { cls: "border-critical/30 bg-critical/10 text-critical", Icon: AlertTriangle },
    warning: { cls: "border-warning/30 bg-warning/10 text-warning", Icon: AlertTriangle },
    good: { cls: "border-good/30 bg-good/10 text-good", Icon: CheckCircle2 },
  }[tone];
  const Icon = map.Icon;
  return (
    <div
      role="alert"
      className={cn("flex items-start gap-2 rounded-lg border px-3 py-2 text-sm", map.cls)}
    >
      <Icon className="mt-0.5 h-4 w-4 shrink-0" />
      <div>{children}</div>
    </div>
  );
}

export function PageHeader({
  title,
  subtitle,
  actions,
}: {
  title: string;
  subtitle?: string;
  actions?: React.ReactNode;
}) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>
        {subtitle && <p className="mt-1 text-sm text-muted-foreground">{subtitle}</p>}
      </div>
      {actions}
    </div>
  );
}
