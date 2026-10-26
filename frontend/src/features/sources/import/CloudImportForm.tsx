import { useState, type SubmitEvent } from "react";
import { useTranslation } from "react-i18next";
import { fetchSourceMirror, importFromCloud, type UpdatePolicy } from "../../../api/content/hostingApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import ChoiceCard from "../../../ui/forms/ChoiceCard";
import Field from "../../../ui/forms/Field";
import FieldGroup from "../../../ui/forms/FieldGroup";
import { FORM_CONTROL_CLASS, FORM_SELECT_CLASS } from "../../../ui/styles/formStyles";
import { openTargetCorpus } from "./corpusImport";
import CorpusTargetFields from "./CorpusTargetFields";
import SourceImportSummary, { type SourceImportOutcome } from "./SourceImportSummary";
import UpdateWorkflowField from "./UpdateWorkflowField";
import { useCorpusTarget, useUpdateWorkflow } from "./importSetup";

const POLICIES: readonly UpdatePolicy[] = ["automatic", "on_demand"];
/** How often DMW looks for new commits; `""` is only when someone asks. */
const INTERVALS = { "": null, hourly: 3600, daily: 86_400, weekly: 604_800 } as const;
type IntervalChoice = keyof typeof INTERVALS;

/**
 * Cloud (web-app.md WA-5): one form for the repository, the corpus and the update policy; one
 * action creates the hosted source, its mirror and the connection (content.md D-18), then
 * fetches once.
 */
export default function CloudImportForm({ projectId, onImported }: { projectId: string; onImported: () => void }) {
  const { t } = useTranslation();
  const corpus = useCorpusTarget(projectId, "fromInput");
  const update = useUpdateWorkflow(projectId);
  const [remote, setRemote] = useState("");
  const [policy, setPolicy] = useState<UpdatePolicy>("automatic");
  const [branch, setBranch] = useState("main");
  // Daily by default: with "only when asked", an automatic connection would fetch once and then never again.
  const [fetchInterval, setFetchInterval] = useState<IntervalChoice>("daily");
  const [outcome, setOutcome] = useState<SourceImportOutcome | null>(null);
  const { state, submit } = useSubmission();

  const handleSubmit = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();
    const target = corpus.target();
    const workflow = update.workflow;
    if (target === null || workflow === null) return;
    setOutcome(null);
    submit(async () => {
      try {
        const opened = await openTargetCorpus(target);
        corpus.imported(opened.corpusId, "fromInput");
        const source = await importFromCloud(projectId, { remote: remote.trim(), corpusId: opened.corpusId, policy, branch: branch.trim(), intervalSeconds: INTERVALS[fetchInterval], workflow });
        // The new connection shows in the list now; its update follows the first fetch.
        onImported();
        let firstFetch: "fetched" | "unchanged" | "failed";
        try {
          firstFetch = await fetchSourceMirror(source.sourceId);
        } catch {
          firstFetch = "failed";
        }
        setOutcome({ kind: "cloud", corpusName: opened.name, source, firstFetch });
        setRemote("");
      } finally {
        corpus.reloadCorpora();
      }
    });
  };

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      <fieldset disabled={state.status === "submitting"} className="space-y-4">
        <Field label={t("sources.import.cloud.remote")} hint={t("sources.import.cloud.remoteHint")}>
          {(control) => <input {...control} required className={FORM_CONTROL_CLASS} placeholder="https://example.org/team/letters.git" value={remote} onChange={(event) => { setRemote(event.target.value); }} />}
        </Field>
        <CorpusTargetFields {...corpus.fields} allowReplaceSegmentation={false} />
        <FieldGroup legend={t("sources.import.cloud.policy")} className="grid gap-2 sm:grid-cols-2">
          {POLICIES.map((option) => (
            <ChoiceCard key={option} name="cloud-policy" checked={policy === option} onChoose={() => { setPolicy(option); }}
              title={t(`sources.import.cloud.policies.${option}`)} description={t(`sources.import.cloud.policyHints.${option}`)} />
          ))}
        </FieldGroup>
        <details className="space-y-3">
          <summary className="app-label cursor-pointer list-item">{t("sources.import.advanced")}</summary>
          <Field label={t("sources.import.cloud.branch")}>
            {(control) => <input {...control} required className={FORM_CONTROL_CLASS} value={branch} onChange={(event) => { setBranch(event.target.value); }} />}
          </Field>
          <Field label={t("sources.import.cloud.interval")}>
            {(control) => (
              <select {...control} className={FORM_SELECT_CLASS} value={fetchInterval} onChange={(event) => { setFetchInterval((Object.keys(INTERVALS) as IntervalChoice[]).find((key) => key === event.target.value) ?? ""); }}>
                {(Object.keys(INTERVALS) as IntervalChoice[]).map((key) => <option key={key} value={key}>{t(`sources.import.cloud.intervals.${key === "" ? "asked" : key}`)}</option>)}
              </select>
            )}
          </Field>
          <UpdateWorkflowField choice={update} />
        </details>
        {update.missing ? <p className="app-error-text text-sm">{t("sources.import.noWorkflow")}</p> : null}
      </fieldset>
      {state.status === "submitting" ? <p role="status" className="app-help-text">{t("sources.import.cloud.working")}</p> : null}
      {state.status === "failed" ? <ErrorNotice error={state.error} /> : null}
      {outcome === null ? null : <SourceImportSummary outcome={outcome} />}
      <AppButton type="submit" variant="primary" disabled={state.status === "submitting" || update.workflow === null || remote.trim() === ""}>
        {t("sources.import.cloud.submit")}
      </AppButton>
    </form>
  );
}
