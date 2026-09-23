import { PencilIcon } from "@heroicons/react/24/outline";
import React, { useMemo, useState } from "react";
import {
  OntologyMergeDecisionState,
  OntologyMergeReviewData,
} from "../../../types/ontologyMergeReview";
import AppButton from "../../ui/AppButton";
import StatusMessage from "../../ui/StatusMessage";
import TtlMonacoEditor from "../TtlMonacoEditor";
import OntologyViewer from "../viewer/OntologyViewer";
import {
  OntologyDisplayMode,
  OntologyEntityType,
  OntologyViewerPane,
} from "../viewer/types";
import { isDecisionComplete } from "./ontologyMergeDecisionState";

interface OntologyReviewSnippetViewerProps {
  data: OntologyMergeReviewData;
  decisions: Record<string, OntologyMergeDecisionState>;
  editingTbox: boolean;
  savingTbox: boolean;
  tboxDraft: string;
  tboxEditError: string | null;
  disabled: boolean;
  t: (key: string, options?: Record<string, unknown>) => string;
  onStartTboxEdit: () => void;
  onTboxDraftChange: (value: string) => void;
  onCancelTboxEdit: () => void;
  onSaveTbox: () => void;
  onSelectSourceEntity?: (iri: string) => void;
}

const DEFAULT_DISPLAY_MODE: OntologyDisplayMode = "structured";
const DEFAULT_ENTITY_TYPE: OntologyViewerPane = "classes";

export default function OntologyReviewSnippetViewer({
  data,
  decisions,
  editingTbox,
  savingTbox,
  tboxDraft,
  tboxEditError,
  disabled,
  t,
  onStartTboxEdit,
  onTboxDraftChange,
  onCancelTboxEdit,
  onSaveTbox,
  onSelectSourceEntity,
}: OntologyReviewSnippetViewerProps) {
  const [displayMode, setDisplayMode] =
    useState<OntologyDisplayMode>(DEFAULT_DISPLAY_MODE);
  const [entityType, setEntityType] =
    useState<OntologyViewerPane>(DEFAULT_ENTITY_TYPE);
  const [selectedEntityIri, setSelectedEntityIri] = useState<string | null>(null);

  const sourceIris = useMemo(
    () => new Set(data.rows.map((row) => row.source.iri)),
    [data.rows]
  );
  const unresolvedIris = useMemo(
    () =>
      data.rows
        .filter((row) => !isDecisionComplete(decisions[row.source.iri]))
        .map((row) => row.source.iri),
    [data.rows, decisions]
  );

  const startEdit = () => {
    setDisplayMode("raw");
    onStartTboxEdit();
  };

  const handleSelectEntity = (iri: string, nextEntityType?: OntologyEntityType) => {
    if (nextEntityType) {
      setEntityType(nextEntityType);
    }
    setSelectedEntityIri(iri);
    if (sourceIris.has(iri)) {
      onSelectSourceEntity?.(iri);
    }
  };

  const rawTtl = editingTbox ? tboxDraft : data.tbox;
  const canEditTbox = editingTbox && !savingTbox;
  const editControls = editingTbox ? (
    <>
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
    </>
  ) : (
    <AppButton
      type="button"
      size="sm"
      variant="secondary"
      onClick={startEdit}
      disabled={disabled}
      className="h-8 w-8 p-0"
      aria-label={t("common.edit")}
      title={t("common.edit")}
    >
      <PencilIcon className="h-4 w-4" aria-hidden="true" />
    </AppButton>
  );

  return (
    <div className="space-y-3">
      {tboxEditError ? (
        <StatusMessage tone="error" title={t("ontologyReview.merge.tboxEditError")}>
          {tboxEditError}
        </StatusMessage>
      ) : null}

      {data.snippet_viewer_model ? (
        <OntologyViewer
          model={data.snippet_viewer_model}
          rawTtl={data.tbox}
          rawEditable={canEditTbox}
          rawValue={rawTtl}
          rawPanelHeight={editingTbox ? "45vh" : 420}
          title={t("ontologyViewer.title")}
          sourceLabel={t("ontologyReview.merge.summary", {
            count: data.review_entity_count,
            version: data.target_ontology_version,
          })}
          compact={true}
          highlightedEntityIris={unresolvedIris}
          highlightedEntityTitle={t("ontologyReview.merge.openDecisionWarning")}
          hideDisplayModeControls={editingTbox}
          headerActions={editControls}
          displayMode={displayMode}
          entityType={entityType}
          selectedEntityIri={selectedEntityIri}
          storageScope={`ontologyReview:${data.regest_id}:${data.version}`}
          onRawChange={canEditTbox ? onTboxDraftChange : undefined}
          onDisplayModeChange={setDisplayMode}
          onEntityTypeChange={(nextEntityType) => {
            setEntityType(nextEntityType);
            setSelectedEntityIri(null);
          }}
          onSelectEntity={handleSelectEntity}
          t={t}
        />
      ) : (
        <div className="space-y-3">
          <div className="flex flex-wrap justify-end gap-2">{editControls}</div>
          <TtlMonacoEditor
            rawTtl={data.tbox}
            rawEditable={canEditTbox}
            rawValue={rawTtl}
            onRawChange={canEditTbox ? onTboxDraftChange : undefined}
            className="min-h-[420px]"
            height={editingTbox ? "45vh" : 420}
          />
        </div>
      )}
    </div>
  );
}
