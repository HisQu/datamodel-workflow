import { useId, useState, type SubmitEvent } from "react";
import { useTranslation } from "react-i18next";
import { addProjectMember, PROJECT_ROLE_CHOICES, type ProjectRole } from "../../../api/projectsApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import Field from "../../../ui/forms/Field";
import { FORM_CARD_TIGHT_CLASS, FORM_CONTROL_CLASS, FORM_SELECT_CLASS } from "../../../ui/styles/formStyles";

/** Adds someone who already has a DMW account to the project, by email (F-11). */
export default function AddMemberForm({ projectId, initialRole, onAdded }: { projectId: string; initialRole: ProjectRole; onAdded: () => void }) {
  const { t } = useTranslation();
  const fieldId = useId();
  const [email, setEmail] = useState("");
  const [role, setRole] = useState<ProjectRole>(initialRole);
  // A changed project default preselects anew; the typed email stays.
  const [shownDefault, setShownDefault] = useState(initialRole);
  if (shownDefault !== initialRole) {
    setShownDefault(initialRole);
    setRole(initialRole);
  }
  const { state, submit } = useSubmission();

  const handleSubmit = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();
    submit(async () => {
      await addProjectMember(projectId, email.trim(), role);
      setEmail("");
      onAdded();
    });
  };

  return (
    <form onSubmit={handleSubmit} className={FORM_CARD_TIGHT_CLASS}>
      <h4 className="app-title text-base font-semibold">{t("projects.members.add.title")}</h4>
      <Field id={`${fieldId}-email`} label={t("projects.members.add.email")}>
        {(control) => (
          <input {...control} type="email" className={FORM_CONTROL_CLASS} value={email} onChange={(event) => { setEmail(event.target.value); }} required />
        )}
      </Field>
      <Field id={`${fieldId}-role`} label={t("projects.members.role")}>
        {(control) => (
          <select {...control} className={FORM_SELECT_CLASS} value={role} onChange={(event) => { setRole(event.target.value as ProjectRole); }}>
            {PROJECT_ROLE_CHOICES.map((choice) => (
              <option key={choice} value={choice}>{t(`permissionHistory.roles.${choice}`)}</option>
            ))}
          </select>
        )}
      </Field>
      {state.status === "failed" ? <ErrorNotice error={state.error} /> : null}
      <AppButton type="submit" variant="secondary" size="sm" disabled={state.status === "submitting" || email.trim() === ""}>
        {state.status === "submitting" ? t("login.pleaseWait") : t("projects.members.add.submit")}
      </AppButton>
    </form>
  );
}
