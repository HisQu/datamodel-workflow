import { useState, type SubmitEvent } from "react";
import { useTranslation } from "react-i18next";
import type { DatasetMetadata } from "../../../api/knowledgeData/knowledgeDataDecoders";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import { FORM_COMPACT_CONTROL_CLASS } from "../../../ui/styles/formStyles";
import Field from "../../../ui/forms/Field";

const EMPTY: DatasetMetadata = { title: "", description: "", licence: "CC-BY-4.0", keywords: [] };

/**
 * A dataset's title, description, licence and keywords (NFR-2: every dataset has a
 * licence). They go into the dataset's next version; existing versions keep theirs.
 */
export default function DatasetMetadataForm({
  initial = EMPTY,
  submitLabel,
  onSubmit,
}: {
  initial?: DatasetMetadata;
  submitLabel: string;
  onSubmit: (metadata: DatasetMetadata) => Promise<void>;
}) {
  const { t } = useTranslation();
  const submission = useSubmission();
  const [title, setTitle] = useState(initial.title);
  const [description, setDescription] = useState(initial.description);
  const [licence, setLicence] = useState(initial.licence);
  const [keywords, setKeywords] = useState(initial.keywords.join(", "));
  const submit = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();
    submission.submit(() =>
      onSubmit({
        title: title.trim(),
        description: description.trim(),
        licence: licence.trim(),
        keywords: keywords.split(",").map((keyword) => keyword.trim()).filter((keyword) => keyword !== ""),
      }),
    );
  };

  return (
    <form className="space-y-2" onSubmit={submit}>
      <Field label={t("data.dataset.fields.title")}>
        {(control) => (
          <input {...control} className={FORM_COMPACT_CONTROL_CLASS} value={title} required maxLength={200} onChange={(event) => { setTitle(event.target.value); }} />
        )}
      </Field>
      <Field label={t("data.dataset.fields.description")}>
        {(control) => (
          <textarea {...control} className={FORM_COMPACT_CONTROL_CLASS} rows={2} value={description} onChange={(event) => { setDescription(event.target.value); }} />
        )}
      </Field>
      <Field label={t("data.dataset.fields.licence")} hint={t("data.dataset.fields.licenceHelp")}>
        {(control) => (
          <input {...control} className={FORM_COMPACT_CONTROL_CLASS} value={licence} required onChange={(event) => { setLicence(event.target.value); }} />
        )}
      </Field>
      <Field label={t("data.dataset.fields.keywords")} hint={t("data.dataset.fields.keywordsHelp")}>
        {(control) => (
          <input {...control} className={FORM_COMPACT_CONTROL_CLASS} value={keywords} onChange={(event) => { setKeywords(event.target.value); }} />
        )}
      </Field>
      {submission.state.status === "failed" ? <ErrorNotice error={submission.state.error} compact={true} /> : null}
      <AppButton type="submit" size="sm" variant="primary" disabled={submission.state.status === "submitting" || title.trim() === ""}>
        {submitLabel}
      </AppButton>
    </form>
  );
}
