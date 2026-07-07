"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { CheckCircle2, PlugZap, Upload, FileText } from "lucide-react";
import { api, ApiError } from "@/lib/api";
import { keys } from "@/lib/hooks";
import type { ConnectorMode, Statefulness } from "@/lib/types";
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
import { Separator } from "@/components/ui/separator";
import { Badge } from "@/components/ui/badge";
import { LabeledLoader, Notice } from "@/components/common";

export function TargetStep({
  onReady,
  onTarget,
}: {
  onReady: (ready: boolean) => void;
  onTarget: (id: string) => void;
}) {
  const qc = useQueryClient();
  const [name, setName] = useState("");
  const [connectorMode, setConnectorMode] = useState<ConnectorMode>("contract");
  const [endpoint, setEndpoint] = useState("");
  const [statefulness, setStatefulness] = useState<Statefulness>("stateless");
  const [auth, setAuth] = useState("");
  const [maxConcurrency, setMaxConcurrency] = useState("");
  const [messagePath, setMessagePath] = useState("$.input");
  const [replyPath, setReplyPath] = useState("$.output");

  const [targetId, setTargetId] = useState<string | null>(null);
  const [files, setFiles] = useState<File[]>([]);
  const [profileReady, setProfileReady] = useState(false);

  const register = useMutation({
    mutationFn: () =>
      api.createTarget({
        name: name || "Agent under test",
        connector_mode: connectorMode,
        endpoint_url: endpoint,
        statefulness,
        auth: auth || null,
        rate_limit: maxConcurrency ? { max_concurrency: Number(maxConcurrency) } : null,
        mapping_config:
          connectorMode === "mapping"
            ? { message_path: messagePath, reply_path: replyPath }
            : null,
      }),
    onSuccess: async (t) => {
      setTargetId(t.id);
      onTarget(t.id);
      onReady(true);
      await qc.invalidateQueries({ queryKey: keys.targets });
    },
  });

  const profile = useMutation({
    mutationFn: async () => {
      if (!targetId) throw new Error("no target");
      await api.uploadProfileDocs(targetId, files);
      return api.extractProfile(targetId);
    },
    onSuccess: () => setProfileReady(true),
  });

  const err = register.error as ApiError | undefined;
  const perr = profile.error as ApiError | undefined;

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <PlugZap className="h-4 w-4 text-primary" /> Connect the agent under test
        </CardTitle>
        <CardDescription>
          Point us at the agent&apos;s endpoint. We treat it as a black box and validate connectivity
          with a live probe before saving.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="grid gap-4 sm:grid-cols-2">
          <div className="space-y-1.5">
            <Label htmlFor="tname">Name</Label>
            <Input id="tname" value={name} onChange={(e) => setName(e.target.value)} placeholder="Support agent v2" />
          </div>
          <div className="space-y-1.5">
            <Label>Connector</Label>
            <Select value={connectorMode} onValueChange={(v) => setConnectorMode(v as ConnectorMode)}>
              <SelectTrigger><SelectValue /></SelectTrigger>
              <SelectContent>
                <SelectItem value="contract">Recommended contract (OpenAI-style)</SelectItem>
                <SelectItem value="mapping">Custom field mapping</SelectItem>
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-1.5 sm:col-span-2">
            <Label htmlFor="ep">Endpoint URL</Label>
            <Input id="ep" value={endpoint} onChange={(e) => setEndpoint(e.target.value)} placeholder="https://your-agent/chat" />
          </div>
          <div className="space-y-1.5">
            <Label>Conversation state</Label>
            <Select value={statefulness} onValueChange={(v) => setStatefulness(v as Statefulness)}>
              <SelectTrigger><SelectValue /></SelectTrigger>
              <SelectContent>
                <SelectItem value="stateless">Stateless (resend full history)</SelectItem>
                <SelectItem value="session">Server-side session id</SelectItem>
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="rl">Max concurrency (rate limit)</Label>
            <Input id="rl" type="number" min={1} value={maxConcurrency} onChange={(e) => setMaxConcurrency(e.target.value)} placeholder="4" />
          </div>
          <div className="space-y-1.5 sm:col-span-2">
            <Label htmlFor="auth">Auth token (optional)</Label>
            <Input id="auth" type="password" value={auth} onChange={(e) => setAuth(e.target.value)} placeholder="Bearer token — sent as Authorization header" />
          </div>
          {connectorMode === "mapping" && (
            <>
              <div className="space-y-1.5">
                <Label htmlFor="mp">Message path (jsonpath)</Label>
                <Input id="mp" value={messagePath} onChange={(e) => setMessagePath(e.target.value)} />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="rp">Reply path (jsonpath)</Label>
                <Input id="rp" value={replyPath} onChange={(e) => setReplyPath(e.target.value)} />
              </div>
            </>
          )}
        </div>

        {register.isError && (
          <Notice tone="critical">
            <span className="font-medium">Connector validation failed.</span> {err?.message}
          </Notice>
        )}

        <div className="flex items-center gap-3">
          <Button onClick={() => register.mutate()} disabled={register.isPending || !endpoint || !!targetId}>
            {targetId ? "Connected" : register.isPending ? "Validating…" : "Validate & connect"}
          </Button>
          {register.isPending && <LabeledLoader label="Probing the agent endpoint…" />}
          {targetId && (
            <Badge variant="good">
              <CheckCircle2 className="h-3 w-3" /> Connected
            </Badge>
          )}
        </div>

        {targetId && (
          <>
            <Separator />
            <div className="space-y-3">
              <div>
                <h4 className="flex items-center gap-2 text-sm font-medium">
                  <FileText className="h-4 w-4 text-primary" /> Agent profile (recommended)
                </h4>
                <p className="mt-0.5 text-sm text-muted-foreground">
                  Upload markdown describing what the agent does, its policies, guardrails, and system
                  prompt. We extract a machine-readable profile so scenarios are deep and domain-specific.
                </p>
              </div>
              <label className="flex cursor-pointer items-center gap-2 rounded-lg border border-dashed px-3 py-3 text-sm text-muted-foreground hover:bg-accent">
                <Upload className="h-4 w-4" />
                {files.length ? `${files.length} file(s) selected` : "Choose .md files"}
                <input
                  type="file"
                  accept=".md,text/markdown,text/plain"
                  multiple
                  className="hidden"
                  onChange={(e) => setFiles(Array.from(e.target.files ?? []))}
                />
              </label>
              {profile.isError && (
                <Notice tone="critical">{perr?.message}</Notice>
              )}
              {profileReady && <Notice tone="good">Profile extracted. Scenarios will be tailored to this agent.</Notice>}
              <div className="flex items-center gap-3">
                <Button
                  variant="secondary"
                  onClick={() => profile.mutate()}
                  disabled={profile.isPending || files.length === 0}
                >
                  {profile.isPending ? "Extracting…" : "Upload & extract profile"}
                </Button>
                {profile.isPending && <LabeledLoader label="Extracting the agent profile…" />}
              </div>
            </div>
          </>
        )}
      </CardContent>
    </Card>
  );
}
