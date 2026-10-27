import { useState, type SubmitEvent } from "react";
import { useTranslation } from "react-i18next";
import { reportIssue } from "../../api/issueReportsApi";
import ErrorNotice from "../../errors/ErrorNotice";
import { useSubmission } from "../../shared/state/useSubmission";
import AppButton from "../../ui/buttons/AppButton";
import StatusMessage from "../../ui/feedback/StatusMessage";
import Field from "../../ui/forms/Field";
import ModalShell from "../../ui/overlays/ModalShell";
import { FORM_CONTROL_CLASS } from "../../ui/styles/formStyles";
import type { IssueReportPrefill } from "./issueReportContext";

const ISSUE_TITLE_MAX_LENGTH = 120;

/** "Report a problem" to DMW's own issue list (FR-VERSION-6, F13). An error's reference
 * starts the description, so the team can find the request in its logs. */
export default function IssueReportDialog({ prefill, onClose }: { prefill: IssueReportPrefill; onClose: () => void }) {
  const { t } = useTranslation();
  const [title, setTitle] = useState("");
  const [body, setBody] = useState(() =>
    prefill.reference === undefined ? "" : t("issueReports.bodyWithReference", { reference: prefill.reference }),
  );
  const { state, submit } = useSubmission();
  const pending = state.status === "submitting";
  const sent = state.status === "succeeded";
  const formId = "issue-report-form";

  const handleSubmit = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();
    submit(() => reportIssue({ title: title.trim(), body: body.trim() }));
  };

  return (
    <ModalShell
      title={t("issueReports.title")}
      subtitle={t("issueReports.hint")}
      onClose={onClose}
      closeDisabled={pending}
      size="xl"
      footer={
        <div className="flex justify-end gap-2">
          {sent ? (
            <AppButton variant="primary" size="sm" onClick={onClose}>{t("common.close")}</AppButton>
          ) : (
            <>
              <AppButton variant="secondary" size="sm" disabled={pending} onClick={onClose}>{t("common.cancel")}</AppButton>
              <AppButton type="submit" form={formId} variant="primary" size="sm" disabled={pending || title.trim() === "" || body.trim() === ""}>
                {pending ? t("issueReports.sending") : t("issueReports.submit")}
              </AppButton>
            </>
          )}
        </div>
      }
    >
      {sent ? (
        <StatusMessage tone="success">{t("issueReports.sent")}</StatusMessage>
      ) : (
        <form id={formId} onSubmit={handleSubmit}>
          <fieldset disabled={pending} className="space-y-3">
            <Field label={t("issueReports.titleLabel")}>
              {(control) => (
                <input
                  {...control}
                  type="text"
                  value={title}
                  onChange={(event) => { setTitle(event.target.value); }}
                  maxLength={ISSUE_TITLE_MAX_LENGTH}
                  className={FORM_CONTROL_CLASS}
                  placeholder={t("issueReports.titlePlaceholder")}
                  required
                />
              )}
            </Field>
            <Field label={t("issueReports.bodyLabel")} hint={t("issueReports.bodyHelp")}>
              {(control) => (
                <textarea
                  {...control}
                  value={body}
                  onChange={(event) => { setBody(event.target.value); }}
                  rows={7}
                  className={FORM_CONTROL_CLASS}
                  placeholder={t("issueReports.bodyPlaceholder")}
                  required
                />
              )}
            </Field>
            {state.status === "failed" ? <ErrorNotice error={state.error} /> : null}
          </fieldset>
        </form>
      )}
    </ModalShell>
  );
}
