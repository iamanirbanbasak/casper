"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { CheckCircle2, KeyRound } from "lucide-react";
import { api, ApiError } from "@/lib/api";
import { keys, useCredentials, useRoles } from "@/lib/hooks";
import type { ProviderType } from "@/lib/types";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Badge } from "@/components/ui/badge";
import { LabeledLoader, Notice } from "@/components/common";

const PROVIDERS: { value: ProviderType; label: string; needsBase: boolean; needsKey: boolean }[] = [
  { value: "custom", label: "Self-hosted (OpenAI-compatible)", needsBase: true, needsKey: false },
  { value: "openai", label: "OpenAI", needsBase: false, needsKey: true },
  { value: "anthropic", label: "Anthropic", needsBase: false, needsKey: true },
  { value: "gemini", label: "Google Gemini", needsBase: false, needsKey: true },
];

export function EngineStep({ onReady }: { onReady: (ready: boolean) => void }) {
  const qc = useQueryClient();
  const creds = useCredentials();
  const roles = useRoles();

  const [providerType, setProviderType] = useState<ProviderType>("custom");
  const [label, setLabel] = useState("");
  const [apiBase, setApiBase] = useState("");
  const [apiKey, setApiKey] = useState("");
  const [model, setModel] = useState("openai/qwen");

  const provider = PROVIDERS.find((p) => p.value === providerType)!;

  const register = useMutation({
    mutationFn: () =>
      api.createCredential({
        provider_type: providerType,
        label: label || provider.label,
        api_base: provider.needsBase ? apiBase : null,
        api_key: provider.needsKey ? apiKey : apiKey || null,
      }),
    onSuccess: async (cred) => {
      await qc.invalidateQueries({ queryKey: keys.credentials });
      // Point every engine role at this credential (single-provider default).
      await api.assignAllRoles({ credential_id: cred.id, model });
      await qc.invalidateQueries({ queryKey: keys.roles });
      onReady(true);
    },
  });

  const rolesAssigned = (roles.data?.length ?? 0) >= 1;
  const hasValidated = (creds.data ?? []).some((c) => c.validated_at);

  const err = register.error as ApiError | undefined;

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <KeyRound className="h-4 w-4 text-primary" /> Bring your engine model
        </CardTitle>
        <CardDescription>
          Register your own LLM credentials. This model powers scenario generation, the user
          simulator, and the judge — you spend your own AI credits. We validate it live before saving.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {creds.data && creds.data.length > 0 && (
          <div className="flex flex-wrap gap-2">
            {creds.data.map((c) => (
              <Badge key={c.id} variant={c.validated_at ? "good" : "secondary"}>
                {c.validated_at && <CheckCircle2 className="h-3 w-3" />} {c.label}
              </Badge>
            ))}
            {rolesAssigned && <Badge variant="good">All engine roles assigned</Badge>}
          </div>
        )}

        <div className="grid gap-4 sm:grid-cols-2">
          <div className="space-y-1.5">
            <Label>Provider</Label>
            <Select value={providerType} onValueChange={(v) => setProviderType(v as ProviderType)}>
              <SelectTrigger>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {PROVIDERS.map((p) => (
                  <SelectItem key={p.value} value={p.value}>
                    {p.label}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="label">Label</Label>
            <Input
              id="label"
              placeholder={provider.label}
              value={label}
              onChange={(e) => setLabel(e.target.value)}
            />
          </div>
          {provider.needsBase && (
            <div className="space-y-1.5 sm:col-span-2">
              <Label htmlFor="apiBase">Endpoint URL</Label>
              <Input
                id="apiBase"
                placeholder="https://your-host/v1"
                value={apiBase}
                onChange={(e) => setApiBase(e.target.value)}
              />
            </div>
          )}
          <div className="space-y-1.5">
            <Label htmlFor="apiKey">API key {provider.needsKey ? "" : "(optional)"}</Label>
            <Input
              id="apiKey"
              type="password"
              placeholder="sk-…"
              value={apiKey}
              onChange={(e) => setApiKey(e.target.value)}
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="model">Model</Label>
            <Input id="model" value={model} onChange={(e) => setModel(e.target.value)} />
          </div>
        </div>

        {register.isError && (
          <Notice tone="critical">
            <span className="font-medium">Validation failed.</span> {err?.message}
          </Notice>
        )}
        {register.isSuccess && hasValidated && rolesAssigned && (
          <Notice tone="good">
            Credential validated and assigned to all engine roles. You can continue.
          </Notice>
        )}

        <div className="flex items-center gap-3">
          <Button
            onClick={() => register.mutate()}
            disabled={register.isPending || (provider.needsBase && !apiBase)}
          >
            {register.isPending ? "Validating…" : "Validate & save"}
          </Button>
          {register.isPending && <LabeledLoader label="Pinging the model endpoint…" />}
        </div>
      </CardContent>
    </Card>
  );
}
