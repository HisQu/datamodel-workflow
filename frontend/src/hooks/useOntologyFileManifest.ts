import { useEffect, useState } from "react";
import { ApiClient } from "../api/client";

export interface OntologyManifestFile {
  id: string;
  label: string;
  filename: string;
  raw_path: string;
  processed_path: string;
  editable: boolean;
  merge_target: boolean;
  generation_context: boolean;
}

interface OntologyManifestResponse {
  success?: boolean;
  files?: OntologyManifestFile[];
  error?: string;
  message?: string;
}

export function useOntologyFileManifest(api: ApiClient) {
  const [files, setFiles] = useState<OntologyManifestFile[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;

    async function loadManifest() {
      try {
        setLoading(true);
        setError(null);
        const response = await api.get<OntologyManifestResponse>(
          "/api/github_ontology/manifest"
        );
        if (cancelled) {
          return;
        }
        if (!response.success || !Array.isArray(response.files)) {
          throw new Error(response.error || response.message || "Failed to load manifest.");
        }
        setFiles(response.files);
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Failed to load manifest.");
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    }

    void loadManifest();

    return () => {
      cancelled = true;
    };
  }, [api]);

  return { files, loading, error };
}
