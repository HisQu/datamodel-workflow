import { useId, useState, type ClipboardEvent, type SubmitEvent } from "react";
import { useTranslation } from "react-i18next";
import { reportIssue } from "../../api/issueReportsApi";
import ErrorNotice from "../../errors/ErrorNotice";
import { ISSUE_REPORT_REFERENCE_PARAMETER } from "../../shared/routing/appPaths";
import { useSubmission } from "../../shared/state/useSubmission";
import { useUnsavedDraft } from "../processAuthoring/draft/useUnsavedDraft";
import { usePaneQuery } from "../../shell/workspace";
import AppButton from "../../ui/buttons/AppButton";
import ImageStrip from "../../ui/content/ImageStrip";
import LoadingIndicator from "../../ui/feedback/LoadingIndicator";
import StatusMessage from "../../ui/feedback/StatusMessage";
import Field from "../../ui/forms/Field";
import FileDropzone from "../../ui/forms/FileDropzone";
import { FORM_CONTROL_CLASS } from "../../ui/styles/formStyles";
import TextArea from "../../ui/forms/TextArea";
import { MAXIMUM_REPORT_PICTURES, useReportPictures } from "./useReportPictures";

const ISSUE_TITLE_MAX_LENGTH = 120;

/**
 * `/report-a-problem[?reference=<request>]`: "Report a problem" to DMW's own issue list
 * (FR-VERSION-6, F13). It opens beside the page it is about, so the error stays in view, and
 * no navigation lists it (F13, interpretation recorded there). An error's reference starts the
 * description, so the team can find the request in its logs. Pictures are pasted or dropped,
 * with no file dialog (#225), and sent after the report.
 */
export default function IssueReportPage() {
  const [query] = usePaneQuery();
  const reference = query.get(ISSUE_REPORT_REFERENCE_PARAMETER);
  // Another error's link starts a fresh report.
  return <IssueReportForm key={reference ?? ""} reference={reference} />;
}

function IssueReportForm({ reference }: { reference: string | null }) {
  const { t } = useTranslation();
  const headingId = useId();
  const [title, setTitle] = useState("");
  const [body, setBody] = useState(() =>
    reference === null ? "" : t("issueReports.bodyWithReference", { reference }),
  );
  const pictures = useReportPictures();
  const [issueId, setIssueId] = useState<string | null>(null);
  const { state, submit } = useSubmission();
  // A page, not a modal: leaving it with a half-written report, or a picture not sent, asks
  // first, through the one draft guard.
  const { markSaved } = useUnsavedDraft({ title, body, pictures: pictures.pictures.map((picture) => picture.key) });
  const pending = state.status === "submitting";
  const sent = issueId !== null && !pending;
  const failed = pictures.pictures.flatMap((picture, index) =>
    picture.failure === null ? [] : [{ number: index + 1, failure: picture.failure }],
  );

  // The report first, then each picture; sending again sends only what has not arrived.
  const send = () => {
    submit(async () => {
      const reported = issueId ?? (await reportIssue({ title: title.trim(), body: body.trim() }));
      setIssueId(reported);
      if (await pictures.send(reported)) markSaved();
    });
  };
  const handleSubmit = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();
    // A picture still being prepared would be left out.
    if (!pictures.preparing) send();
  };
  const pastePictures = (event: ClipboardEvent<HTMLFormElement>) => {
    const files = [...event.clipboardData.files];
    // While sending, a picture would miss the report: the send has its list already.
    if (pending || files.length === 0) return;
    event.preventDefault();
    pictures.add(files);
  };

  return (
    <section className="app-card mx-auto my-4 w-full max-w-2xl space-y-4 p-6 shadow-sm" aria-labelledby={headingId}>
      <header>
        <h2 id={headingId} className="app-title text-lg font-semibold">
          {t("issueReports.title")}
        </h2>
        <p className="app-text-muted text-sm">{t("issueReports.hint")}</p>
      </header>
      {sent ? (
        <>
          <StatusMessage tone="success">{t("issueReports.sent")}</StatusMessage>
          {failed.map(({ number, failure }) => (
            <ErrorNotice
              key={number}
              error={failure}
              title={t("issueReports.pictureFailed", { name: t("common.pictures.name", { number }) })}
              onRetry={send}
            />
          ))}
        </>
      ) : (
        <form onSubmit={handleSubmit} onPaste={pastePictures}>
          <fieldset disabled={pending} className="space-y-3">
            <Field label={t("issueReports.titleLabel")}>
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
                  placeholder={t("issueReports.titlePlaceholder")}
                  required
                />
              )}
            </Field>
            <Field label={t("issueReports.bodyLabel")} hint={t("issueReports.bodyHelp")}>
              {(control) => (
                <TextArea
                  {...control}
                  value={body}
                  onChange={(event) => {
                    setBody(event.target.value);
                  }}
                  rows={7}
                  className={FORM_CONTROL_CLASS}
                  placeholder={t("issueReports.bodyPlaceholder")}
                  required
                />
              )}
            </Field>
            <Field label={t("issueReports.picturesLabel")}>
              {(control) => (
                <FileDropzone
                  control={control}
                  picked={null}
                  onPick={(picked) => {
                    if (picked !== null) pictures.add(picked.files.map(({ file }) => file));
                  }}
                  folders={false}
                  chooser={false}
                  hint={t("issueReports.picturesHint", { count: MAXIMUM_REPORT_PICTURES })}
                  disabled={pending || pictures.pictures.length >= MAXIMUM_REPORT_PICTURES}
                />
              )}
            </Field>
            {pictures.preparing ? (
              <div role="status">
                <LoadingIndicator label={t("common.loading")} />
              </div>
            ) : null}
            {pictures.refused.length === 0 ? null : (
              <StatusMessage tone="warning">
                {pictures.refused.map(({ name, reason }, index) => (
                  <p key={index} className="break-all">
                    {t(`issueReports.pictureRefused.${reason}`, { name, count: MAXIMUM_REPORT_PICTURES })}
                  </p>
                ))}
              </StatusMessage>
            )}
            <ImageStrip images={pictures.pictures} onRemove={pictures.remove} />
            {state.status === "failed" ? <ErrorNotice error={state.error} /> : null}
            <div className="flex justify-end">
              <AppButton
                type="submit"
                variant="primary"
                size="sm"
                disabled={pending || pictures.preparing || title.trim() === "" || body.trim() === ""}
              >
                {pending ? t("issueReports.sending") : t("issueReports.submit")}
              </AppButton>
            </div>
          </fieldset>
        </form>
      )}
    </section>
  );
}
