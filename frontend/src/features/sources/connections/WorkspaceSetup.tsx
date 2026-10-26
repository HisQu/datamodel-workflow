import { useState } from "react";
import { useTranslation } from "react-i18next";
import { createProjectWorkspace, mountHostedSource, type HostedSource, type UpdatePolicy, type Workspace } from "../../../api/content/hostingApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import { FORM_CARD_TIGHT_CLASS, FORM_CONTROL_CLASS, FORM_HELP_TEXT_CLASS, FORM_SELECT_CLASS } from "../../../ui/styles/formStyles";
import { PolicyField, SetupText } from "./SetupFields";
import Field from "../../../ui/forms/Field";

export default function WorkspaceSetup({ projectId, sources, workspace, mayChange, onChanged }: { projectId: string; sources: readonly HostedSource[]; workspace: Workspace | null; mayChange: boolean; onChanged: () => void }) {
  const { t } = useTranslation();
  const [source, setSource] = useState("");
  const available = sources.filter((source) => !workspace?.mounts.some((mount) => mount.sourceId === source.id));
  const sourceId = available.some((item) => item.id === source) ? source : available[0]?.id ?? "";
  const [name, setName] = useState("");
  const [selection, setSelection] = useState("");
  const [policy, setPolicy] = useState<UpdatePolicy>("automatic");
  const { state, submit } = useSubmission();
  return <section className="space-y-3">
    <h4 className="app-title font-semibold">{t("sources.setup.workspaceTitle")}</h4>
    {workspace === null ? <>
      <p className={FORM_HELP_TEXT_CLASS}>{t("sources.setup.noWorkspace")}</p>
      {mayChange ? <AppButton disabled={state.status === "submitting"} onClick={() => { submit(async () => { await createProjectWorkspace(projectId); onChanged(); }); }}>{t("sources.setup.createWorkspace")}</AppButton> : null}
    </> : <>
      <p className={FORM_HELP_TEXT_CLASS}>{t("sources.setup.workspaceReady")}</p>
      <ul className="space-y-2 text-sm">{workspace.mounts.map((mount) => <li key={mount.sourceId} className="app-card p-3">
        <strong>{mount.name}</strong>{" · "}{sources.find((source) => source.id === mount.sourceId)?.name ?? mount.sourceId}
        <p>{t(`sources.connections.policies.${mount.policy}`)}{" · "}{mount.selection.join(", ") || t("sources.setup.noSelection")}</p>
        {mount.updateAvailable ? <p>{t("sources.setup.updateAvailable")}</p> : null}
      </li>)}</ul>
      {!mayChange || available.length === 0 ? null : <form className={FORM_CARD_TIGHT_CLASS} onSubmit={(event) => { event.preventDefault(); submit(async () => {
        await mountHostedSource(workspace.id, { sourceId, name: name.trim(), policy, selection: selection.split(/\r?\n/).map((path) => path.trim()).filter(Boolean) });
        setName(""); setSelection(""); onChanged();
      }); }}>
        <fieldset className="space-y-2" disabled={state.status === "submitting"}>
          <Field label={t("sources.setup.source")}>{(control) => <select {...control} className={FORM_SELECT_CLASS} value={sourceId} onChange={(event) => { setSource(event.target.value); }}>{available.map((source) => <option key={source.id} value={source.id}>{source.name}</option>)}</select>}</Field>
          <SetupText label={t("sources.setup.mountName")} value={name} onChange={setName} pattern="[A-Za-z0-9][A-Za-z0-9_.\-]{0,63}" />
          <Field label={t("sources.setup.selection")}>{(control) => <textarea {...control} className={FORM_CONTROL_CLASS} rows={3} value={selection} placeholder="rg_json" onChange={(event) => { setSelection(event.target.value); }} />}</Field>
          <p className={FORM_HELP_TEXT_CLASS}>{t("sources.setup.selectionHelp")}</p>
          <PolicyField value={policy} onChange={setPolicy} />
          <AppButton type="submit" disabled={!sourceId || !name.trim()}>{t("sources.setup.mount")}</AppButton>
        </fieldset>
      </form>}
    </>}
    {state.status === "failed" ? <ErrorNotice error={state.error} compact /> : null}
  </section>;
}
