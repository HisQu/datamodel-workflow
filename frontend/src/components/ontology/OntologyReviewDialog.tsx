import React, { useCallback, useEffect, useMemo, useState } from "react";
import { useAuth } from "../../auth/AuthContext";
import ConfirmDialog from "../ConfirmDialog";
import { OntologyGeneratedData } from "../../types/ontologyContracts";
import { useTranslation } from "react-i18next";
import { apiUrl } from "../../config/api";
import ModalShell from "../ui/ModalShell";
import OntologyReviewPanel from "./review/OntologyReviewPanel";
import DownloadMenu from "../ui/DownloadMenu";
import { DownloadFormat, downloadFile, formatBodyForDownload, formatDownloadFilename } from "../../utils/download";

interface OntologyReviewDialogProps {
  isOpen: boolean;
  onClose: () => void;
  regestId: string;
  version: string;
  annotationVersion?: string;
  generatedData?: OntologyGeneratedData | null;
  onRetry?: () => void;
  onSuccess?: () => void;
}

type DiffStatus = "existing" | "new" | "changed";
type SectionKey = "prompts" | "explanation" | "tbox" | "abox";

interface TboxDiffProperty {
  property_iri: string;
  property_label: string;
  status: DiffStatus;
}

interface TboxDiffClass {
  class_iri: string;
  class_label: string;
  status: DiffStatus;
  properties: TboxDiffProperty[];
}

interface TboxDiffSummary {
  new_classes: number;
  existing_classes: number;
  changed_classes: number;
  new_properties: number;
  existing_properties: number;
}

interface TboxDiffData {
  ontology_version: string;
  classes: TboxDiffClass[];
  summary: TboxDiffSummary;
}

interface TboxLineMatcher {
  status: DiffStatus;
  tokens: string[];
}

interface OntologyDownloadPayload {
  regest_id: string;
  ontology_version: string;
  annotation_version?: string;
  explanation: string;
  tbox: string;
  abox: string;
}

const toLocalName = (iri: string): string => {
  const hashIndex = iri.lastIndexOf("#");
  const slashIndex = iri.lastIndexOf("/");
  const cutIndex = Math.max(hashIndex, slashIndex);
  return cutIndex >= 0 ? iri.slice(cutIndex + 1) : iri;
};

const toMatcherTokens = (label: string, iri: string): string[] => {
  const localName = toLocalName(iri);
  const rawTokens = [label, iri, `<${iri}>`, localName, `:${localName}`];
  return Array.from(
    new Set(
      rawTokens.map((token) => token.trim().toLowerCase()).filter((token) => token.length > 1)
    )
  );
};

function getLineStatusClass(status: DiffStatus | null): string {
  if (status === "existing") {
    return "app-diff-existing";
  }
  if (status === "changed") {
    return "app-diff-changed";
  }
  if (status === "new") {
    return "app-diff-new";
  }
  return "app-diff-default";
}

const OntologyReviewDialog: React.FC<OntologyReviewDialogProps> = ({
  isOpen,
  onClose,
  regestId,
  version,
  annotationVersion,
  generatedData,
  onRetry,
  onSuccess,
}) => {
  const { fetchJSON } = useAuth();
  const { t } = useTranslation();

  const [editedExplanation, setEditedExplanation] = useState("");
  const [editedTbox, setEditedTbox] = useState("");
  const [editedAbox, setEditedAbox] = useState("");
  const [editExplanation, setEditExplanation] = useState(false);
  const [editTbox, setEditTbox] = useState(false);
  const [editAbox, setEditAbox] = useState(false);
  const [expandedSections, setExpandedSections] = useState<Record<SectionKey, boolean>>({
    prompts: false,
    explanation: true,
    tbox: false,
    abox: false,
  });
  const [submitting, setSubmitting] = useState(false);
  const [submitResult, setSubmitResult] = useState<{ success: boolean; message: string } | null>(null);
  const [confirmDialogOpen, setConfirmDialogOpen] = useState(false);
  const [tboxDiff, setTboxDiff] = useState<TboxDiffData | null>(null);
  const [tboxDiffLoading, setTboxDiffLoading] = useState(false);
  const [tboxDiffError, setTboxDiffError] = useState<string | null>(null);
  const [reviewLoadError, setReviewLoadError] = useState<string | null>(null);
  const downloadBaseName = useMemo(
    () => `ontology_${regestId || "unknown"}_${version || "latest"}`,
    [regestId, version]
  );

  const formatTboxDiffErrorMessage = useCallback(
    (rawMessage?: string): string => {
      const message = (rawMessage || "").trim();
      const lowered = message.toLowerCase();

      if (!message) {
        return t("ontologyReview.errors.diffUnavailable");
      }
      if (lowered.includes("candidate tbox is empty")) {
        return t("ontologyReview.errors.tboxEmpty");
      }
      if (lowered.includes("prefix \":\" not bound")) {
        return t("ontologyReview.errors.tboxPrefixNotBound");
      }
      if (lowered.includes("invalid candidate tbox turtle content")) {
        return t("ontologyReview.errors.tboxInvalidTurtle");
      }
      return message;
    },
    [t]
  );

  const tboxLineMatchers = useMemo<TboxLineMatcher[]>(() => {
    if (!tboxDiff) {
      return [];
    }
    return tboxDiff.classes.flatMap((classItem) => [
      {
        status: classItem.status,
        tokens: toMatcherTokens(classItem.class_label, classItem.class_iri),
      },
      ...classItem.properties.map((property) => ({
        status: property.status,
        tokens: toMatcherTokens(property.property_label, property.property_iri),
      })),
    ]);
  }, [tboxDiff]);

  const getLineStatus = useCallback(
    (line: string): DiffStatus | null => {
      const normalizedLine = line.toLowerCase().trim();
      if (!normalizedLine) {
        return null;
      }
      const priority: Record<DiffStatus, number> = { existing: 1, changed: 2, new: 3 };
      let selected: DiffStatus | null = null;
      let selectedPriority = 0;
      for (const matcher of tboxLineMatchers) {
        if (!matcher.tokens.some((token) => normalizedLine.includes(token))) {
          continue;
        }
        const matcherPriority = priority[matcher.status];
        if (matcherPriority > selectedPriority) {
          selected = matcher.status;
          selectedPriority = matcherPriority;
        }
      }
      return selected;
    },
    [tboxLineMatchers]
  );

  const toggleSection = (section: SectionKey) => {
    setExpandedSections((previous) => ({ ...previous, [section]: !previous[section] }));
  };

  const fetchTboxDiff = useCallback(
    async (tboxOverride?: string) => {
      try {
        setTboxDiffLoading(true);
        setTboxDiffError(null);
        const response = await fetchJSON<{
          success?: boolean;
          data?: TboxDiffData;
          error?: string;
          message?: string;
        }>(apiUrl("/api/ontology/tbox-diff"), {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            regest_id: regestId,
            version,
            ontology_version: version,
            tbox: tboxOverride || "",
          }),
        });

        if (response.success && response.data) {
          setTboxDiff(response.data);
          return;
        }

        setTboxDiffError(
          formatTboxDiffErrorMessage(
            response.error || response.message || t("ontologyReview.errors.diffUnavailable")
          )
        );
      } catch (requestError) {
        setTboxDiffError(
          formatTboxDiffErrorMessage(
            requestError instanceof Error
              ? requestError.message
              : t("ontologyReview.errors.diffUnavailable")
          )
        );
      } finally {
        setTboxDiffLoading(false);
      }
    },
    [fetchJSON, formatTboxDiffErrorMessage, regestId, t, version]
  );

  const fetchOntologyData = useCallback(async () => {
    try {
      setReviewLoadError(null);
      setSubmitResult(null);
      const response = await fetchJSON<{
        success?: boolean;
        data?: { explanation?: string; tbox?: string; abox?: string };
        error?: string;
        message?: string;
      }>(apiUrl("/api/ontology/review"), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ regest_id: regestId, version }),
      });

      if (!response.success || !response.data) {
        setEditedExplanation("");
        setEditedTbox("");
        setEditedAbox("");
        setTboxDiff(null);
        setTboxDiffError(null);
        setReviewLoadError(
          response.error || response.message || t("ontologyReview.errors.loadFailed")
        );
        return;
      }

      const loadedTbox = response.data.tbox || "";
      setEditedExplanation(response.data.explanation || "");
      setEditedTbox(loadedTbox);
      setEditedAbox(response.data.abox || "");
      setEditExplanation(false);
      setEditTbox(false);
      setEditAbox(false);
      await fetchTboxDiff(loadedTbox);
    } catch (requestError) {
      setEditedExplanation("");
      setEditedTbox("");
      setEditedAbox("");
      setTboxDiff(null);
      setTboxDiffError(null);
      setReviewLoadError(
        requestError instanceof Error
          ? requestError.message
          : t("ontologyReview.errors.loadFailed")
      );
    }
  }, [fetchJSON, fetchTboxDiff, regestId, t, version]);

  useEffect(() => {
    if (!isOpen) {
      return;
    }
    void fetchOntologyData();
  }, [fetchOntologyData, isOpen]);

  const handleAccept = async () => {
    try {
      setSubmitting(true);
      setSubmitResult(null);
      const response = await fetchJSON<{ success?: boolean; message?: string; error?: string }>(
        apiUrl("/api/ontology/accept"),
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            regest_id: regestId,
            version,
            annotation_version: annotationVersion || null,
            explanation: editedExplanation,
            tbox: editedTbox,
            abox: editedAbox,
          }),
        }
      );

      if (response.success) {
        setSubmitResult({
          success: true,
          message: response.message || t("ontologyReview.accept.success"),
        });
        onSuccess?.();
        onClose();
        return;
      }

      setSubmitResult({
        success: false,
        message: response.error || t("ontologyReview.accept.failed"),
      });
    } catch (requestError) {
      setSubmitResult({
        success: false,
        message: requestError instanceof Error ? requestError.message : t("ontologyReview.errors.unknown"),
      });
    } finally {
      setSubmitting(false);
    }
  };

  const rejectCurrentOntology = async () => {
    return fetchJSON<{ success?: boolean; message?: string; error?: string }>(apiUrl("/api/ontology/reject"), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ regest_id: regestId, version }),
    });
  };

  const handleConfirmReject = async () => {
    try {
      setSubmitting(true);
      setSubmitResult(null);
      setConfirmDialogOpen(false);
      const response = await rejectCurrentOntology();
      if (response.success) {
        setSubmitResult({
          success: true,
          message: response.message || t("ontologyReview.reject.success"),
        });
        onClose();
        return;
      }
      setSubmitResult({
        success: false,
        message: response.error || t("ontologyReview.reject.failed"),
      });
    } catch (requestError) {
      setSubmitResult({
        success: false,
        message: requestError instanceof Error ? requestError.message : t("ontologyReview.errors.unknown"),
      });
    } finally {
      setSubmitting(false);
    }
  };

  const handleRetry = async () => {
    try {
      setSubmitting(true);
      const response = await rejectCurrentOntology();
      if (response.success) {
        onRetry?.();
        onClose();
        return;
      }
      setSubmitResult({ success: false, message: t("ontologyReview.retry.deleteFailed") });
    } catch (requestError) {
      setSubmitResult({
        success: false,
        message: requestError instanceof Error ? requestError.message : t("ontologyReview.retry.failed"),
      });
    } finally {
      setSubmitting(false);
    }
  };

  const handleCloseWithCleanup = async () => {
    try {
      await rejectCurrentOntology();
    } catch {
      // Best-effort cleanup on cancel.
    }
    onClose();
  };

  const buildDownloadPayload = useCallback((): OntologyDownloadPayload => {
    return {
      regest_id: regestId,
      ontology_version: version,
      annotation_version: annotationVersion,
      explanation: editedExplanation,
      tbox: editedTbox,
      abox: editedAbox,
    };
  }, [annotationVersion, editedAbox, editedExplanation, editedTbox, regestId, version]);

  const formatDownloadContent = useCallback(
    (format: DownloadFormat): string => {
      const payload = buildDownloadPayload();
      if (format === "json") {
        return formatBodyForDownload(payload, format);
      }

      if (format === "md") {
        return [
          "# Ontology Export",
          `- Regest ID: ${payload.regest_id}`,
          `- Ontology version: ${payload.ontology_version}`,
          payload.annotation_version ? `- Annotation version: ${payload.annotation_version}` : null,
          "",
          "## Explanation",
          payload.explanation || "_No explanation_",
          "",
          "## TBox",
          "```ttl",
          payload.tbox || "",
          "```",
          "",
          "## ABox",
          "```ttl",
          payload.abox || "",
          "```",
        ]
          .filter((line): line is string => line !== null)
          .join("\n");
      }

      return [
        "Ontology Export",
        `Regest ID: ${payload.regest_id}`,
        `Ontology version: ${payload.ontology_version}`,
        payload.annotation_version ? `Annotation version: ${payload.annotation_version}` : null,
        "",
        "Explanation",
        payload.explanation || "No explanation",
        "",
        "TBox",
        payload.tbox || "",
        "",
        "ABox",
        payload.abox || "",
      ]
        .filter((line): line is string => line !== null)
        .join("\n");
    },
    [buildDownloadPayload]
  );

  const handleDownload = useCallback(
    (format: DownloadFormat) => {
      downloadFile({
        filename: formatDownloadFilename(downloadBaseName, format),
        content: formatDownloadContent(format),
        format,
      });
    },
    [downloadBaseName, formatDownloadContent]
  );

  if (!isOpen) {
    return null;
  }

  return (
    <>
      <ModalShell
        title={t("ontologyReview.title")}
        onClose={onClose}
        closeDisabled={submitting}
        headerActions={
          <DownloadMenu
            label={t("common.download", { defaultValue: "Download" })}
            iconOnly={true}
            disabled={!!reviewLoadError}
            busy={submitting}
            defaultFilename={downloadBaseName}
            onSelectFormat={handleDownload}
          />
        }
        size="4xl"
        containerClassName="flex flex-col"
        bodyClassName="flex min-h-0 flex-1 flex-col p-0"
      >
        <OntologyReviewPanel
          t={t}
          reviewLoadError={reviewLoadError}
          generatedData={generatedData || undefined}
          expandedSections={expandedSections}
          onToggleSection={toggleSection}
          editedExplanation={editedExplanation}
          onEditedExplanationChange={setEditedExplanation}
          editExplanation={editExplanation}
          onToggleEditExplanation={() => setEditExplanation((previous) => !previous)}
          editedTbox={editedTbox}
          onEditedTboxChange={setEditedTbox}
          editTbox={editTbox}
          onToggleEditTbox={() => {
            const nextEditValue = !editTbox;
            setEditTbox(nextEditValue);
            if (!nextEditValue) {
              void fetchTboxDiff(editedTbox);
            }
          }}
          editedAbox={editedAbox}
          onEditedAboxChange={setEditedAbox}
          editAbox={editAbox}
          onToggleEditAbox={() => setEditAbox((previous) => !previous)}
          submitting={submitting}
          submitResult={submitResult}
          tboxDiff={tboxDiff}
          tboxDiffLoading={tboxDiffLoading}
          tboxDiffError={tboxDiffError}
          version={version}
          onRecalculateDiff={() => void fetchTboxDiff(editedTbox)}
          getLineStatus={getLineStatus}
          getLineStatusClass={getLineStatusClass}
          onCloseWithCleanup={() => {
            void handleCloseWithCleanup();
          }}
          onOpenRejectConfirm={() => setConfirmDialogOpen(true)}
          onRetry={() => {
            void handleRetry();
          }}
          onAccept={() => {
            void handleAccept();
          }}
        />
      </ModalShell>

      <ConfirmDialog
        isOpen={confirmDialogOpen}
        title={t("ontologyReview.confirmRejectTitle")}
        message={t("ontologyReview.confirmRejectMessage")}
        confirmText={t("ontologyReview.reject.action")}
        cancelText={t("common.cancel")}
        isDangerous={true}
        onConfirm={handleConfirmReject}
        onCancel={() => setConfirmDialogOpen(false)}
        isLoading={submitting}
      />
    </>
  );
};

export default OntologyReviewDialog;
