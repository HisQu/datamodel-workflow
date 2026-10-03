import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, requireData } from "../api/client";
import { useAuth } from "../auth";
import type { components } from "../api/schema.generated";

type Preferences = components["schemas"]["UserWorkspacePreferences"];
export function usePreferences(projectId: string) {
  const { account } = useAuth();
  const queries = useQueryClient();
  const key = ["workspace-preferences", account?.id, projectId];
  const current = useQuery({
    queryKey: key, enabled: !!account,
    queryFn: async ({ signal }) => requireData(await api.GET("/api/projects/{project_id}/preferences", {
      params: { path: { project_id: projectId } }, signal,
    })),
  });
  const save = useMutation({
    mutationFn: async (preferences: Preferences) => {
      if (!current.data) throw new Error("Load preferences before changing them.");
      return requireData(await api.PUT("/api/projects/{project_id}/preferences", {
        params: { path: { project_id: projectId } },
        body: { expected_revision: current.data.revision ?? 0, operation_id: crypto.randomUUID(), preferences },
      }));
    },
    onSuccess: saved => {
      queries.setQueryData(key, saved);
      void queries.invalidateQueries({ queryKey: ["threads"] });
    },
    onError: () => { void queries.invalidateQueries({ queryKey: key }); },
  });
  return { current, save };
}
