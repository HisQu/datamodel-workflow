import React, { useState } from "react";
import { IOntology } from "../../types/regestTypes";
import { WorkflowDialogState } from "../../types/workflowTypes";
import OntologyReviewDialog from "./OntologyReviewDialog";
import { useTranslation } from "react-i18next";
import ActionBar from "../ui/ActionBar";
import AppButton from "../ui/AppButton";
import OntologyContentView from "./OntologyContentView";
import StatusMessage from "../ui/StatusMessage";
import AnnotationLabelViewerDialog from "./AnnotationLabelViewerDialog";

interface OntologyFieldProps {
  ontology?: IOntology;
  generationPlaceholder?: boolean;
  regestId?: string;
  annotationVersion?: string;
  currentOntologyVersion?: string;
  onCreateModelThread: () => void;
  onDataUpdate?: () => Promise<void>;
  dialogState?: WorkflowDialogState;
  ontologyReviewVersionFromUrl?: string;
  onDialogStateChange?: (
    nextState: WorkflowDialogState,
    payload?: { nerVersion?: string; ontologyVersion?: string }
  ) => void;
}

const OntologyField: React.FC<OntologyFieldProps> = ({
  ontology,
  generationPlaceholder = false,
  regestId,
  annotationVersion,
  currentOntologyVersion = "",
  onCreateModelThread,
  onDataUpdate,
  dialogState = "none",
  ontologyReviewVersionFromUrl = "",
  onDialogStateChange,
}) => {
  const { t, i18n } = useTranslation();
  const [labelViewerOpen, setLabelViewerOpen] = useState(false);

  const reviewDialogOpen = dialogState === "ontology-review" && Boolean(ontologyReviewVersionFromUrl);

  return (
    <div>
      <div className="flex items-center justify-between px-4 sm:px-0">
        <h3 className="app-title text-base font-semibold">
          {t("ontologyField.title")}
          {ontology?.version ? (
            <span className="app-text-muted ml-2 text-sm font-normal">v{ontology.version}</span>
          ) : null}
        </h3>

        {ontology?.date ? (
          <span className="app-text-muted text-sm">
            {t("ontologyField.createdAt", {
              date: new Date(ontology.date).toLocaleDateString(
                i18n.language === "en" ? "en-US" : "de-DE"
              ),
            })}
          </span>
        ) : null}

        <ActionBar>
          {regestId ? (
            <AppButton
              type="button"
              onClick={onCreateModelThread}
              variant="primary"
              size="sm"
            >
              {t("ontologyField.generate")}
            </AppButton>
          ) : null}
          <AppButton
            type="button"
            onClick={() => setLabelViewerOpen(true)}
            variant="secondary"
            size="sm"
          >
            {t("annotationLabelViewer.button")}
          </AppButton>
        </ActionBar>
      </div>

      {regestId && <p className="app-help-text px-4 sm:px-0">{t("ontologyField.threadResultsHint")}</p>}

      {generationPlaceholder ? (
        <StatusMessage tone="warning" className="mt-4">
          {t("generationPlaceholder.detailHint")}
        </StatusMessage>
      ) : null}

      {ontology && ontology.tbox && ontology.tbox.length > 1 ? (
        <OntologyContentView ontology={ontology} t={t} />
      ) : null}

      <AnnotationLabelViewerDialog
        isOpen={labelViewerOpen}
        defaultOntologyVersion={ontology?.version || currentOntologyVersion}
        onClose={() => setLabelViewerOpen(false)}
      />

      <OntologyReviewDialog
        isOpen={reviewDialogOpen}
        onClose={() => onDialogStateChange?.("none")}
        regestId={regestId || ""}
        version={ontologyReviewVersionFromUrl}
        targetOntologyVersion={ontologyReviewVersionFromUrl}
        annotationVersion={annotationVersion || ""}
        onRetry={onCreateModelThread}
        onApplied={async () => {
          await onDataUpdate?.();
        }}
      />
    </div>
  );
};

export default OntologyField;
