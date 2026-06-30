import { ArrowRightEndOnRectangleIcon } from "@heroicons/react/24/outline";
import React, { useRef } from "react";
import {
  OntologyMergeConflict,
  OntologyMergeDecisionState,
  OntologyMergeReviewData,
} from "../../../types/ontologyMergeReview";
import AppButton from "../../ui/AppButton";
import DialogFooter from "../../ui/DialogFooter";
import ExpandableSection from "../../ui/ExpandableSection";
import MarkdownRenderer from "../../ui/MarkdownRenderer";
import StatusMessage from "../../ui/StatusMessage";
import OntologyMergeEntityCard from "./OntologyMergeEntityCard";
import { isDecisionComplete } from "./ontologyMergeDecisionState";

interface ExpandedSections {
  prompts: boolean;
  explanation: boolean;
  tbox: boolean;
  abox: boolean;
}

interface OntologyReviewPanelProps {
  t: (key: string, options?: Record<string, unknown>) => string;
  data: OntologyMergeReviewData | null;
  reviewLoadError: string | null;
  loading: boolean;
  submitting: boolean;
  editingTbox: boolean;
  savingTbox: boolean;
  tboxDraft: string;
  tboxEditError: string | null;
  editingAbox: boolean;
  savingAbox: boolean;
  aboxDraft: string;
  aboxEditError: string | null;
  submitResult: { success: boolean; message: string } | null;
  conflicts: OntologyMergeConflict[];
  expandedSections: ExpandedSections;
  decisions: Record<string, OntologyMergeDecisionState>;
  allDecisionsComplete: boolean;
  unresolvedCount: number;
  onToggleSection: (section: keyof ExpandedSections) => void;
  onDecisionChange: (sourceIri: string, decision: OntologyMergeDecisionState) => void;
  onStartTboxEdit: () => void;
  onTboxDraftChange: (value: string) => void;
  onCancelTboxEdit: () => void;
  onSaveTbox: () => void;
  onStartAboxEdit: () => void;
  onAboxDraftChange: (value: string) => void;
  onCancelAboxEdit: () => void;
  onSaveAbox: () => void;
  onCloseWithCleanup: () => void;
  onOpenRejectConfirm: () => void;
  onRetry: () => void;
  onApplyMerge: () => void;
}

const MARKDOWN_PANEL_CLASS = "app-markdown-panel prose prose-sm max-w-none break-words";
const CODE_PANEL_CLASS =
  "app-code-panel max-h-[65vh] overflow-auto whitespace-pre-wrap p-3 font-mono text-xs";

const getContextFallbackReport = (data: OntologyMergeReviewData | null) => {
  const report = data?.promptTokenReport;
  if (!report || typeof report !== "object") {
    return null;
  }
  const stage1 = (report as { stage1?: unknown }).stage1;
  if (!stage1 || typeof stage1 !== "object") {
    return null;
  }
  const fallback = (stage1 as { contextFallback?: unknown }).contextFallback;
  if (!fallback || typeof fallback !== "object") {
    return null;
  }
  const typed = fallback as {
    did_fallback?: unknown;
    applied?: unknown;
    dropped?: unknown;
    reference_original_tokens?: unknown;
    reference_final_tokens?: unknown;
    examples_original_tokens?: unknown;
    examples_final_tokens?: unknown;
    limit_tokens?: unknown;
  };
  return typed.did_fallback ? typed : null;
};

const formatFallbackList = (value: unknown) =>
  Array.isArray(value) ? value.map((item) => String(item)).join(", ") : "";

const formatFallbackNumber = (value: unknown) =>
  typeof value === "number" && Number.isFinite(value) ? value.toLocaleString() : "n/a";

export default function OntologyReviewPanel({
  t,
  data,
  reviewLoadError,
  loading,
  submitting,
  editingTbox,
  savingTbox,
  tboxDraft,
  tboxEditError,
  editingAbox,
  savingAbox,
  aboxDraft,
  aboxEditError,
  submitResult,
  conflicts,
  expandedSections,
  decisions,
  allDecisionsComplete,
  unresolvedCount,
  onToggleSection,
  onDecisionChange,
  onStartTboxEdit,
  onTboxDraftChange,
  onCancelTboxEdit,
  onSaveTbox,
  onStartAboxEdit,
  onAboxDraftChange,
  onCancelAboxEdit,
  onSaveAbox,
  onCloseWithCleanup,
  onOpenRejectConfirm,
  onRetry,
  onApplyMerge,
}: OntologyReviewPanelProps) {
  const decisionCardRefs = useRef<Record<string, HTMLDivElement | null>>({});
  const lastJumpedSourceIri = useRef<string | null>(null);
  const contextFallbackReport = getContextFallbackReport(data);

  const jumpToNextUnresolved = () => {
    if (!data) {
      return;
    }

    const currentIndex = data.rows.findIndex(
      (row) => row.source.iri === lastJumpedSourceIri.current
    );
    const rowsAfterCurrent = [
      ...data.rows.slice(currentIndex + 1),
      ...data.rows.slice(0, currentIndex + 1),
    ];
    const nextRow = rowsAfterCurrent.find(
      (row) => !isDecisionComplete(decisions[row.source.iri])
    );
    if (!nextRow) {
      return;
    }

    lastJumpedSourceIri.current = nextRow.source.iri;
    decisionCardRefs.current[nextRow.source.iri]?.scrollIntoView({
      behavior: "smooth",
      block: "start",
    });
  };

  return (
    <>
      <div className="flex-1 space-y-6 overflow-y-auto px-6 py-4">
        {reviewLoadError ? (
          <StatusMessage tone="error" title={t("ontologyReview.loadErrorTitle")}>
            {reviewLoadError}
          </StatusMessage>
        ) : null}

        {submitResult ? (
          <StatusMessage
            tone={submitResult.success ? "success" : "error"}
            title={
              submitResult.success
                ? t("ontologyReview.result.success")
                : t("ontologyReview.result.error")
            }
          >
            <p>{submitResult.message}</p>
          </StatusMessage>
        ) : null}

        {loading ? (
          <StatusMessage tone="info" title={t("ontologyReview.merge.loading")}>
            {t("ontologyReview.merge.loadingHint")}
          </StatusMessage>
        ) : null}

        {data ? (
          <>
            {contextFallbackReport ? (
              <StatusMessage tone="warning" title={t("ontologyReview.contextFallback.title")}>
                <details className="text-xs">
                  <summary className="cursor-pointer select-none font-medium">
                    {t("ontologyReview.contextFallback.detailsSummary")}
                  </summary>
                  <div className="mt-2 space-y-1">
                    <p>{t("ontologyReview.contextFallback.message")}</p>
                    {formatFallbackList(contextFallbackReport.applied) ? (
                      <p>
                        {t("ontologyReview.contextFallback.applied", {
                          actions: formatFallbackList(contextFallbackReport.applied),
                        })}
                      </p>
                    ) : null}
                    {formatFallbackList(contextFallbackReport.dropped) ? (
                      <p>
                        {t("ontologyReview.contextFallback.dropped", {
                          items: formatFallbackList(contextFallbackReport.dropped),
                        })}
                      </p>
                    ) : null}
                    <p>
                      {t("ontologyReview.contextFallback.tokens", {
                        refBefore: formatFallbackNumber(contextFallbackReport.reference_original_tokens),
                        refAfter: formatFallbackNumber(contextFallbackReport.reference_final_tokens),
                        examplesBefore: formatFallbackNumber(contextFallbackReport.examples_original_tokens),
                        examplesAfter: formatFallbackNumber(contextFallbackReport.examples_final_tokens),
                        limit: formatFallbackNumber(contextFallbackReport.limit_tokens),
                      })}
                    </p>
                  </div>
                </details>
              </StatusMessage>
            ) : null}

            {data.prompts.system || data.prompts.user ? (
              <ExpandableSection
                title={t("ontologyReview.debugPrompts")}
                expanded={expandedSections.prompts}
                onToggle={() => onToggleSection("prompts")}
                persistAfterFirstExpand={true}
              >
                <div className="app-card-muted space-y-5 p-4">
                  <PromptBlock
                    title={t("ontologyReview.systemPrompt")}
                    content={data.prompts.system}
                  />
                  <PromptBlock
                    title={t("ontologyReview.userPrompt")}
                    content={data.prompts.user}
                  />
                </div>
              </ExpandableSection>
            ) : null}

            <ExpandableSection
              title={t("ontologyReview.explanation")}
              expanded={expandedSections.explanation}
              onToggle={() => onToggleSection("explanation")}
              persistAfterFirstExpand={true}
            >
              <MarkdownRenderer
                content={data.explanation}
                collapsibleHeadings={true}
                className={`${MARKDOWN_PANEL_CLASS} max-h-[65vh] overflow-auto text-sm`}
              />
            </ExpandableSection>

            <ExpandableSection
              title={t("ontologyReview.tboxSchema")}
              expanded={expandedSections.tbox}
              onToggle={() => onToggleSection("tbox")}
              persistAfterFirstExpand={true}
              headerActions={
                editingTbox ? (
                  <span className="app-chip app-chip-warning">
                    {t("ontologyReview.merge.editingTbox")}
                  </span>
                ) : (
                  <AppButton
                    type="button"
                    size="xs"
                    variant="ghost"
                    onClick={onStartTboxEdit}
                    disabled={submitting || savingTbox || editingAbox || savingAbox}
                  >
                    {t("common.edit")}
                  </AppButton>
                )
              }
            >
              {editingTbox ? (
                <div className="space-y-3">
                  <textarea
                    value={tboxDraft}
                    onChange={(event) => onTboxDraftChange(event.target.value)}
                    disabled={savingTbox}
                    spellCheck={false}
                    aria-label={t("ontologyReview.merge.editTbox")}
                    className="app-input min-h-[45vh] w-full resize-y whitespace-pre font-mono text-xs"
                  />
                  {tboxEditError ? (
                    <StatusMessage
                      tone="error"
                      title={t("ontologyReview.merge.tboxEditError")}
                    >
                      {tboxEditError}
                    </StatusMessage>
                  ) : null}
                  <div className="flex justify-end gap-2">
                    <AppButton
                      type="button"
                      size="sm"
                      variant="secondary"
                    onClick={onCancelTboxEdit}
                      disabled={savingTbox}
                    >
                      {t("common.cancel")}
                    </AppButton>
                    <AppButton
                      type="button"
                      size="sm"
                      variant="primary"
                      onClick={onSaveTbox}
                      disabled={savingTbox || !tboxDraft.trim()}
                    >
                      {savingTbox
                        ? t("ontologyReview.merge.savingTbox")
                        : t("ontologyReview.merge.saveTbox")}
                    </AppButton>
                  </div>
                </div>
              ) : (
                <pre className={CODE_PANEL_CLASS}>{data.tbox}</pre>
              )}
            </ExpandableSection>

            <ExpandableSection
              title={t("ontologyReview.aboxInstances")}
              expanded={expandedSections.abox}
              onToggle={() => onToggleSection("abox")}
              persistAfterFirstExpand={true}
              headerActions={
                editingAbox ? (
                  <span className="app-chip app-chip-warning">
                    {t("ontologyReview.merge.editingAbox")}
                  </span>
                ) : (
                  <AppButton
                    type="button"
                    size="xs"
                    variant="ghost"
                    onClick={onStartAboxEdit}
                    disabled={submitting || savingAbox || editingTbox || savingTbox}
                  >
                    {t("common.edit")}
                  </AppButton>
                )
              }
            >
              {editingAbox ? (
                <div className="space-y-3">
                  <textarea
                    value={aboxDraft}
                    onChange={(event) => onAboxDraftChange(event.target.value)}
                    disabled={savingAbox}
                    spellCheck={false}
                    aria-label={t("ontologyReview.merge.editAbox")}
                    className="app-input min-h-[45vh] w-full resize-y whitespace-pre font-mono text-xs"
                  />
                  {aboxEditError ? (
                    <StatusMessage
                      tone="error"
                      title={t("ontologyReview.merge.aboxEditError")}
                    >
                      {aboxEditError}
                    </StatusMessage>
                  ) : null}
                  <div className="flex justify-end gap-2">
                    <AppButton
                      type="button"
                      size="sm"
                      variant="secondary"
                      onClick={onCancelAboxEdit}
                      disabled={savingAbox}
                    >
                      {t("common.cancel")}
                    </AppButton>
                    <AppButton
                      type="button"
                      size="sm"
                      variant="primary"
                      onClick={onSaveAbox}
                      disabled={savingAbox || !aboxDraft.trim()}
                    >
                      {savingAbox
                        ? t("ontologyReview.merge.savingAbox")
                        : t("ontologyReview.merge.saveAbox")}
                    </AppButton>
                  </div>
                </div>
              ) : (
                <pre className={CODE_PANEL_CLASS}>{data.abox}</pre>
              )}
            </ExpandableSection>

            <section className="flex h-[calc(92vh-11rem)] min-h-[28rem] flex-col space-y-3">
              <div className="space-y-1">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <h2 className="app-title text-base font-semibold">
                    {t("ontologyReview.merge.title")}
                  </h2>
                  <span
                    className={`app-chip inline-flex min-w-48 justify-center px-3 py-0 ${
                      unresolvedCount
                        ? "app-chip-warning"
                        : "app-chip-success"
                    }`}
                  >
                    {t("ontologyReview.merge.openDecisions", {
                      count: unresolvedCount,
                    })}
                  </span>
                </div>
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <p className="app-text-muted text-xs">
                    {t("ontologyReview.merge.summary", {
                      count: data.review_entity_count,
                      version: data.target_ontology_version,
                    })}
                  </p>
                  {unresolvedCount && !editingTbox && !editingAbox ? (
                    <button
                      type="button"
                      onClick={jumpToNextUnresolved}
                      aria-label={t("ontologyReview.merge.jumpToNextUnresolved")}
                      title={t("ontologyReview.merge.jumpToNextUnresolved")}
                      className="app-action-link inline-flex items-center gap-1 text-xs"
                    >
                      <span>{t("ontologyReview.merge.goToNext")}</span>
                      <ArrowRightEndOnRectangleIcon className="h-4 w-4" />
                    </button>
                  ) : null}
                </div>
              </div>

              <div className="min-h-0 flex-1 space-y-4 overflow-y-auto overscroll-contain pr-2">
                {data.rows.map((row) => (
                  <div
                    key={row.source.iri}
                    ref={(element) => {
                      decisionCardRefs.current[row.source.iri] = element;
                    }}
                    className="scroll-mt-2"
                  >
                    <OntologyMergeEntityCard
                      row={row}
                      decision={decisions[row.source.iri]}
                      disabled={
                        submitting ||
                        editingTbox ||
                        savingTbox ||
                        editingAbox ||
                        savingAbox
                      }
                      t={t}
                      onDecisionChange={(decision) =>
                        onDecisionChange(row.source.iri, decision)
                      }
                    />
                  </div>
                ))}
              </div>
            </section>
          </>
        ) : null}

        {conflicts.length ? (
          <section className="app-card space-y-3 border border-amber-500/50 p-4">
            <div>
              <h2 className="app-title text-base font-semibold">
                {t("ontologyReview.merge.conflictsTitle")}
              </h2>
              <p className="app-text-muted mt-1 text-xs">
                {t("ontologyReview.merge.conflictsHint", {
                  count: conflicts.length,
                })}
              </p>
            </div>
            <div className="space-y-3">
              {conflicts.map((conflict) => (
                <article key={conflict.conflict_id} className="app-card-muted space-y-2 p-3">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="app-chip app-chip-warning">{conflict.kind}</span>
                    {conflict.blocking ? (
                      <span className="app-chip app-chip-danger">
                        {t("ontologyReview.merge.blocking")}
                      </span>
                    ) : null}
                  </div>
                  <p className="app-text text-sm">{conflict.message}</p>
                  <p className="app-text-muted break-all font-mono text-xs">
                    {conflict.unresolved_iri}
                  </p>
                  <div className="space-y-1">
                    {conflict.affected_triples.map((triple, index) => (
                      <pre
                        key={`${conflict.conflict_id}-${index}`}
                        className="app-code-panel overflow-auto whitespace-pre-wrap p-2 text-[11px]"
                      >
                        {`${triple.subject} ${triple.predicate} ${triple.object}`}
                      </pre>
                    ))}
                  </div>
                  <ul className="list-disc space-y-1 pl-5 text-xs">
                    {conflict.resolution_options.map((option) => (
                      <li key={option}>{option}</li>
                    ))}
                  </ul>
                </article>
              ))}
            </div>
          </section>
        ) : null}

      </div>

      <DialogFooter
        left={
          <AppButton
            type="button"
            onClick={onCloseWithCleanup}
            disabled={submitting || savingTbox || savingAbox}
            variant="secondary"
          >
            {t("common.cancel")}
          </AppButton>
        }
        right={
          <>
            <AppButton
              type="button"
              onClick={onOpenRejectConfirm}
              disabled={
                submitting ||
                editingTbox ||
                savingTbox ||
                editingAbox ||
                savingAbox
              }
              variant="danger"
            >
              {t("ontologyReview.reject.action")}
            </AppButton>
            <AppButton
              type="button"
              onClick={onRetry}
              disabled={
                submitting ||
                editingTbox ||
                savingTbox ||
                editingAbox ||
                savingAbox
              }
              variant="secondary"
            >
              {t("ontologyReview.retry.action")}
            </AppButton>
            <AppButton
              type="button"
              onClick={onApplyMerge}
              disabled={
                submitting ||
                loading ||
                editingTbox ||
                savingTbox ||
                editingAbox ||
                savingAbox ||
                !allDecisionsComplete
              }
              variant="primary"
            >
              {submitting
                ? t("ontologyReview.merge.applying")
                : t("ontologyReview.merge.apply")}
            </AppButton>
          </>
        }
      />
    </>
  );
}

function PromptBlock({ title, content }: { title: string; content: string }) {
  return (
    <div>
      <h4 className="app-subsection-title">{title}</h4>
      <MarkdownRenderer
        content={content}
        collapsibleHeadings={true}
        className={`${MARKDOWN_PANEL_CLASS} max-h-[65vh] overflow-auto text-xs`}
      />
    </div>
  );
}
