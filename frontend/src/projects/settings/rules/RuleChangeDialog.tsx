import { useId, useState } from "react";
import { useTranslation } from "react-i18next";
import { changeProjectRule, type ProjectRule } from "../../../api/projectRulesApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import HelpArticleLink from "../../../features/help/HelpArticleLink";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import Field from "../../../ui/forms/Field";
import FieldGroup from "../../../ui/forms/FieldGroup";
import OptionLabel from "../../../ui/forms/OptionLabel";
import ModalShell from "../../../ui/overlays/ModalShell";
import { FORM_CONTROL_CLASS } from "../../../ui/styles/formStyles";
import { ruleText } from "../settingsTexts";

/** The server's limit on a reason (accounts `REASON_MAXIMUM_LENGTH`). */
const MAXIMUM_REASON_CHARACTERS = 500;

interface RuleChangeDialogProps {
  projectId: string;
  rule: ProjectRule;
  onChanged: () => void;
  onClose: () => void;
}

/** Changes one project rule. The reason is required: it is the rule's history (PS-1). */
export default function RuleChangeDialog({ projectId, rule, onChanged, onClose }: RuleChangeDialogProps) {
  const { t } = useTranslation();
  const fieldId = useId();
  const [value, setValue] = useState(rule.value);
  const [reason, setReason] = useState("");
  const { state, submit } = useSubmission();
  const pending = state.status === "submitting";
  const title = ruleText(t, rule.name, "title");

  return (
    <ModalShell
      title={t("projects.settings.rules.changeTitle", { rule: title })}
      onClose={onClose}
      closeDisabled={pending}
      size="lg"
      footer={
        <div className="flex justify-end gap-2">
          <AppButton variant="secondary" size="sm" disabled={pending} onClick={onClose}>{t("common.cancel")}</AppButton>
          <AppButton
            variant="primary"
            size="sm"
            disabled={pending || value === rule.value || reason.trim() === ""}
            onClick={() => {
              submit(async () => {
                await changeProjectRule(projectId, rule.name, value, reason.trim());
                onChanged();
                onClose();
              });
            }}
          >
            {t("projects.settings.rules.save")}
          </AppButton>
        </div>
      }
    >
      <div className="space-y-4">
        <p className="text-sm">{ruleText(t, rule.name, "description")}</p>
        <HelpArticleLink article="executableItems" />
        <FieldGroup legend={title} legendHidden={true}>
          {rule.allowedValues.map((choice) => (
            <OptionLabel key={choice} align="start">
              <input type="radio" name={`${fieldId}-value`} checked={value === choice} onChange={() => { setValue(choice); }} />
              <span>
                {ruleText(t, rule.name, `values.${choice}`)}
                {choice === rule.installationDefault ? <span className="app-text-muted"> · {t("projects.settings.rules.installationDefault")}</span> : null}
              </span>
            </OptionLabel>
          ))}
        </FieldGroup>
        <Field label={t("projects.settings.rules.reason")} hint={t("projects.settings.rules.reasonHint")}>
          {(control) => (
            <textarea {...control} className={FORM_CONTROL_CLASS} rows={3} maxLength={MAXIMUM_REASON_CHARACTERS} value={reason} required
              onChange={(event) => { setReason(event.target.value); }} />
          )}
        </Field>
        {state.status === "failed" ? <ErrorNotice error={state.error} /> : null}
      </div>
    </ModalShell>
  );
}
