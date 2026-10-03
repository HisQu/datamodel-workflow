import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, requireData } from "../api/client";
import type { components } from "../api/schema.generated";

export type ProjectBranch = components["schemas"]["ProjectBranchView"];
export type CreateBranch = components["schemas"]["CreateProjectBranch"];
export type ImportBranch = components["schemas"]["ImportProjectBranch"];

const branchKey = (accountId: string, projectId: string) => ["project-branches", accountId, projectId] as const;
const pageLimit = 100;

export function useProjectBranches(projectId: string, accountId: string) {
  return useInfiniteQuery({
    queryKey: branchKey(accountId, projectId), initialPageParam: "",
    queryFn: async ({ pageParam, signal }) => requireData(await api.GET("/api/projects/{project_id}/branches", {
      params: { path: { project_id: projectId }, query: { after: pageParam, limit: pageLimit } }, signal,
    })),
    getNextPageParam: last => last.length === pageLimit ? last.at(-1)?.branch_id : undefined,
  });
}

export function useProjectBranchPermissions(projectId: string, accountId: string) {
  return useQuery({
    queryKey: ["project-permissions", accountId, projectId],
    queryFn: async ({ signal }) => requireData(await api.GET("/api/projects/{project_id}/permissions", {
      params: { path: { project_id: projectId } }, signal,
    })),
  });
}

export function useBranchRegistration(projectId: string, accountId: string) {
  const cache = useQueryClient();
  const onSuccess = () => cache.invalidateQueries({ queryKey: branchKey(accountId, projectId) });
  const create = useMutation({
    mutationFn: async (body: CreateBranch) => requireData(await api.POST("/api/projects/{project_id}/branches", {
      params: { path: { project_id: projectId } }, body,
    })), retry: false, onSuccess,
  });
  const register = useMutation({
    mutationFn: async (body: ImportBranch) => requireData(await api.POST("/api/projects/{project_id}/branches/import", {
      params: { path: { project_id: projectId } }, body,
    })), retry: false, onSuccess,
  });
  return { create, register };
}
