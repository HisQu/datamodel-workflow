import { useCallback, useEffect, useState } from "react";
import { createApiClient } from "../../../api/client";
import { useAuth } from "../../../auth/AuthContext";
import { OntologyViewerModel } from "./types";

export interface CoreOntologyModule {
  id: string;
  path: string;
  ttl_sha256: string;
  raw_ttl: string;
  model: OntologyViewerModel;
}

export interface CoreOntologyPreviewData {
  success: true;
  enabled: true;
  repository: string;
  commit_sha: string;
  manifest_sha256: string;
  modules: CoreOntologyModule[];
  model: OntologyViewerModel;
  raw_ttl: string;
  warnings: string[];
}

type CorePreviewResponse = CoreOntologyPreviewData | { success: true; enabled: false };
type CorePreviewState =
  | { status: "idle" }
  | { status: "loading" }
  | { status: "disabled" }
  | { status: "ready"; data: CoreOntologyPreviewData }
  | { status: "error"; error: string };

export function useCoreOntologyPreview(enabled = true) {
  const { fetchJSON } = useAuth();
  const api = createApiClient(fetchJSON);
  const [state, setState] = useState<CorePreviewState>({ status: "idle" });
  const [attempt, setAttempt] = useState(0);
  const reload = useCallback(() => setAttempt((value) => value + 1), []);

  useEffect(() => {
    if (!enabled) return;
    const controller = new AbortController();
    setState({ status: "loading" });
    api.get<CorePreviewResponse>("/api/datamodel/core-preview", { signal: controller.signal })
      .then((response) => {
        if (controller.signal.aborted) return;
        if (!response.success) throw new Error("Invalid Core preview response.");
        setState(response.enabled ? { status: "ready", data: response } : { status: "disabled" });
      })
      .catch((error: unknown) => {
        if (!controller.signal.aborted) {
          setState({ status: "error", error: error instanceof Error ? error.message : "" });
        }
      });
    return () => controller.abort();
  }, [api, attempt, enabled]);

  return { state, reload };
}
