import { useEffect, useRef, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { useAuth } from "../auth/AuthContext";
import useBackendClient, { requireData } from "../api/useBackendClient";
import type { components } from "../threads/api.generated";
import { artifactRefKey, sameArtifactRef } from "../types/artifactRef";
import { downloadFile, sanitizeDownloadBaseName } from "../utils/download";
import AppButton from "../components/ui/AppButton";

export interface ResultProvenanceProps {
  reference: components["schemas"]["ArtifactRef"];
  branch: string;
}

/** The retained owner-only export resolves modern checkpoint items and ordinals. */
export default function ResultProvenance({ reference, branch }: ResultProvenanceProps) {
  const { userId, isAuthenticated } = useAuth();
  const { t } = useTranslation();
  const api = useBackendClient();
  const queries = useQueryClient();
  const scope = JSON.stringify([userId, branch, artifactRefKey(reference)]);
  const current = useRef({ api, scope });
  current.current = { api, scope };
  const request = useRef<AbortController | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  useEffect(() => {
    request.current?.abort(); request.current = null;
    setLoading(false); setError("");
    return () => { request.current?.abort(); };
  }, [api, scope]);

  const origin = reference.origin;
  if (!isAuthenticated || !userId) return null;
  if (!origin || !Number.isSafeInteger(origin.draft_revision) || (origin.draft_revision ?? 0) < 1)
    return <p className="app-help-text">Provenance download requires an exact recorded draft revision.</p>;

  async function download() {
    if (request.current || !origin || !userId) return;
    const controller = new AbortController(); request.current = controller;
    const active = () => !controller.signal.aborted && current.current.scope === scope && current.current.api === api;
    setLoading(true); setError("");
    try {
      // A grant authorizes the payload, not the producer's private journal. Do not
      // use the export until this exact context explicitly proves current ownership.
      const history = await queries.fetchQuery({
        queryKey: ["result-provenance-context", userId, branch, reference], staleTime: 0, gcTime: 0, retry: false,
        queryFn: async () => requireData(await api.POST("/api/results/history", { body: reference, signal: controller.signal })),
      });
      if (!active()) return;
      const checkpoint = history.checkpoints.find(item => item.result && sameArtifactRef(item.result.reference, reference));
      if (history.prepared.scope.owner_id !== userId || history.prepared.run_id !== origin.attempt_id
        || !checkpoint || checkpoint.run_id !== origin.attempt_id || checkpoint.step_id !== origin.stage_id
        || checkpoint.ordinal + 1 !== origin.draft_revision)
        throw new Error("The owned recorded context does not match this exact result revision.");
      const result = requireData(await api.GET("/api/threads/{thread_id}/drafts/{draft_item_id}/provenance", {
        params: { path: { thread_id: origin.thread_id, draft_item_id: origin.item_id }, query: { revision: origin.draft_revision! } },
        signal: controller.signal,
      }));
      if (!active()) return;
      if (result.format !== "nt" || typeof result.content !== "string") throw new Error(t("threads.provenanceUnavailable"));
      downloadFile({
        filename: `draft-provenance_${sanitizeDownloadBaseName(origin.thread_id)}_${sanitizeDownloadBaseName(origin.item_id)}_r${origin.draft_revision}.nt`,
        content: new Blob([result.content], { type: "application/n-triples" }),
      });
    } catch (cause) {
      if (active()) setError(cause instanceof Error ? cause.message : t("threads.provenanceUnavailable"));
    } finally {
      if (active()) { request.current = null; setLoading(false); }
    }
  }
  return <details className="space-y-2">
    <summary>Provenance</summary>
    <AppButton size="xs" disabled={loading} onClick={() => void download()}>{t("threads.downloadProvenance")}</AppButton>
    {error && <p role="alert" className="app-error-text">{error}</p>}
  </details>;
}
