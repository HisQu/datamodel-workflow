import { useCallback, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import type { CorpusSummary } from "../../../api/content/corporaApi";
import { createSourceConnection, type HostedSource, type UpdatePolicy } from "../../../api/content/hostingApi";
import { listWorkflows } from "../../../api/content/workflowsApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useLoad } from "../../../shared/loading/useLoad";
import { useSubmission } from "../../../shared/state/useSubmission";
import { appPaths } from "../../../shared/routing/appPaths";
import AppButton from "../../../ui/buttons/AppButton";
import LoadingIndicator from "../../../ui/feedback/LoadingIndicator";
import { FORM_CARD_TIGHT_CLASS, FORM_HELP_TEXT_CLASS, FORM_SELECT_CLASS } from "../../../ui/styles/formStyles";
import { PolicyField, SetupText } from "./SetupFields";
import Field from "../../../ui/forms/Field";

export default function ConnectionSetup({ projectId, sources, corpora, onChanged }: { projectId: string; sources: readonly HostedSource[]; corpora: readonly CorpusSummary[]; onChanged: () => void }) {
  const { t } = useTranslation();
  const load = useCallback((signal: AbortSignal) => listWorkflows(projectId, null, signal), [projectId]);
  const { state: workflows, reload } = useLoad(load);
  const [connected, setConnected] = useState<ReadonlySet<string>>(new Set());
  const [source, setSource] = useState("");
  const [corpus, setCorpus] = useState("");
  const [workflow, setWorkflow] = useState("");
  const [branch, setBranch] = useState("main");
  const [policy, setPolicy] = useState<UpdatePolicy>("automatic");
  const { state, submit } = useSubmission();
  const sourceId = source || sources[0]?.id || "";
  const corpusId = corpus || corpora[0]?.corpusId || "";
  const chosenWorkflow = workflow;
  const connectionKey = `${sourceId}/${corpusId}/${branch.trim()}`;
  return <section className="space-y-3">
    <h4 className="app-title font-semibold">{t("sources.setup.connectionTitle")}</h4>
    {corpora.length === 0 ? <Link className="app-link text-sm underline" to={appPaths.sourcesImport()}>{t("sources.setup.noCorpora")}</Link> : null}
    {workflows.status === "loading" ? <LoadingIndicator label={t("common.loading")} /> : null}
    {workflows.status === "failed" ? <ErrorNotice error={workflows.error} onRetry={reload} /> : null}
    {workflows.status !== "loaded" ? null : <form className={FORM_CARD_TIGHT_CLASS} onSubmit={(event) => { event.preventDefault(); submit(async () => {
      await createSourceConnection(sourceId, { corpusId, branch: branch.trim(), policy, workflow: chosenWorkflow }); setConnected(new Set(connected).add(connectionKey)); onChanged();
    }); }}>
      <fieldset className="space-y-2" disabled={state.status === "submitting"}>
        <Field label={t("sources.setup.source")}>{(control) => <select {...control} required className={FORM_SELECT_CLASS} value={sourceId} onChange={(event) => { setSource(event.target.value); }}>{sources.map((source) => <option key={source.id} value={source.id}>{source.name}</option>)}</select>}</Field>
        <Field label={t("sources.setup.corpus")}>{(control) => <select {...control} required className={FORM_SELECT_CLASS} value={corpusId} onChange={(event) => { setCorpus(event.target.value); }}>{corpora.map((corpus) => <option key={corpus.corpusId} value={corpus.corpusId}>{corpus.name}</option>)}</select>}</Field>
        <SetupText label={t("sources.connections.branch")} value={branch} onChange={setBranch} />
        <Field label={t("sources.setup.workflow")}>{(control) => <select {...control} required className={FORM_SELECT_CLASS} value={chosenWorkflow} onChange={(event) => { setWorkflow(event.target.value); }}><option value="">{t("sources.setup.chooseWorkflow")}</option>{workflows.value.workflows.map((workflow) => <option key={workflow.reference} value={workflow.reference}>{workflow.name}</option>)}</select>}</Field>
        <PolicyField value={policy} onChange={setPolicy} />
        <p className={FORM_HELP_TEXT_CLASS}>{t("sources.setup.hostHelp")}</p>
        <AppButton type="submit" disabled={!sourceId || !corpusId || !chosenWorkflow || !branch.trim() || connected.has(connectionKey)}>{t("sources.setup.connect")}</AppButton>
      </fieldset>
      {state.status === "succeeded" ? <p role="status">{t("sources.setup.connected")}</p> : null}
      {state.status === "failed" ? <ErrorNotice error={state.error} compact /> : null}
    </form>}
  </section>;
}
