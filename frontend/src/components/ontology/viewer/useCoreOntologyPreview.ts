import { useCallback, useEffect, useRef, useState } from "react";
import { createApiClient } from "../../../api/client";
import { useAuth } from "../../../auth/AuthContext";
import { OntologyViewerModel } from "./types";

export interface CoreOntologyModule {
  id: string;
  repository: string;
  path: string;
  ontology_iri: string;
  commit_sha: string;
  ttl_sha256: string;
  source_role: "owned" | "imported" | "unclassified";
  read_only: true;
}

export interface CoreOntologyPreviewData {
  success: true;
  enabled: true;
  closure_sha256: string;
  freshness: "verified" | "stale" | "historical";
  modules: CoreOntologyModule[];
  selected: {
    module_id: string;
    model: OntologyViewerModel;
    raw_ttl: string;
  };
}

type CorePreviewResponse = CoreOntologyPreviewData | { success: true; enabled: false };
type CorePreviewState =
  | { status: "idle" }
  | { status: "loading" }
  | { status: "disabled" }
  | { status: "ready"; data: CoreOntologyPreviewData }
  | { status: "error"; error: string };

export function useCoreOntologyPreview(enabled = true, moduleId = "combined") {
  const { fetchJSON } = useAuth();
  const api = createApiClient(fetchJSON);
  const [state, setState] = useState<CorePreviewState>({ status: "idle" });
  const [attempt, setAttempt] = useState(0);
  const pinnedClosure = useRef<string | null>(null);
  const client = useRef(api);
  const reload = useCallback(() => {
    pinnedClosure.current = null;
    setState({ status: "loading" });
    setAttempt((value) => value + 1);
  }, []);

  useEffect(() => {
    if (!enabled) return;
    if (client.current !== api) {
      client.current = api;
      pinnedClosure.current = null;
    }
    const controller = new AbortController();
    const query = new URLSearchParams({ module_id: moduleId });
    const requestedClosure = pinnedClosure.current;
    if (requestedClosure) query.set("closure_sha256", requestedClosure);
    setState({ status: "loading" });
    api.get<CorePreviewResponse>(`/api/datamodel/core-preview?${query}`, { signal: controller.signal })
      .then((response) => {
        if (controller.signal.aborted) return;
        if (!response.success) throw new Error("Invalid Core preview response.");
        if (!response.enabled) {
          pinnedClosure.current = null;
          setState({ status: "disabled" });
          return;
        }
        if (response.selected.module_id !== moduleId || !response.closure_sha256) {
          throw new Error("Core preview returned a different module or an unpinned closure.");
        }
        if (requestedClosure && response.closure_sha256 !== requestedClosure) {
          throw new Error("Core preview returned a different closure than requested.");
        }
        pinnedClosure.current = response.closure_sha256;
        setState({ status: "ready", data: response });
      })
      .catch((error: unknown) => {
        if (!controller.signal.aborted) {
          setState({ status: "error", error: error instanceof Error ? error.message : "" });
        }
      });
    return () => controller.abort();
  }, [api, attempt, enabled, moduleId]);

  const visibleState: CorePreviewState = (
    state.status === "ready" && (
      state.data.selected.module_id !== moduleId || client.current !== api
    ) ? { status: "loading" } : state
  );
  return { state: visibleState, reload };
}
