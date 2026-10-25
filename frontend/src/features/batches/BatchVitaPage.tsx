import { useCallback } from "react";
import { Link, useParams } from "react-router";
import { useTranslation } from "react-i18next";
import { getExtraction } from "../../api/knowledgeData/knowledgeDataApi";
import { readBatch } from "../../api/threads/batchesApi";
import { appPaths } from "../../shared/routing/appPaths";
import ErrorNotice from "../../errors/ErrorNotice";
import { useLoad } from "../../shared/loading/useLoad";
import LoadingIndicator from "../../ui/feedback/LoadingIndicator";
import ABoxView from "../knowledgeData/abox/ABoxView";
import { assembleResults } from "../knowledgeData/abox/aboxViewModel";

export default function BatchVitaPage() {
  const { batchId = "", vita = "" } = useParams();
  const { t } = useTranslation();
  const load = useCallback(async (signal: AbortSignal) => {
    const batch = await readBatch(batchId, signal);
    const manifest = batch.assemblies.find((assembly) => assembly.vita === vita);
    if (manifest === undefined) throw new Error(t("batches.vitaNotFound"));
    const results = await Promise.all(manifest.partOutputs.map((source) => getExtraction(source, signal)));
    return { manifest, results, assembled: assembleResults(manifest, results) };
  }, [batchId, vita, t]);
  const { state, reload } = useLoad(load);
  return <div className="mx-auto max-w-5xl space-y-4 py-4">
    <Link className="app-link underline" to={appPaths.batch(batchId)}>{t("batches.vitaAssemblies")}</Link>
    <h2 className="app-title break-all text-xl font-bold">{vita}</h2>
    {state.status === "loading" ? <LoadingIndicator label={t("common.loading")} /> : null}
    {state.status === "failed" ? <ErrorNotice error={state.error} onRetry={reload} /> : null}
    {state.status === "loaded" ? <>
      {!state.value.assembled.complete ? <p role="status" className="app-card p-3">{t("batches.partial")}: {t("batches.missingUnits")} {state.value.assembled.missingUnits.join(", ")}</p> : null}
      <ul>{state.value.results.map((result) => <li key={result.source}><Link className="app-link underline" to={appPaths.extraction(result.threadId, result.outputEntry)}>{result.source}</Link></li>)}</ul>
      <ABoxView extraction={{ document: vita, instanceStatements: state.value.assembled.statements }} statementParts={(number) => <div><span className="app-text-muted text-xs">{t("batches.statementParts")}</span><ul className="flex flex-wrap gap-2 text-xs">{state.value.assembled.membership[number - 1]?.map((source) => {
        const result = state.value.results.find((result) => result.source === source);
        return result === undefined ? null : <li key={source}><Link className="app-link underline" to={appPaths.extraction(result.threadId, result.outputEntry)}>{source}</Link></li>;
      })}</ul></div>} />
    </> : null}
  </div>;
}
