import React, { useEffect, useState } from "react";
import { IOntology } from "../../types/regestTypes";
import { WorkflowDialogState } from "../../types/workflowTypes";
import OntologyGenerationDialog from "./OntologyGenerationDialog";
import OntologyReviewDialog from "./OntologyReviewDialog";
import { OntologyGeneratedData } from "../../types/ontologyContracts";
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
  onDataUpdate,
  dialogState = "none",
  ontologyReviewVersionFromUrl = "",
  onDialogStateChange,
}) => {
  const { t, i18n } = useTranslation();

  const [generationDialogOpen, setGenerationDialogOpen] = useState(false);
  const [reviewDialogOpen, setReviewDialogOpen] = useState(false);
  const [generatedOntologyData, setGeneratedOntologyData] = useState<OntologyGeneratedData | null>(null);
  const [generatedVersion, setGeneratedVersion] = useState("");
  const [labelViewerOpen, setLabelViewerOpen] = useState(false);

  useEffect(() => {
    setGenerationDialogOpen(false);
    setReviewDialogOpen(false);
    setGeneratedOntologyData(null);
    setGeneratedVersion("");
  }, [regestId]);

  useEffect(() => {
    if (dialogState === "ontology-generate") {
      setGenerationDialogOpen(true);
      setReviewDialogOpen(false);
      return;
    }
    if (dialogState === "ontology-review") {
      const versionForReview = ontologyReviewVersionFromUrl || generatedVersion;
      if (versionForReview) {
        setGeneratedVersion(versionForReview);
        setReviewDialogOpen(true);
      } else {
        setReviewDialogOpen(false);
      }
      setGenerationDialogOpen(false);
      return;
    }
    setGenerationDialogOpen(false);
    setReviewDialogOpen(false);
  }, [dialogState, generatedVersion, ontologyReviewVersionFromUrl]);

  const handleGenerationSuccess = (data: OntologyGeneratedData, version: string) => {
    setGeneratedOntologyData(data);
    setGeneratedVersion(version);
    setGenerationDialogOpen(false);
    setReviewDialogOpen(true);
    onDialogStateChange?.("ontology-review", { ontologyVersion: version });
  };

  const handleRetryGeneration = () => {
    setReviewDialogOpen(false);
    setGeneratedVersion("");
    setGenerationDialogOpen(true);
    onDialogStateChange?.("ontology-generate");
  };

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
              onClick={() => {
                setGeneratedOntologyData(null);
                setGeneratedVersion("");
                setReviewDialogOpen(false);
                setGenerationDialogOpen(true);
                onDialogStateChange?.("ontology-generate");
              }}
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

      {generationPlaceholder ? (
        <StatusMessage tone="warning" className="mt-4">
          {t("generationPlaceholder.detailHint")}
        </StatusMessage>
      ) : null}

      {ontology && ontology.tbox && ontology.tbox.length > 1 ? (
        <OntologyContentView ontology={ontology} t={t} />
      ) : null}

      <OntologyGenerationDialog
        isOpen={generationDialogOpen}
        onClose={() => {
          setGenerationDialogOpen(false);
          onDialogStateChange?.("none");
        }}
        regestId={regestId || ""}
        currentAnnotationVersion={annotationVersion}
        onGenerationSuccess={handleGenerationSuccess}
      />

      <AnnotationLabelViewerDialog
        isOpen={labelViewerOpen}
        defaultOntologyVersion={ontology?.version || currentOntologyVersion}
        onClose={() => setLabelViewerOpen(false)}
      />

      <OntologyReviewDialog
        isOpen={reviewDialogOpen}
        onClose={() => {
          setReviewDialogOpen(false);
          setGeneratedOntologyData(null);
          setGeneratedVersion("");
          onDialogStateChange?.("none");
        }}
        regestId={regestId || ""}
        version={generatedVersion}
        targetOntologyVersion={generatedVersion}
        annotationVersion={annotationVersion || ""}
        generatedData={generatedOntologyData}
        onRetry={handleRetryGeneration}
        onApplied={async () => {
          await onDataUpdate?.();
        }}
      />
    </div>
  );
};

export default OntologyField;
