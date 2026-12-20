import { useId } from "react";
import { useTranslation } from "react-i18next";
import EmptyState from "../../../ui/feedback/EmptyState";
import Field from "../../../ui/forms/Field";
import OptionLabel from "../../../ui/forms/OptionLabel";
import { FORM_COMPACT_CONTROL_CLASS, FORM_HELP_TEXT_CLASS, FORM_SELECT_CLASS } from "../../../ui/styles/formStyles";
import { processTerm } from "../../../api/content/processTerms";
import type { DataModelChange } from "../../ontology/modelVersions";
import { classText } from "../../workflows/inputCards/typeWords";
import { ContentVersionName, versionOptionText } from "../../versions";
import type { AcceptedChoice } from "../datasets/acceptedResults";
import type { ResultSummary } from "../datasets/resultSummary";
import AcceptedResultsPicker from "./AcceptedResultsPicker";
import { dataModelRelation } from "./releaseContext";
import type { ReleaseDraft } from "./releaseRequest";
import TextArea from "../../../ui/forms/TextArea";

type DraftChange = (change: Partial<ReleaseDraft>) => void;

/**
 * Step 1: the content version whose data model the release is checked against, offered only
 * where the data model changed (Johannes, 12 Nov 11:42), and how it stands to the current content
 * version, the Data model page's "Latest"; the accepted results; and what a release holds.
 */
export function WhatStep({
  projectId,
  draft,
  onChange,
  versions,
  current,
  choices,
  summaries,
}: {
  projectId: string;
  draft: ReleaseDraft;
  onChange: DraftChange;
  versions: readonly DataModelChange[];
  current: string | null;
  choices: readonly AcceptedChoice[];
  summaries: ReadonlyMap<string, ResultSummary>;
}) {
  const { t, i18n } = useTranslation();
  const headingId = useId();
  const relation = dataModelRelation(versions, draft.modelVersion, current);
  if (versions.length === 0) {
    return <EmptyState size="small">{t("data.release.noModelVersion")}</EmptyState>;
  }
  return (
    <div className="space-y-4">
      <Field label={classText(processTerm("ContentVersion"), t)} hint={t("data.release.modelVersionHint")}>
        {(control) => (
          <select
            {...control}
            className={FORM_SELECT_CLASS}
            value={draft.modelVersion ?? ""}
            onChange={(event) => {
              onChange({ modelVersion: event.target.value });
            }}
          >
            {versions.map((version, index) => (
              <option key={version.commit} value={version.commit}>
                {versionOptionText(
                  t,
                  null,
                  version.label,
                  index === 0 ? [t("data.release.latestChange")] : [],
                  i18n.resolvedLanguage,
                )}
              </option>
            ))}
          </select>
        )}
      </Field>
      {current === null || relation === null ? null : (
        <p className="app-text-muted text-sm">
          {t("data.release.currentVersion")} <ContentVersionName projectId={projectId} reference={current} /> ·{" "}
          {t(`data.release.relation.${relation}`)}
        </p>
      )}
      <section className="space-y-1" aria-labelledby={headingId}>
        <h4 id={headingId} className="app-subsection-title text-sm">
          {t("data.release.results")}
        </h4>
        <AcceptedResultsPicker
          projectId={projectId}
          choices={choices}
          summaries={summaries}
          overrides={draft.overrides}
          onChange={(overrides) => {
            onChange({ overrides });
          }}
        />
      </section>
      <p className={FORM_HELP_TEXT_CLASS}>{t("data.release.holds")}</p>
    </div>
  );
}

/** Step 2: title, licence and description, taken from the last release. */
export function MetadataStep({
  draft,
  onChange,
  firstRelease,
}: {
  draft: ReleaseDraft;
  onChange: DraftChange;
  firstRelease: boolean;
}) {
  const { t } = useTranslation();
  return (
    <div className="space-y-3">
      <p className="app-text-muted text-sm">
        {firstRelease ? t("data.release.metadataFirst") : t("data.release.metadataFromLast")}
      </p>
      <Field label={t("data.dataset.fields.title")}>
        {(control) => (
          <input
            {...control}
            className={FORM_COMPACT_CONTROL_CLASS}
            value={draft.title}
            required
            maxLength={200}
            onChange={(event) => {
              onChange({ title: event.target.value });
            }}
          />
        )}
      </Field>
      <Field label={t("data.dataset.fields.licence")} hint={t("data.dataset.fields.licenceHelp")}>
        {(control) => (
          <input
            {...control}
            className={FORM_COMPACT_CONTROL_CLASS}
            value={draft.licence}
            required
            onChange={(event) => {
              onChange({ licence: event.target.value });
            }}
          />
        )}
      </Field>
      <Field label={t("data.dataset.fields.description")}>
        {(control) => (
          <TextArea
            {...control}
            className={FORM_COMPACT_CONTROL_CLASS}
            rows={3}
            value={draft.description}
            onChange={(event) => {
              onChange({ description: event.target.value });
            }}
          />
        )}
      </Field>
    </div>
  );
}

/** Step 3: ResearchSpace, the one destination; the file download comes with every release. */
export function WhereStep({
  draft,
  onChange,
  available,
  canPublish,
}: {
  draft: ReleaseDraft;
  onChange: DraftChange;
  available: boolean;
  canPublish: boolean;
}) {
  const { t } = useTranslation();
  const reason = canPublish ? null : t(available ? "data.release.projectOff" : "data.release.noResearchSpace");
  return (
    <div className="space-y-4">
      <div className="space-y-1">
        <OptionLabel align="start">
          <input
            type="checkbox"
            checked={reason === null && draft.toResearchSpace}
            disabled={reason !== null}
            onChange={(event) => {
              onChange({ toResearchSpace: event.target.checked });
            }}
          />
          <span>
            <span className="block font-semibold">{t("data.release.toResearchSpace")}</span>
            {reason === null ? null : <span className="app-text-muted block text-xs">{reason}</span>}
          </span>
        </OptionLabel>
      </div>
      <p className="app-text-muted text-sm">{t("data.release.downloadAlways")}</p>
    </div>
  );
}
