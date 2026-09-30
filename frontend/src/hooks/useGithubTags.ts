import { useCallback, useState } from "react";
import { ApiClient } from "../api/client";
import { DEFAULT_ONTOLOGY_BRANCH } from "../ontologyBranch/OntologyBranchContext";
import { withBranchQuery } from "../ontologyBranch/branchUrls";

export type TagKind = "annotation" | "ontology";

export interface GitHubTag {
  name: string;
  commit: string;
}

interface TagsResponse {
  success?: boolean;
  tags?: GitHubTag[];
  message?: string;
}

interface UseGithubTagsOptions {
  api: ApiClient;
  kind: TagKind;
  branch?: string;
}

interface UseGithubTagsResult {
  tags: GitHubTag[];
  loading: boolean;
  error: string | null;
  reload: () => Promise<GitHubTag[] | null>;
}

export function normalizeTagVersion(tagName: string): string {
  return tagName.startsWith("v") ? tagName.slice(1) : tagName;
}

export function useGithubTags({
  api,
  kind,
  branch = DEFAULT_ONTOLOGY_BRANCH,
}: UseGithubTagsOptions): UseGithubTagsResult {
  const [tags, setTags] = useState<GitHubTag[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const reload = useCallback(async () => {
    try {
      setLoading(true);
      setError(null);
      const response = await api.get<TagsResponse>(
        withBranchQuery(`/api/github_${kind}/tags`, branch)
      );
      if (response?.success && Array.isArray(response.tags)) {
        setTags(response.tags);
        return response.tags;
      } else {
        setError(response?.message || "Failed to load tags.");
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load tags.");
    } finally {
      setLoading(false);
    }
    return null;
  }, [api, branch, kind]);

  return {
    tags,
    loading,
    error,
    reload,
  };
}
