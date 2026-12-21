import { useState } from "react";
import { useTranslation } from "react-i18next";
import type { CorpusSummary } from "../../../../../api/content/corporaApi";
import { previewScope, type ScopePreview } from "../../../../../api/threads/batchesApi";
import ErrorNotice from "../../../../../errors/ErrorNotice";
import { useSubmission } from "../../../../../shared/state/useSubmission";
import { segmentNamer } from "../../../../../shared/formatting/segmentNames";
import AppButton from "../../../../../ui/buttons/AppButton";
import Field from "../../../../../ui/forms/Field";
import OptionLabel from "../../../../../ui/forms/OptionLabel";
import ExpandableSection from "../../../../../ui/layout/ExpandableSection";
import { FORM_CONTROL_CLASS, FORM_HELP_TEXT_CLASS, FORM_SELECT_CLASS } from "../../../../../ui/styles/formStyles";
import type { VettedRun } from "../../threadIntent";
import { batchPlanOf, runsChoiceLabel, type BatchForm } from "./batchForm";

const PREVIEW_SHOWN = 8;

interface BatchFieldsProps {
  projectId: string;
  form: BatchForm;
  onChange: (form: BatchForm) => void;
  /** The documents the preparation lists, by their exact versions, for "the chosen documents". */
  chosenKeys: readonly string[];
  /** Whether the entries chosen above include parts of documents, such as regests, which a batch widens. */
  pickedParts: boolean;
  /** The corpus the batch runs in, at the version it binds; its units name the per-unit choice. */
  corpus: CorpusSummary | null;
  corpusVersion: string | null;
  vetted: VettedRun | null;
  disabled: boolean;
}

/**
 * A batch's own choices in the Run's preparation (SB-21, FR-WF-5): the vetted Run's settings to keep (UC-8), and, folded
 * (P-C), which documents, one Run per document or per unit, a preview of what it runs on, and how it runs. By default it
 * runs once per document chosen above.
 */
export default function BatchFields({
  projectId,
  form,
  onChange,
  chosenKeys,
  pickedParts,
  corpus,
  corpusVersion,
  vetted,
  disabled,
}: BatchFieldsProps) {
  const { t, i18n } = useTranslation();
  // A preview is of one scope at one corpus version; another shows none until asked (Sol r1).
  const [preview, setPreview] = useState<{ readonly of: string; readonly units: ScopePreview } | null>(null);
  const [asked, setAsked] = useState<string | null>(null);
  const [folded, setFolded] = useState(true);
  const previewing = useSubmission();
  const plan = batchPlanOf(form, chosenKeys);
  const previewed = "scope" in plan ? JSON.stringify([corpusVersion, plan.scope]) : null;
  const shown = preview !== null && preview.of === previewed ? preview.units : null;
  const nameSegment = segmentNamer(corpus === null ? [] : [corpus], i18n.language);
  const change = (changed: Partial<BatchForm>) => {
    onChange({ ...form, ...changed });
  };
  const showPreview = () => {
    if (!("scope" in plan) || corpusVersion === null) return;
    const of = JSON.stringify([corpusVersion, plan.scope]);
    setAsked(of);
    previewing.submit(async () => {
      setPreview({ of, units: await previewScope(projectId, corpusVersion, plan.scope) });
    });
  };

  return (
    <div className="space-y-3">
      {vetted === null ? null : (
        <OptionLabel align="start">
          <input
            type="checkbox"
            checked={form.keepsVetted}
            disabled={disabled}
            onChange={(event) => {
              change({ keepsVetted: event.target.checked });
            }}
          />
          <span>
            {t("batches.start.keepVetted", { title: vetted.title })}
            <span className={`block ${FORM_HELP_TEXT_CLASS}`}>
              {t("batches.start.vettedSettings", {
                profile: vetted.settings.permission_profile,
                count:
                  vetted.settings.reply_tools.dmw.length +
                  vetted.settings.reply_tools.skill_servers.length +
                  vetted.settings.reply_tools.agent_skills.length,
              })}
            </span>
          </span>
        </OptionLabel>
      )}
      {"problem" in plan ? <p className={FORM_HELP_TEXT_CLASS}>{t(`batches.start.problem.${plan.problem}`)}</p> : null}
      {/* A batch runs whole documents or each unit of them, never the picked parts alone: said, not done silently (P-B). */}
      {pickedParts && form.documents === "chosen" ? (
        <p className={FORM_HELP_TEXT_CLASS}>
          {form.unitType === null
            ? t("batches.start.widened.documents", { count: chosenKeys.length })
            : t("batches.start.widened.units", { count: chosenKeys.length, unit: nameSegment(form.unitType) })}
        </p>
      ) : null}
      <ExpandableSection
        title={t("batches.start.howItRuns")}
        expanded={!folded}
        onToggle={() => {
          setFolded((was) => !was);
        }}
        bodyClassName="space-y-3 p-4"
      >
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label={t("batches.start.documents")}>
            {(control) => (
              <select
                {...control}
                className={FORM_SELECT_CLASS}
                value={form.documents}
                disabled={disabled}
                onChange={(event) => {
                  change({ documents: event.target.value as BatchForm["documents"] });
                }}
              >
                <option value="chosen">{t("batches.start.chosenDocuments", { count: chosenKeys.length })}</option>
                <option value="corpus">{t("batches.start.wholeCorpus")}</option>
                <option value="metadata">{t("batches.start.metadata")}</option>
              </select>
            )}
          </Field>
          {corpus === null || corpus.unitTypes.length === 0 ? null : (
            <Field label={t("batches.start.perUnit")}>
              {(control) => (
                <select
                  {...control}
                  className={FORM_SELECT_CLASS}
                  value={form.unitType ?? ""}
                  disabled={disabled}
                  onChange={(event) => {
                    change({ unitType: event.target.value === "" ? null : event.target.value });
                  }}
                >
                  <option value="">{runsChoiceLabel(null, nameSegment, t)}</option>
                  {corpus.unitTypes.map((unitType) => (
                    <option key={unitType} value={unitType}>
                      {runsChoiceLabel(unitType, nameSegment, t)}
                    </option>
                  ))}
                </select>
              )}
            </Field>
          )}
        </div>
        {form.documents === "metadata" ? (
          <div className="flex gap-2">
            <input
              className={FORM_CONTROL_CLASS}
              value={form.field}
              placeholder={t("batches.start.field")}
              aria-label={t("batches.start.field")}
              disabled={disabled}
              onChange={(event) => {
                change({ field: event.target.value });
              }}
            />
            <input
              className={FORM_CONTROL_CLASS}
              value={form.value}
              placeholder={t("batches.start.value")}
              aria-label={t("batches.start.value")}
              disabled={disabled}
              onChange={(event) => {
                change({ value: event.target.value });
              }}
            />
          </div>
        ) : null}
        <div className="flex flex-wrap items-center gap-2">
          <AppButton
            variant="secondary"
            size="sm"
            disabled={
              disabled || !("scope" in plan) || corpusVersion === null || previewing.state.status === "submitting"
            }
            onClick={showPreview}
          >
            {t("batches.start.preview")}
          </AppButton>
          {shown === null ? null : (
            <span className="app-text-muted text-xs">
              {t("batches.start.units", { count: shown.unitCount })}:{" "}
              {shown.units
                .slice(0, PREVIEW_SHOWN)
                .map((unit) =>
                  unit.segmentPath === null
                    ? unit.documentKey
                    : `${unit.documentKey} · ${nameSegment(unit.segmentPath)}`,
                )
                .join(", ")}
              {shown.unitCount > PREVIEW_SHOWN ? ", …" : ""}
            </span>
          )}
        </div>
        {previewing.state.status === "failed" && asked === previewed ? (
          <ErrorNotice error={previewing.state.error} compact={true} />
        ) : null}
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label={t("batches.start.concurrency")}>
            {(control) => (
              <input
                {...control}
                className={FORM_CONTROL_CLASS}
                type="number"
                min={1}
                value={form.concurrency}
                placeholder={t("batches.start.concurrencyDefault")}
                disabled={disabled}
                onChange={(event) => {
                  change({ concurrency: event.target.value });
                }}
              />
            )}
          </Field>
          <Field label={t("batches.start.humanSteps")}>
            {(control) => (
              <select
                {...control}
                className={FORM_SELECT_CLASS}
                value={form.humanSteps}
                disabled={disabled}
                onChange={(event) => {
                  change({ humanSteps: event.target.value as BatchForm["humanSteps"] });
                }}
              >
                <option value="queue">{t("batches.humanSteps.queue")}</option>
                <option value="skip">{t("batches.humanSteps.skip")}</option>
              </select>
            )}
          </Field>
          <Field label={t("batches.start.changeSets")}>
            {(control) => (
              <div className="space-y-1">
                <select
                  {...control}
                  className={FORM_SELECT_CLASS}
                  value={form.grouping}
                  disabled={disabled}
                  onChange={(event) => {
                    change({ grouping: event.target.value as BatchForm["grouping"] });
                  }}
                >
                  <option value="per_item">{t("batches.start.perItem")}</option>
                  <option value="chunked">{t("batches.start.chunked")}</option>
                </select>
                {form.grouping === "chunked" ? (
                  <input
                    className={FORM_CONTROL_CLASS}
                    type="number"
                    min={1}
                    value={form.chunkSize}
                    aria-label={t("batches.start.chunkSize")}
                    disabled={disabled}
                    onChange={(event) => {
                      change({ chunkSize: event.target.value });
                    }}
                  />
                ) : null}
              </div>
            )}
          </Field>
        </div>
      </ExpandableSection>
    </div>
  );
}
