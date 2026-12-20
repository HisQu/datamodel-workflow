import { useState, type SubmitEvent } from "react";
import { useTranslation } from "react-i18next";
import type { Decision } from "../../api/access/decisions";
import { renameProject } from "../../api/projectLifecycleApi";
import ErrorNotice from "../../errors/ErrorNotice";
import { useSubmission } from "../../shared/state/useSubmission";
import AppButton from "../../ui/buttons/AppButton";
import BlockedState from "../../ui/feedback/BlockedState";
import { requirementOf } from "../../ui/feedback/requirement";
import Field from "../../ui/forms/Field";
import { FORM_CONTROL_CLASS } from "../../ui/styles/formStyles";
import { useProjects } from "../projectContext";

interface ProjectNameFieldProps {
  projectId: string;
  projectName: string;
  /** The server's decision on renaming, which it takes as the one on changing the project's settings (`project_lifecycle.py`). */
  renaming: Decision;
  onChanged: () => void;
}

/** The project's name, renamed where the server allows it; elsewhere shown, with why it can't be renamed (P-B, GS-8),
 * and in a project nobody renames, such as DMW's own, only shown. */
export default function ProjectNameField({ projectId, projectName, renaming, onChanged }: ProjectNameFieldProps) {
  const { t } = useTranslation();
  const [name, setName] = useState(projectName);
  const { state, submit, reset } = useSubmission();
  const { reloadProjects } = useProjects();
  const saving = state.status === "submitting";
  const requirement = requirementOf(t, renaming);
  const mayRename = requirement.shown && requirement.reason === null;
  const save = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!mayRename) return;
    submit(async () => {
      await renameProject(projectId, name.trim());
      reloadProjects();
      onChanged();
    });
  };
  // Refused, the field shows the saved name, and the refusal, whose Ask is a form of its own, stands outside this one.
  return (
    <div className="space-y-3">
      <form onSubmit={save} className="space-y-3">
        <Field label={t("projects.settings.name")}>
          {(control) => (
            <input
              {...control}
              className={FORM_CONTROL_CLASS}
              value={mayRename ? name : projectName}
              required
              disabled={saving || !mayRename}
              onChange={(event) => {
                setName(event.target.value);
                reset();
              }}
            />
          )}
        </Field>
        {mayRename ? (
          <AppButton type="submit" disabled={saving || name.trim() === "" || name.trim() === projectName}>
            {t("common.settings.save")}
          </AppButton>
        ) : null}
      </form>
      {/* Outside the form too: a refusal the server answers with may carry Ask, a form of its own. */}
      {state.status === "failed" ? <ErrorNotice error={state.error} /> : null}
      {requirement.shown ? <BlockedState decision={renaming} action={t("projects.settings.renaming")} /> : null}
    </div>
  );
}
