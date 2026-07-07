"use client";

import { useQuery } from "@tanstack/react-query";
import { api } from "./api";

export const keys = {
  credentials: ["credentials"] as const,
  roles: ["engine-roles"] as const,
  targets: ["targets"] as const,
  runStatus: (id: string) => ["run-status", id] as const,
  report: (id: string) => ["report", id] as const,
};

export function useCredentials() {
  return useQuery({ queryKey: keys.credentials, queryFn: api.listCredentials });
}

export function useRoles() {
  return useQuery({ queryKey: keys.roles, queryFn: api.listRoles });
}

export function useTargets() {
  return useQuery({ queryKey: keys.targets, queryFn: api.listTargets });
}

/** Polls run status; stops polling once the run is complete or failed. */
export function useRunStatus(id: string) {
  return useQuery({
    queryKey: keys.runStatus(id),
    queryFn: () => api.getRunStatus(id),
    refetchInterval: (query) => {
      const stage = query.state.data?.status;
      return stage === "complete" || stage === "failed" ? false : 2000;
    },
  });
}

export function useReport(id: string, enabled: boolean) {
  return useQuery({
    queryKey: keys.report(id),
    queryFn: () => api.getReport(id),
    enabled,
    retry: false,
  });
}
