import { useCallback, useState } from "react";
import { ApiClient } from "../api/client";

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
}

interface UseGithubTagsResult {
  tags: GitHubTag[];
  loading: boolean;
  error: string | null;
  reload: () => Promise<void>;
}

export function normalizeTagVersion(tagName: string): string {
  return tagName.startsWith("v") ? tagName.slice(1) : tagName;
}

export function useGithubTags({
  api,
  kind,
}: UseGithubTagsOptions): UseGithubTagsResult {
  const [tags, setTags] = useState<GitHubTag[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const reload = useCallback(async () => {
    try {
      setLoading(true);
      setError(null);
      const response = await api.get<TagsResponse>(`/api/github_${kind}/tags`);
      if (response?.success && Array.isArray(response.tags)) {
        setTags(response.tags);
      } else {
        setTags([]);
        setError(response?.message || "Failed to load tags.");
      }
    } catch (err) {
      setTags([]);
      setError(err instanceof Error ? err.message : "Failed to load tags.");
    } finally {
      setLoading(false);
    }
  }, [api, kind]);

  return {
    tags,
    loading,
    error,
    reload,
  };
}

