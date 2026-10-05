import {
  ArrowRightEndOnRectangleIcon,
  PencilIcon,
} from "@heroicons/react/24/outline";
import React, { useRef, useState } from "react";
import {
  OntologyMergeConflict,
  OntologyMergeDecisionState,
  OntologyMergeReviewData,
  OntologyMergeTargetDocument,
} from "../../../types/ontologyMergeReview";
import AppButton from "../../ui/AppButton";
import DialogFooter from "../../ui/DialogFooter";
import ExpandableSection from "../../ui/ExpandableSection";
import MarkdownRenderer from "../../ui/MarkdownRenderer";
import StatusMessage from "../../ui/StatusMessage";
import ContextFallbackDetails, { getContextFallbackReport } from "../ContextFallbackDetails";
import TtlMonacoEditor from "../TtlMonacoEditor";
import OntologyMergeEntityCard from "./OntologyMergeEntityCard";
import OntologyReviewSnippetViewer from "./OntologyReviewSnippetViewer";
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
  targetDocuments: OntologyMergeTargetDocument[];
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
  onPrepareMerge: () => void;
}

const MARKDOWN_PANEL_CLASS = "app-markdown-panel prose prose-sm max-w-none break-words";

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
  targetDocuments,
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
  onPrepareMerge,
}: OntologyReviewPanelProps) {
  const decisionCardRefs = useRef<Record<string, HTMLDivElement | null>>({});
  const splitContainerRef = useRef<HTMLDivElement | null>(null);
  const lastJumpedSourceIri = useRef<string | null>(null);
  const [ontologyWidth, setOntologyWidth] = useState(50);
  const contextFallbackReport = getContextFallbackReport(data);

  const resizePanels = (clientX: number) => {
    const bounds = splitContainerRef.current?.getBoundingClientRect();
    if (!bounds || bounds.width <= 0) return;
    const nextWidth = ((clientX - bounds.left) / bounds.width) * 100;
    setOntologyWidth(Math.min(75, Math.max(25, nextWidth)));
  };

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

  const scrollToDecisionCard = (sourceIri: string) => {
    decisionCardRefs.current[sourceIri]?.scrollIntoView({
      behavior: "smooth",
      block: "start",
    });
  };

  return (
    <>
      <div className="flex min-h-0 flex-1 flex-col gap-3 overflow-hidden px-4 py-4">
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
                <ContextFallbackDetails
                  t={t}
                  report={contextFallbackReport}
                  translationPrefix="ontologyReview.contextFallback"
                  className="text-xs"
                />
              </StatusMessage>
            ) : null}

            <div ref={splitContainerRef} className="flex min-h-0 min-w-0 flex-1 gap-2">
              <div
                className="min-h-0 min-w-0 space-y-4 overflow-y-auto pr-2"
                style={{ width: `${ontologyWidth}%`, flex: "none" }}
              >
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
                    className={`${MARKDOWN_PANEL_CLASS} max-h-[45vh] overflow-auto text-sm`}
                  />
                </ExpandableSection>

                <section className="app-card overflow-hidden">
                  <div className="app-surface-muted flex items-center justify-between p-4">
                    <h2 className="app-modal-title text-sm font-semibold">
                      {t("ontologyReview.tboxSchema")}
                    </h2>
                  </div>
                  <div className="app-divider-top app-surface p-4">
                    <OntologyReviewSnippetViewer
                      data={data}
                      decisions={decisions}
                      editingTbox={editingTbox}
                      savingTbox={savingTbox}
                      tboxDraft={tboxDraft}
                      tboxEditError={tboxEditError}
                      disabled={submitting || savingTbox || editingAbox || savingAbox}
                      t={t}
                      onStartTboxEdit={onStartTboxEdit}
                      onTboxDraftChange={onTboxDraftChange}
                      onCancelTboxEdit={onCancelTboxEdit}
                      onSaveTbox={onSaveTbox}
                      onSelectSourceEntity={scrollToDecisionCard}
                    />
                  </div>
                </section>

                <ExpandableSection
                  title={t("ontologyReview.aboxInstances")}
                  expanded={expandedSections.abox}
                  onToggle={() => onToggleSection("abox")}
                  persistAfterFirstExpand={true}
                  headerActions={
                    editingAbox ? (
                      <span></span>
                    ) : (
                      <AppButton
                        type="button"
                        size="xs"
                        variant="ghost"
                        onClick={onStartAboxEdit}
                        disabled={submitting || savingAbox || editingTbox || savingTbox}
                        className="h-7 w-7 p-0"
                        aria-label={t("common.edit")}
                        title={t("common.edit")}
                      >
                        <PencilIcon className="h-4 w-4" aria-hidden="true" />
                      </AppButton>
                    )
                  }
                >
                  {editingAbox ? (
                    <div className="space-y-3">
                      <TtlMonacoEditor
                        rawTtl={data.abox}
                        rawEditable={!savingAbox}
                        rawValue={aboxDraft}
                        onRawChange={onAboxDraftChange}
                        className="min-h-[45vh]"
                        height="45vh"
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
                    <TtlMonacoEditor
                      rawTtl={data.abox}
                      rawEditable={false}
                      className="min-h-[420px]"
                      height={420}
                    />
                  )}
                </ExpandableSection>
              </div>

              <div
                role="separator"
                aria-label={t("ontologyReview.resizePanels", {
                  defaultValue: "Resize ontology and review panels",
                })}
                aria-orientation="vertical"
                aria-valuemin={25}
                aria-valuemax={75}
                aria-valuenow={Math.round(ontologyWidth)}
                tabIndex={0}
                onPointerDown={(event) => {
                  event.currentTarget.setPointerCapture(event.pointerId);
                  resizePanels(event.clientX);
                }}
                onPointerMove={(event) => {
                  if (event.currentTarget.hasPointerCapture(event.pointerId)) {
                    resizePanels(event.clientX);
                  }
                }}
                onKeyDown={(event) => {
                  if (event.key === "ArrowLeft") {
                    setOntologyWidth((width) => Math.max(25, width - 2));
                  }
                  if (event.key === "ArrowRight") {
                    setOntologyWidth((width) => Math.min(75, width + 2));
                  }
                }}
                className="group flex w-2 shrink-0 cursor-col-resize items-center justify-center rounded focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-500"
              >
                <span className="h-12 w-1 rounded-full bg-slate-300 transition-colors group-hover:bg-blue-500 group-focus-visible:bg-blue-500" />
              </div>

              <section className="flex min-h-0 min-w-0 flex-1 flex-col space-y-3 overflow-hidden">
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

                <div className="min-h-0 flex-1 space-y-4 overflow-y-auto pr-2">
                  {conflicts.length ? (
                    <section className="app-card app-warning-highlight space-y-3 p-4">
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
                      targetDocuments={targetDocuments}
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
            </div>
          </>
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
              onClick={onPrepareMerge}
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
