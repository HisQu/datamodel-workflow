import React, { useState } from "react";
import { useTranslation } from "react-i18next";
import { IRegestaEntry, RegestType } from "../types/regestTypes";
import { WorkflowDialogState } from "../types/workflowTypes";
import { ThreadTask } from "../threads/types";
import TextField from "./TextField";
import AnnotationField from "./ner/AnnotationField";
import OntologyField from "./ontology/OntologyField";
import CQ from "./CQ";
import CurationInfo from "./ner/CurrationInfo";
import { formatRegestId } from "../utils/regestIdFormatter";
import AppButton from "./ui/AppButton";
import SourceRevisionPanel from "./source/SourceRevisionPanel";

interface MainContentProps {
  regestaEntry: IRegestaEntry | null;
  onDataUpdate?: (context?: {
    source: "annotation-accept";
    regestId: string;
    version: string;
  }) => Promise<void>;
  dialogState?: WorkflowDialogState;
  nerReviewVersionFromUrl?: string;
  ontologyReviewVersionFromUrl?: string;
  onDialogStateChange?: (
    nextState: WorkflowDialogState,
    payload?: { nerVersion?: string; ontologyVersion?: string }
  ) => void;
  useShortRegestIds?: boolean;
  onOpenThreads: (documentId: string, create?: boolean, task?: ThreadTask) => void;
}

const MainContent: React.FC<MainContentProps> = ({
  regestaEntry,
  onDataUpdate,
  dialogState = "none",
  nerReviewVersionFromUrl,
  ontologyReviewVersionFromUrl,
  onDialogStateChange,
  useShortRegestIds = false,
  onOpenThreads,
}) => {
  const { t } = useTranslation();
  const [sourceState, setSourceState] = useState<{ id: string; changed: boolean } | null>(null);

  if (!regestaEntry) {
    return (
      <div className="flex-1 p-4">
        <p className="app-text-muted text-sm">{t("mainContent.noneSelected")}</p>
      </div>
    );
  }

  const regesta = regestaEntry.regesta;
  const regestId = regestaEntry.id;
  const regestType = regesta.regest_type;

  const getTypeLabel = (type: RegestType) => {
    switch (type) {
      case "raw":
        return t("mainContent.type.raw");
      case "annotated":
        return t("mainContent.type.annotated");
      case "ontology":
        return t("mainContent.type.ontology");
      default:
        return "";
    }
  };

  const originalRegestId = regestId.split("_")[0];
  const correctedSource = sourceState?.id === originalRegestId && sourceState.changed;

  return (
    <div className="flex-1 space-y-8 p-4">
      <div className="flex flex-wrap items-center justify-between gap-2 px-4 sm:px-0">
        <h2 className="text-xl font-bold" style={{ color: "var(--app-text)" }}>
          {t("mainContent.regestTitle", { id: formatRegestId(originalRegestId, useShortRegestIds) })}
          <span className="app-chip ml-2 px-2 py-1 text-sm">
            {getTypeLabel(regestType)}
          </span>
        </h2>
        {onOpenThreads && <AppButton size="sm" onClick={() => onOpenThreads(originalRegestId)}>
          {t("threads.view")}
        </AppButton>}
      </div>

      <div>
        <SourceRevisionPanel key={originalRegestId} documentId={originalRegestId}
          onRevisionState={changed => setSourceState({ id: originalRegestId, changed })} />
        {correctedSource && <h3 className="app-title text-base font-semibold px-4 sm:px-0 mt-6">{t("sourceRevisions.existingResults")}</h3>}
        <TextField text={regesta.full_text || t("mainContent.noFullText")} />
      </div>

      <div>
        <AnnotationField
          header={regesta.header}
          subentries={"subentries" in regesta ? regesta.subentries || {} : {}}
          annotation_guideline_delta={
            "annotation_guideline_delta" in regesta ? regesta.annotation_guideline_delta : undefined
          }
          generationPlaceholder={Boolean(regesta.generation_placeholder)}
          regestId={originalRegestId}
          onCreateAnnotationThread={() => onOpenThreads(originalRegestId, true)}
          onDataUpdate={onDataUpdate}
          dialogState={dialogState}
          nerReviewVersionFromUrl={nerReviewVersionFromUrl}
          onDialogStateChange={onDialogStateChange}
        />

        {"curation" in regesta && regesta.curation && (
          <CurationInfo date={regesta.curation.date} curator={regesta.curation.curator} />
        )}
      </div>

      <div>
        <OntologyField
          ontology={"ontology" in regesta && regesta.ontology ? regesta.ontology : undefined}
          generationPlaceholder={Boolean(regesta.ontology?.generation_placeholder)}
          regestId={originalRegestId}
          onCreateModelThread={() => onOpenThreads(originalRegestId, true, "datamodel")}
          annotationVersion={regesta.annotation_guideline_delta?.version}
          currentOntologyVersion={
            regesta.ontology?.version ||
            regestId.match(/_ont_(.+?)_ann_/)?.[1] ||
            ""
          }
          onDataUpdate={onDataUpdate}
          dialogState={dialogState}
          ontologyReviewVersionFromUrl={ontologyReviewVersionFromUrl}
          onDialogStateChange={onDialogStateChange}
        />
      </div>

      {"competency_questions" in regesta && regesta.competency_questions && (
        <div>
          <CQ competency_questions={regesta.competency_questions} />
        </div>
      )}
    </div>
  );
};

export default MainContent;
