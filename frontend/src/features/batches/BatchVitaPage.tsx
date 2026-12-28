import { useCallback } from "react";
import { useParams } from "react-router";
import { useTranslation } from "react-i18next";
import { getExtraction } from "../../api/knowledgeData/knowledgeDataApi";
import type { Extraction } from "../../api/knowledgeData/knowledgeDataDecoders";
import { readBatch } from "../../api/threads/batchesApi";
import { appPaths } from "../../shared/routing/appPaths";
import { useLoad } from "../../shared/loading/useLoad";
import { ABoxView } from "../knowledgeData";
import { usePartName } from "../sources";
import LoadStatus from "../../ui/feedback/LoadStatus";
import { WorkspaceLink, useTabTitle } from "../../shell/workspace";

export default function BatchVitaPage() {
  const { batchId = "", vita: document = "" } = useParams();
  const { t } = useTranslation();
  const load = useCallback(
    async (signal: AbortSignal) => {
      const batch = await readBatch(batchId, signal);
      const manifest = batch.assemblies.find((assembly) => assembly.vita === document);
      if (manifest === undefined) throw new Error(t("batches.vitaNotFound"));
      const results = await Promise.all(manifest.partOutputs.map((source) => getExtraction(source, signal)));
      return { project: batch.projectId, manifest, results };
    },
    [batchId, document, t],
  );
  const { state, reload } = useLoad(load);
  const { name } = usePartName(document);
  useTabTitle(document === "" ? null : { kind: "other", name });
  return (
    <div className="mx-auto max-w-5xl space-y-4 py-4">
      <h2 className="app-title text-xl font-bold">{name}</h2>
      <LoadStatus state={state} loadingLabel={t("common.loading")} onRetry={reload} />
      {state.status === "loaded" ? (
        <>
          {!state.value.manifest.complete ? (
            <p role="status" className="app-card p-3">
              {t("batches.partsMissing", { count: state.value.manifest.missingUnits.length })}
            </p>
          ) : null}
          <ul>
            {state.value.results.map((result, index) => (
              <li key={result.source}>
                <PartResultLink result={result} index={index} />
              </li>
            ))}
          </ul>
          {/* A vita none of whose parts has finished shows only what it waits for. */}
          {state.value.manifest.partOutputs.length === 0 ? null : (
            <ABoxView
              subject={{
                project: state.value.project,
                document,
                sources: state.value.manifest.partOutputs,
                assembled: true,
                accepted:
                  state.value.results.length > 0 && state.value.results.every((result) => result.state === "accepted"),
                askInProject: undefined,
              }}
              statementParts={(number) => (
                <div>
                  <span className="app-text-muted text-xs">{t("batches.statementParts")}</span>
                  <ul className="flex flex-wrap gap-2 text-xs">
                    {state.value.manifest.membership[number - 1]?.map((source) => {
                      const index = state.value.results.findIndex((result) => result.source === source);
                      const result = state.value.results[index];
                      return result === undefined ? null : (
                        <li key={source}>
                          <PartResultLink result={result} index={index} />
                        </li>
                      );
                    })}
                  </ul>
                </div>
              )}
            />
          )}
        </>
      ) : null}
    </div>
  );
}

/** One part's result by its place among the document's part results: the same number in the list and at a statement. */
function PartResultLink({ result, index }: { result: Extraction; index: number }) {
  const { t } = useTranslation();
  return (
    <WorkspaceLink className="app-link underline" route={appPaths.extraction(result.threadId, result.outputEntry)}>
      {t("batches.partResult", { number: index + 1 })}
    </WorkspaceLink>
  );
}
