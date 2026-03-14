import React from "react";
import DialogFooter from "../../ui/DialogFooter";
import AppButton from "../../ui/AppButton";
import ExpandableSection from "../../ui/ExpandableSection";
import MarkdownRenderer from "../../ui/MarkdownRenderer";
import StatusMessage from "../../ui/StatusMessage";
import { FORM_CONTROL_CLASS } from "../../ui/formStyles";

type DiffStatus = "existing" | "new" | "changed";

interface TboxDiffData {
  ontology_version: string;
  summary: {
    new_classes: number;
    existing_classes: number;
    changed_classes: number;
    new_properties: number;
    existing_properties: number;
  };
}

interface ExpandedSections {
  prompts: boolean;
  explanation: boolean;
  tbox: boolean;
  abox: boolean;
}

interface OntologyReviewPanelProps {
  t: (key: string, options?: Record<string, unknown>) => string;
  reviewLoadError: string | null;
  generatedData?: {
    prompts?: { system?: string; user?: string };
  } | null;
  expandedSections: ExpandedSections;
  onToggleSection: (section: keyof ExpandedSections) => void;
  editedExplanation: string;
  onEditedExplanationChange: (value: string) => void;
  editExplanation: boolean;
  onToggleEditExplanation: () => void;
  editedTbox: string;
  onEditedTboxChange: (value: string) => void;
  editTbox: boolean;
  onToggleEditTbox: () => void;
  editedAbox: string;
  onEditedAboxChange: (value: string) => void;
  editAbox: boolean;
  onToggleEditAbox: () => void;
  submitting: boolean;
  submitResult: { success: boolean; message: string } | null;
  tboxDiff: TboxDiffData | null;
  tboxDiffLoading: boolean;
  tboxDiffError: string | null;
  version: string;
  onRecalculateDiff: () => void;
  getLineStatus: (line: string) => DiffStatus | null;
  getLineStatusClass: (status: DiffStatus | null) => string;
  onCloseWithCleanup: () => void;
  onOpenRejectConfirm: () => void;
  onRetry: () => void;
  onAccept: () => void;
}

const EDIT_LINK_CLASS = "app-action-link text-xs disabled:cursor-not-allowed disabled:opacity-60";
const PROMPT_GROUP_CLASS = "app-card-muted space-y-5 p-4";
const PROMPT_HEADING_CLASS = "app-subsection-title";
const MARKDOWN_PANEL_CLASS = "app-markdown-panel prose prose-sm max-w-none break-words";
const CODE_PANEL_CLASS = "app-code-panel max-h-[65vh] overflow-y-auto p-3 font-mono text-xs";
const DIFF_LEGEND_ITEM_CLASS = "app-chip px-2 py-0.5 text-[11px]";
const DIFF_SUMMARY_CLASS = "app-text-muted text-[11px]";

function normalizePromptPreviewText(content: string): string {
  return content
    .replace(/\r\n/g, "\n")
    .replace(/\r/g, "\n")
    .replace(/\\r\\n/g, "\n")
    .replace(/\\r/g, "\n");
}

export default function OntologyReviewPanel({
  t,
  reviewLoadError,
  generatedData,
  expandedSections,
  onToggleSection,
  editedExplanation,
  onEditedExplanationChange,
  editExplanation,
  onToggleEditExplanation,
  editedTbox,
  onEditedTboxChange,
  editTbox,
  onToggleEditTbox,
  editedAbox,
  onEditedAboxChange,
  editAbox,
  onToggleEditAbox,
  submitting,
  submitResult,
  tboxDiff,
  tboxDiffLoading,
  tboxDiffError,
  version,
  onRecalculateDiff,
  getLineStatus,
  getLineStatusClass,
  onCloseWithCleanup,
  onOpenRejectConfirm,
  onRetry,
  onAccept,
}: OntologyReviewPanelProps) {
  const [hasOpenedTboxPreview, setHasOpenedTboxPreview] = React.useState(expandedSections.tbox && !editTbox);

  React.useEffect(() => {
    if (expandedSections.tbox && !editTbox) {
      setHasOpenedTboxPreview(true);
    }
  }, [editTbox, expandedSections.tbox]);

  const tboxPreviewRows = React.useMemo(() => {
    if (!hasOpenedTboxPreview || editTbox) {
      return null;
    }

    return editedTbox.split(/\r?\n/).map((line, index) => {
      const lineStatus = getLineStatus(line);
      return (
        <div
          key={`${index}-${line.length}`}
          className={`app-code-line whitespace-pre-wrap ${getLineStatusClass(lineStatus)}`}
        >
          {line || " "}
        </div>
      );
    });
  }, [editTbox, editedTbox, getLineStatus, getLineStatusClass, hasOpenedTboxPreview]);

  return (
    <>
      <div className="flex-1 space-y-6 overflow-y-auto px-6 py-4">
        {reviewLoadError ? (
          <StatusMessage tone="error" title={t("ontologyReview.loadErrorTitle")}>
            {reviewLoadError}
          </StatusMessage>
        ) : null}

        {generatedData?.prompts ? (
          <ExpandableSection
            title={t("ontologyReview.debugPrompts")}
            expanded={expandedSections.prompts}
            onToggle={() => onToggleSection("prompts")}
            persistAfterFirstExpand={true}
            headerActions={<span className="app-text-muted text-xs">{t("ontologyReview.systemUserInstructions")}</span>}
          >
            <div className={PROMPT_GROUP_CLASS}>
              <div>
                <h4 className={PROMPT_HEADING_CLASS}>
                  {t("ontologyReview.systemPrompt")}
                </h4>
                <MarkdownRenderer
                  content={normalizePromptPreviewText(generatedData.prompts.system || "")}
                  collapsibleHeadings={true}
                  className={`${MARKDOWN_PANEL_CLASS} max-h-[65vh] w-full overflow-x-auto overflow-y-auto text-xs`}
                />
              </div>
              <div>
                <h4 className={PROMPT_HEADING_CLASS}>
                  {t("ontologyReview.userPrompt")}
                </h4>
                <MarkdownRenderer
                  content={normalizePromptPreviewText(generatedData.prompts.user || "")}
                  collapsibleHeadings={true}
                  className={`${MARKDOWN_PANEL_CLASS} max-h-[65vh] w-full overflow-x-auto overflow-y-auto text-xs`}
                />
              </div>
            </div>
          </ExpandableSection>
        ) : null}

        <ExpandableSection
          title={t("ontologyReview.explanation")}
          expanded={expandedSections.explanation}
          onToggle={() => onToggleSection("explanation")}
          persistAfterFirstExpand={true}
          headerActions={
            <button
              type="button"
              onClick={onToggleEditExplanation}
              disabled={submitting}
              className={EDIT_LINK_CLASS}
            >
              {editExplanation ? t("ontologyReview.done") : t("ontologyReview.edit")}
            </button>
          }
        >
          {editExplanation ? (
            <textarea
              value={editedExplanation}
              onChange={(event) => onEditedExplanationChange(event.target.value)}
              disabled={submitting}
              className={`${FORM_CONTROL_CLASS} h-[65vh] resize-y text-sm`}
            />
          ) : (
            <MarkdownRenderer
              content={editedExplanation || ""}
              collapsibleHeadings={true}
              className={`${MARKDOWN_PANEL_CLASS} max-h-[65vh] w-full overflow-x-auto overflow-y-auto text-sm`}
            />
          )}
        </ExpandableSection>

        <ExpandableSection
          title={t("ontologyReview.tboxSchema")}
          expanded={expandedSections.tbox}
          onToggle={() => onToggleSection("tbox")}
          persistAfterFirstExpand={true}
          headerActions={
            <button
              type="button"
              onClick={onToggleEditTbox}
              disabled={submitting}
              className={EDIT_LINK_CLASS}
            >
              {editTbox ? t("ontologyReview.done") : t("ontologyReview.edit")}
            </button>
          }
        >
          {editTbox ? (
            <textarea
              value={editedTbox}
              onChange={(event) => onEditedTboxChange(event.target.value)}
              disabled={submitting}
              className={`${FORM_CONTROL_CLASS} h-[65vh] resize-y font-mono text-xs`}
            />
          ) : (
            <div>
              <p className="app-text-muted mb-2 text-[11px] font-semibold">
                {t("ontologyReview.tboxDiffAgainst", { version: tboxDiff?.ontology_version || version })}
              </p>
              <AppButton
                type="button"
                onClick={onRecalculateDiff}
                disabled={submitting || tboxDiffLoading}
                variant="secondary"
                size="xs"
                className="mb-2"
              >
                {t("ontologyReview.recalculateDiff")}
              </AppButton>
              <div className="mb-2 flex flex-wrap items-center gap-3 text-[11px]">
                <span className={`${DIFF_LEGEND_ITEM_CLASS} app-chip-success`}>
                  {t("ontologyReview.legend.existing")}
                </span>
                <span className={`${DIFF_LEGEND_ITEM_CLASS} app-chip-info`}>
                  {t("ontologyReview.legend.changed")}
                </span>
                <span className={`${DIFF_LEGEND_ITEM_CLASS} app-chip-danger`}>
                  {t("ontologyReview.legend.new")}
                </span>
                {tboxDiff ? (
                  <>
                    <span className={DIFF_SUMMARY_CLASS}>
                      {t("ontologyReview.summary.newClasses", { count: tboxDiff.summary.new_classes })}
                    </span>
                    <span className={DIFF_SUMMARY_CLASS}>
                      {t("ontologyReview.summary.changedClasses", { count: tboxDiff.summary.changed_classes })}
                    </span>
                    <span className={DIFF_SUMMARY_CLASS}>
                      {t("ontologyReview.summary.existingClasses", { count: tboxDiff.summary.existing_classes })}
                    </span>
                    <span className={DIFF_SUMMARY_CLASS}>
                      {t("ontologyReview.summary.newProperties", { count: tboxDiff.summary.new_properties })}
                    </span>
                    <span className={DIFF_SUMMARY_CLASS}>
                      {t("ontologyReview.summary.existingProperties", { count: tboxDiff.summary.existing_properties })}
                    </span>
                  </>
                ) : null}
              </div>

              {tboxDiffLoading ? <p className="app-help-text mb-2 mt-0">{t("ontologyReview.diffCalculating")}</p> : null}
              {!tboxDiffLoading && tboxDiffError ? <p className="app-error-text mb-2 mt-0">{tboxDiffError}</p> : null}

              <div className={CODE_PANEL_CLASS}>
                {tboxPreviewRows}
              </div>
            </div>
          )}
        </ExpandableSection>

        <ExpandableSection
          title={t("ontologyReview.aboxInstances")}
          expanded={expandedSections.abox}
          onToggle={() => onToggleSection("abox")}
          persistAfterFirstExpand={true}
          headerActions={
            <button
              type="button"
              onClick={onToggleEditAbox}
              disabled={submitting}
              className={EDIT_LINK_CLASS}
            >
              {editAbox ? t("ontologyReview.done") : t("ontologyReview.edit")}
            </button>
          }
        >
          {editAbox ? (
            <textarea
              value={editedAbox}
              onChange={(event) => onEditedAboxChange(event.target.value)}
              disabled={submitting}
              className={`${FORM_CONTROL_CLASS} h-[65vh] resize-y font-mono text-xs`}
            />
          ) : (
            <div className={`${CODE_PANEL_CLASS} whitespace-pre-wrap app-text-muted`}>
              {editedAbox}
            </div>
          )}
        </ExpandableSection>

        {submitResult ? (
          <StatusMessage
            tone={submitResult.success ? "success" : "error"}
            title={submitResult.success ? t("ontologyReview.result.success") : t("ontologyReview.result.error")}
          >
            {submitResult.message}
          </StatusMessage>
        ) : null}
      </div>

      <DialogFooter
        left={
          <AppButton
            type="button"
            onClick={onCloseWithCleanup}
            disabled={submitting}
            variant="secondary"
          >
            {t("common.cancel")}
          </AppButton>
        }
        right={
          !submitResult ? (
            <>
              <AppButton
                type="button"
                onClick={onOpenRejectConfirm}
                disabled={submitting}
                variant="danger"
              >
                {t("ontologyReview.reject.action")}
              </AppButton>
              <AppButton
                type="button"
                onClick={onRetry}
                disabled={submitting}
                variant="secondary"
              >
                {t("ontologyReview.retry.action")}
              </AppButton>
              <AppButton
                type="button"
                onClick={onAccept}
                disabled={submitting}
                variant="primary"
              >
                {submitting ? t("ontologyReview.accept.pending") : t("ontologyReview.accept.action")}
              </AppButton>
            </>
          ) : null
        }
      />
    </>
  );
}
