import React, { useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { createApiClient } from "../../api/client";
import { useAuth } from "../../auth/AuthContext";
import { useGithubTags } from "../../hooks/useGithubTags";
import { withBranchQuery } from "../../ontologyBranch/branchUrls";
import { useOntologyBranch } from "../../ontologyBranch/OntologyBranchContext";
import AppButton from "../ui/AppButton";
import LoadingIndicator from "../ui/LoadingIndicator";
import ModalShell from "../ui/ModalShell";
import StatusMessage from "../ui/StatusMessage";
import VersionSelector from "../ui/VersionSelector";

interface AnnotationLabelsResponse {
  success?: boolean;
  available?: boolean;
  labels?: string[];
  error?: string;
  detail?: string;
  message?: string;
}

interface AnnotationLabelViewerDialogProps {
  isOpen: boolean;
  defaultOntologyVersion?: string;
  onClose: () => void;
}

export default function AnnotationLabelViewerDialog({
  isOpen,
  defaultOntologyVersion = "",
  onClose,
}: AnnotationLabelViewerDialogProps) {
  const { t } = useTranslation();
  const { fetchJSON } = useAuth();
  const { activeBranch } = useOntologyBranch();
  const api = createApiClient(fetchJSON);
  const { tags, loading: tagsLoading, error: tagsError, reload: reloadTags } =
    useGithubTags({ api, kind: "ontology", branch: activeBranch });
  const [selectedVersion, setSelectedVersion] = useState("");
  const [labels, setLabels] = useState<string[]>([]);
  const [loadingLabels, setLoadingLabels] = useState(false);
  const [unavailable, setUnavailable] = useState(false);
  const [labelsError, setLabelsError] = useState<string | null>(null);
  const defaultVersionRef = useRef(defaultOntologyVersion);
  defaultVersionRef.current = defaultOntologyVersion;

  const versionOptions = useMemo(
    () =>
      tags.map((tag) => ({
        value: tag.name,
        label: t("annotationLabelViewer.versionLabel", {
          version: tag.name.startsWith("v") ? tag.name.slice(1) : tag.name,
        }),
      })),
    [tags, t]
  );

  useEffect(() => {
    let active = true;
    setSelectedVersion("");
    setLabels([]);
    setLoadingLabels(false);
    setUnavailable(false);
    setLabelsError(null);
    if (!isOpen) {
      return;
    }
    void reloadTags().then((freshTags) => {
      if (!active || !freshTags?.length) {
        return;
      }
      const defaultVersion = defaultVersionRef.current.replace(/^v/, "");
      const preferred = freshTags.find(
        (tag) => tag.name.replace(/^v/, "") === defaultVersion
      );
      setSelectedVersion(preferred?.name || freshTags[0].name);
    });
    return () => {
      active = false;
    };
  }, [isOpen, reloadTags]);

  useEffect(() => {
    if (!isOpen || !selectedVersion) {
      return;
    }
    let active = true;
    setLoadingLabels(true);
    setLabels([]);
    setUnavailable(false);
    setLabelsError(null);

    const loadLabels = async () => {
      try {
        const labelResponse = await api.get<AnnotationLabelsResponse>(
          withBranchQuery(
            `/api/github_annotation/labels?ontology_version=${encodeURIComponent(selectedVersion)}`,
            activeBranch
          )
        );
        if (!labelResponse.success) {
          throw new Error(
            labelResponse.detail ||
              labelResponse.error ||
              labelResponse.message ||
              t("annotationLabelViewer.loadFailed")
          );
        }
        if (!labelResponse.available) {
          if (active) {
            setUnavailable(true);
          }
          return;
        }

        if (active) {
          setLabels(labelResponse.labels || []);
        }
      } catch (error) {
        if (active) {
          setLabelsError(
            error instanceof Error
              ? error.message
              : t("annotationLabelViewer.loadFailed")
          );
        }
      } finally {
        if (active) {
          setLoadingLabels(false);
        }
      }
    };

    void loadLabels();
    return () => {
      active = false;
    };
  }, [activeBranch, api, isOpen, selectedVersion, t]);

  if (!isOpen) {
    return null;
  }

  return (
    <ModalShell
      title={t("annotationLabelViewer.title")}
      subtitle={t("annotationLabelViewer.subtitle")}
      onClose={onClose}
      size="2xl"
      bodyClassName="max-h-[calc(92vh-156px)] space-y-4 overflow-y-auto px-6 py-4"
      footer={
        <div className="flex justify-end">
          <AppButton type="button" variant="secondary" onClick={onClose}>
            {t("common.close")}
          </AppButton>
        </div>
      }
    >
      <VersionSelector
        id="annotation-labellist-version"
        label={t("annotationLabelViewer.selectVersion")}
        value={selectedVersion}
        options={versionOptions}
        placeholder={t("annotationLabelViewer.chooseVersion")}
        onChange={setSelectedVersion}
        disabled={tagsLoading || !tags.length}
        loadingText={tagsLoading ? t("annotationLabelViewer.loadingVersions") : undefined}
        errorText={tagsError}
      />

      {loadingLabels ? (
        <LoadingIndicator label={t("annotationLabelViewer.loadingLabels")} className="py-6" />
      ) : null}
      {labelsError ? (
        <StatusMessage tone="error" title={t("annotationLabelViewer.loadError")}>
          {labelsError}
        </StatusMessage>
      ) : null}
      {!loadingLabels && !labelsError && unavailable ? (
        <StatusMessage tone="warning">{t("annotationLabelViewer.unavailable")}</StatusMessage>
      ) : null}
      {!loadingLabels && !labelsError && !unavailable && labels.length > 0 ? (
        <ul className="divide-y divide-[var(--app-border)] rounded border border-[var(--app-border)]">
          {labels.map((id) => (
            <li key={id} className="app-text break-all px-3 py-2 text-sm">
              {id}
            </li>
          ))}
        </ul>
      ) : null}
      {!loadingLabels && !labelsError && !unavailable && selectedVersion && !labels.length ? (
        <StatusMessage tone="warning">{t("annotationLabelViewer.empty")}</StatusMessage>
      ) : null}
      {!tagsLoading && !tagsError && !tags.length ? (
        <StatusMessage tone="warning">{t("annotationLabelViewer.noVersions")}</StatusMessage>
      ) : null}
    </ModalShell>
  );
}
