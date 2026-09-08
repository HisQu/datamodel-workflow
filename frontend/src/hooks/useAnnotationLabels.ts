import { useCallback, useEffect, useState } from "react";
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
}

interface UseAnnotationLabelsResult {
  labelOptions: AnnotationLabelOption[];
  loading: boolean;
  error: string | null;
  reload: () => Promise<void>;
}

let cachedLabelOptions: AnnotationLabelOption[] | null = null;
let labelOptionsRequest: Promise<AnnotationLabelOption[]> | null = null;

async function fetchAnnotationLabelOptions(api: ApiClient): Promise<AnnotationLabelOption[]> {
  if (cachedLabelOptions) {
    return cachedLabelOptions;
  }

  if (!labelOptionsRequest) {
    labelOptionsRequest = api
      .get<AnnotationLabelsResponse>("/api/github_annotation/labels")
      .then((response) => {
        if (!response?.success || !Array.isArray(response.labels)) {
          throw new Error(response?.message || "Failed to load annotation labels.");
        }
        cachedLabelOptions = createAnnotationLabelOptions(response.labels);
        return cachedLabelOptions;
      })
      .finally(() => {
        labelOptionsRequest = null;
      });
  }

  return labelOptionsRequest;
}

export function useAnnotationLabels({
  api,
}: UseAnnotationLabelsOptions): UseAnnotationLabelsResult {
  const [labelOptions, setLabelOptions] = useState<AnnotationLabelOption[]>(
    cachedLabelOptions || []
  );
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const reload = useCallback(async () => {
    try {
      setLoading(true);
      setError(null);
      cachedLabelOptions = null;
      labelOptionsRequest = null;
      const options = await fetchAnnotationLabelOptions(api);
      setLabelOptions(options);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load annotation labels.");
    } finally {
      setLoading(false);
    }
  }, [api]);

  useEffect(() => {
    if (cachedLabelOptions) {
      setLabelOptions(cachedLabelOptions);
      return;
    }

    let active = true;
    setLoading(true);
    setError(null);
    fetchAnnotationLabelOptions(api)
      .then((options) => {
        if (active) {
          setLabelOptions(options);
        }
      })
      .catch((err) => {
        if (active) {
          setError(err instanceof Error ? err.message : "Failed to load annotation labels.");
        }
      })
      .finally(() => {
        if (active) {
          setLoading(false);
        }
      });

    return () => {
      active = false;
    };
  }, [api]);

  return {
    labelOptions,
    loading,
    error,
    reload,
  };
}
