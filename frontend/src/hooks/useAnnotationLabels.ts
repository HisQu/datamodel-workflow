import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { ApiClient } from "../api/client";
import {
  AnnotationLabelOption,
  createAnnotationLabelOptions,
} from "../constants/annotationLabels";

interface AnnotationLabelsResponse {
  success?: boolean;
  labels?: string[];
  message?: string;
}

interface UseAnnotationLabelsOptions {
  api: ApiClient;
  branch: string;
  version: string;
  enabled?: boolean;
}

interface LabelState {
  path: string;
  options: AnnotationLabelOption[];
  loading: boolean;
  error: string | null;
}

interface UseAnnotationLabelsResult {
  labelOptions: AnnotationLabelOption[];
  loading: boolean;
  error: string | null;
  reload: () => Promise<void>;
}

function labelPath(branch: string, version: string): string {
  const params = new URLSearchParams({ branch, version });
  return `/api/github_annotation/labels?${params.toString()}`;
}

export function useAnnotationLabels({
  api,
  branch,
  version,
  enabled = true,
}: UseAnnotationLabelsOptions): UseAnnotationLabelsResult {
  const path = useMemo(
    () => enabled && version ? labelPath(branch, version) : "",
    [branch, enabled, version]
  );
  const requestId = useRef(0);
  const [state, setState] = useState<LabelState>({
    path: "", options: [], loading: false, error: null,
  });

  const reload = useCallback(async (): Promise<void> => {
    const currentRequest = ++requestId.current;
    if (!path) {
      setState({
        path, options: [], loading: false,
        error: enabled ? "Guideline version is unavailable for this review." : null,
      });
      return;
    }

    setState({ path, options: [], loading: true, error: null });
    try {
      const response = await api.get<AnnotationLabelsResponse>(path);
      if (!response?.success || !Array.isArray(response.labels)) {
        throw new Error(response?.message || "Failed to load annotation labels.");
      }
      if (requestId.current === currentRequest) {
        setState({
          path, options: createAnnotationLabelOptions(response.labels),
          loading: false, error: null,
        });
      }
    } catch (err) {
      if (requestId.current === currentRequest) {
        setState({
          path, options: [], loading: false,
          error: err instanceof Error ? err.message : "Failed to load annotation labels.",
        });
      }
    }
  }, [api, enabled, path]);

  useEffect(() => {
    void reload();
    return () => { requestId.current += 1; };
  }, [reload]);

  return state.path === path
    ? { labelOptions: state.options, loading: state.loading, error: state.error, reload }
    : { labelOptions: [], loading: false, error: null, reload };
}
