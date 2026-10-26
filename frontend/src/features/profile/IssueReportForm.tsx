import { useState } from "react";
import { useTranslation } from "react-i18next";
import { reportIssue } from "../../api/issueReportsApi";
import ErrorNotice from "../../errors/ErrorNotice";
import { useSubmission } from "../../shared/state/useSubmission";
import AppButton from "../../ui/buttons/AppButton";
import StatusMessage from "../../ui/feedback/StatusMessage";
import { FORM_CONTROL_CLASS, FORM_HELP_TEXT_CLASS } from "../../ui/styles/formStyles";
import Field from "../../ui/forms/Field";

const ISSUE_TITLE_MAX_LENGTH = 120;

/** Report a problem to DMW's own issue list (FR-VERSION-6). */
export default function IssueReportForm() {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  const [title, setTitle] = useState("");
  const [body, setBody] = useState("");
  const { state, submit } = useSubmission();
  const submitting = state.status === "submitting";

  const close = () => {
    setOpen(false);
    setTitle("");
    setBody("");
  };

  return (
    <div className="mt-6 border-t border-[var(--app-border)] pt-5">
      <div className="flex items-center justify-between gap-3">
        <div>
          <h2 className="app-title text-base font-semibold">{t("profile.issueReportTitle")}</h2>
          <p className="app-text-muted mt-1 text-sm">{t("profile.issueReportHint")}</p>
        </div>
        <AppButton
          onClick={() => {
            setOpen(!open);
          }}
          variant="secondary"
          size="sm"
          aria-expanded={open}
        >
          {t("profile.reportIssue")}
        </AppButton>
      </div>

      {open ? (
        <form
          className="mt-4 space-y-3"
          onSubmit={(event) => {
            event.preventDefault();
            submit(async () => {
              await reportIssue({ title: title.trim(), body: body.trim() });
              close();
            });
          }}
        >
          <fieldset disabled={submitting} className="space-y-3">
            <div>
              <Field id="profile-issue-title" label={t("profile.issueTitleLabel")}>
                {(control) => (
                  <input
                    {...control}
                    type="text"
                    value={title}
                    onChange={(event) => {
                      setTitle(event.target.value);
                    }}
                    maxLength={ISSUE_TITLE_MAX_LENGTH}
                    className={FORM_CONTROL_CLASS}
                    placeholder={t("profile.issueTitlePlaceholder")}
                    required
                  />
                )}
              </Field>
            </div>
            <div>
              <Field id="profile-issue-report" label={t("profile.issueBodyLabel")}>
                {(control) => (
                  <textarea
                    {...control}
                    value={body}
                    onChange={(event) => {
                      setBody(event.target.value);
                    }}
                    rows={7}
                    className={FORM_CONTROL_CLASS}
                    placeholder={t("profile.issueBodyPlaceholder")}
                    required
                  />
                )}
              </Field>
              <p className={FORM_HELP_TEXT_CLASS}>{t("profile.issueBodyHelp")}</p>
            </div>
            <div className="flex justify-end gap-2">
              <AppButton type="button" onClick={close} variant="ghost" size="sm">
                {t("common.cancel")}
              </AppButton>
              <AppButton type="submit" variant="primary" size="sm" disabled={title.trim() === "" || body.trim() === ""}>
                {submitting ? t("profile.issueReportSending") : t("profile.issueReportSubmit")}
              </AppButton>
            </div>
          </fieldset>
        </form>
      ) : null}

      {state.status === "succeeded" ? (
        <StatusMessage tone="success" className="mt-3">{t("profile.issueReportSent")}</StatusMessage>
      ) : null}
      {state.status === "failed" ? <ErrorNotice error={state.error} className="mt-3" /> : null}
    </div>
  );
}
