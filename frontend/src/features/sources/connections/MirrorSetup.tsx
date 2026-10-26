import { useState } from "react";
import { useTranslation } from "react-i18next";
import { configureSourceMirror, createHostedSource, fetchSourceMirror, type HostedSource } from "../../../api/content/hostingApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import { FORM_CARD_TIGHT_CLASS, FORM_CONTROL_CLASS, FORM_HELP_TEXT_CLASS, FORM_SELECT_CLASS } from "../../../ui/styles/formStyles";
import { SetupText } from "./SetupFields";
import Field from "../../../ui/forms/Field";

/** Separate writes expose the source before mirror configuration or a long fetch can fail. */
export default function MirrorSetup({ projectId, sources, onChanged }: { projectId: string; sources: readonly HostedSource[]; onChanged: () => void }) {
  const { t } = useTranslation();
  const [name, setName] = useState("");
  const [selected, setSelected] = useState("");
  const sourceId = selected || sources[0]?.id || "";
  const [remote, setRemote] = useState("");
  const [branch, setBranch] = useState("main");
  const [interval, setInterval] = useState("");
  const [outcome, setOutcome] = useState<string | null>(null);
  const creation = useSubmission();
  const mirror = useSubmission();
  return <section className="space-y-3">
    <h4 className="app-title font-semibold">{t("sources.setup.sourceTitle")}</h4>
    <form className={FORM_CARD_TIGHT_CLASS} onSubmit={(event) => { event.preventDefault(); creation.submit(async () => {
      const source = await createHostedSource(projectId, name.trim()); setSelected(source.id); setName(""); onChanged();
    }); }}>
      <fieldset className="space-y-2" disabled={creation.state.status === "submitting"}>
        <SetupText label={t("sources.setup.sourceName")} value={name} onChange={setName} />
        <AppButton type="submit" disabled={!name.trim()}>{t("sources.setup.createSource")}</AppButton>
      </fieldset>
      {creation.state.status === "failed" ? <ErrorNotice error={creation.state.error} compact /> : null}
    </form>
    {sources.length === 0 ? null : <form className={FORM_CARD_TIGHT_CLASS} onSubmit={(event) => { event.preventDefault(); setOutcome(null); mirror.submit(async () => {
      await configureSourceMirror(sourceId, remote.trim(), branch.trim(), interval === "" ? null : Number(interval));
      setOutcome(t("sources.setup.mirrorSaved"));
    }); }}>
      <fieldset className="space-y-2" disabled={mirror.state.status === "submitting"}>
        <Field label={t("sources.setup.source")}>{(control) => <select {...control} className={FORM_SELECT_CLASS} value={sourceId} onChange={(event) => { setSelected(event.target.value); setOutcome(null); }}>{sources.map((source) => <option key={source.id} value={source.id}>{source.name}</option>)}</select>}</Field>
        <SetupText label={t("sources.setup.remote")} value={remote} onChange={setRemote} placeholder="https://example.org/fictional/source.git" />
        <SetupText label={t("sources.connections.branch")} value={branch} onChange={setBranch} />
        <p className={FORM_HELP_TEXT_CLASS}>{t("sources.setup.mirrorHelp")}</p>
        <Field label={t("sources.setup.interval")}>{(control) => <input {...control} className={FORM_CONTROL_CLASS} type="number" min={1} step={1} value={interval} onChange={(event) => { setInterval(event.target.value); }} />}</Field>
        <div className="flex gap-2">
          <AppButton type="submit" disabled={!remote.trim() || !branch.trim()}>{t("sources.setup.saveMirror")}</AppButton>
          <AppButton onClick={() => { setOutcome(null); mirror.submit(async () => { const status = await fetchSourceMirror(sourceId); setOutcome(t(`sources.setup.fetch.${status}`)); onChanged(); }); }}>{t("sources.setup.fetchNow")}</AppButton>
        </div>
      </fieldset>
      {mirror.state.status === "submitting" ? <p role="status" className={FORM_HELP_TEXT_CLASS}>{t("sources.setup.fetching")}</p> : null}
      {outcome === null ? null : <p role="status" className={FORM_HELP_TEXT_CLASS}>{outcome}</p>}
      {mirror.state.status === "failed" ? <ErrorNotice error={mirror.state.error} compact /> : null}
    </form>}
  </section>;
}
