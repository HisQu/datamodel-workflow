import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import useBackendClient from "../api/useBackendClient";
import { requireData, requireOwner } from "./contracts";
import type { Schema } from "./contracts";

export function useWorkspacePreferences(ownerId: string, projectId?: string) {
  const client = useBackendClient();
  const queries = useQueryClient();
  const key = ["discussions", ownerId, "preferences", projectId];
  const current = useQuery({ queryKey: key, enabled: !!projectId,
    queryFn: async ({ signal }) => {
      const data = requireOwner(requireData(await client.GET("/api/projects/{project_id}/preferences", {
        params: { path: { project_id: projectId! } }, signal,
      })), ownerId);
      if (data.project_id !== projectId) throw new Error("Preferences do not match this project.");
      return data;
    },
  });
  const save = useMutation({
    mutationFn: async (preferences: Schema["UserWorkspacePreferences"]) => {
      if (!projectId || !current.data) throw new Error("Load preferences before changing them.");
      const saved = requireOwner(requireData(await client.PUT("/api/projects/{project_id}/preferences", {
        params: { path: { project_id: projectId } },
        body: { expected_revision: current.data.revision ?? 0, operation_id: crypto.randomUUID(), preferences },
      })), ownerId);
      if (saved.project_id !== projectId) throw new Error("Preferences do not match this project.");
      return saved;
    },
    onSuccess: saved => {
      queries.setQueryData(key, saved);
      void queries.invalidateQueries({ queryKey: ["discussions", ownerId, "inbox"] });
    },
    onError: () => { void queries.invalidateQueries({ queryKey: key }); },
  });
  return { current, save };
}
