import React, { useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { useAuth } from "../../../auth/AuthContext";
import { createApiClient } from "../../../api/client";
import { apiUrl } from "../../../config/api";
import { useOntologyBranch } from "../../../ontologyBranch/OntologyBranchContext";
import { withBranchQuery } from "../../../ontologyBranch/branchUrls";
import { normalizeTagVersion, useGithubTags } from "../../../hooks/useGithubTags";
import { useOntologyFileManifest } from "../../../hooks/useOntologyFileManifest";
import { useOntologyImportFiles } from "../../../hooks/useOntologyImportFiles";
import { ontologyVersionIdentity } from "../../../types/ontologyContracts";
import { ArrowDownTrayIcon } from "@heroicons/react/20/solid";
import {
  calculateNextVersion,
  formatVersionWithPrefix,
  formatVersionWithoutPrefix,
} from "../../../utils/versionUtils";
import StatusMessage from "../../ui/StatusMessage";
import VersionSelector from "../../ui/VersionSelector";
import LoadingIndicator from "../../ui/LoadingIndicator";
import VersionBumpDialog from "../../VersionBump";
import AnnotationLabelEditorDialog from "../AnnotationLabelEditorDialog";
import OntologyImportDialog from "../OntologyImportDialog";
import OntologyViewer from "./OntologyViewer";
import { useOntologyViewerControls } from "./useOntologyViewerControls";
import {
  OntologyEntity,
  ONTOLOGY_VIEWER_PANES,
  OntologyViewerFile,
  OntologyViewerResponse,
} from "./types";

export interface OntologyViewerPageProps {
  versionFromUrl: string;
  displayModeFromUrl: string | null;
  entityTypeFromUrl: string | null;
  selectedEntityIriFromUrl: string | null;
  fileIdFromUrl: string | null;
  annotationLabelFromUrl?: string | null;
  noEntitySelectedFromUrl?: boolean;
  preferredVersionFromRegest?: string;
  onViewerParamsChange: (updates: Record<string, string | null | undefined>) => void;
}

const FETCH_VIEWER_FALLBACK_ERROR = "Failed to load ontology viewer data.";
const VIEWER_RESPONSE_CACHE = new Map<string, OntologyViewerResponse>();

export default function HistoricalOntologyViewerPage({
  versionFromUrl,
  displayModeFromUrl,
  entityTypeFromUrl,
  selectedEntityIriFromUrl,
  fileIdFromUrl,
  annotationLabelFromUrl = null,
  noEntitySelectedFromUrl = false,
  preferredVersionFromRegest = "",
  onViewerParamsChange,
}: OntologyViewerPageProps) {
  const { t } = useTranslation();
  const { fetchJSON } = useAuth();
  const { activeBranch } = useOntologyBranch();
  const api = createApiClient(fetchJSON);
  const requestSeqRef = useRef(0);

  const viewerControls = useOntologyViewerControls({
    displayModeFromUrl,
    entityTypeFromUrl,
    onViewerParamsChange,
  });

  const {
    tags,
    loading: tagsLoading,
    error: tagsError,
    reload: reloadTags,
  } = useGithubTags({ api, kind: "ontology", branch: activeBranch });
  const {
    files: manifestFiles,
    loading: manifestLoading,
    error: manifestError,
  } = useOntologyFileManifest(api);

  const versionOptions = useMemo(
    () =>
      tags.map((tag) => ({
        value: tag.name,
        label: tag.name,
      })),
    [tags]
  );
  const preferredTag = tags.find((tag) => preferredVersionFromRegest &&
    normalizeTagVersion(tag.name) === normalizeTagVersion(preferredVersionFromRegest));
  const selectedVersion = versionFromUrl || preferredTag?.name || tags[0]?.name || "";
  const latestOntologyVersion = normalizeTagVersion(tags[0]?.name || "");

  const [loadedViewer, setLoadedViewer] = useState<{ key: string; response: OntologyViewerResponse } | null>(null);
  const viewerKey = selectedVersion ? `${activeBranch}:${selectedVersion}` : "";
  const viewerResponse = loadedViewer?.key === viewerKey ? loadedViewer.response : null;
  const [viewerLoading, setViewerLoading] = useState(false);
  const [viewerError, setViewerError] = useState<string | null>(null);
  const [ontologyImportOpen, setOntologyImportOpen] = useState(false);
  const [labelEditorOpen, setLabelEditorOpen] = useState(false);
  const [versionBumpDialogOpen, setVersionBumpDialogOpen] = useState(false);
  const [annotationLabels, setAnnotationLabels] = useState<string[] | null>(null);

  const {
    files: ontologyFiles, payload: labelFiles, complete,
    error: fileReadError, read: handleFileRead, remove: removeFile, reset: resetFiles,
  } = useOntologyImportFiles(manifestFiles);
  const canPushOntologyFiles = complete && !manifestLoading && !manifestError;

  useEffect(() => {
    void reloadTags();
  }, [reloadTags]);

  useEffect(() => {
    if (!versionFromUrl && selectedVersion && !annotationLabelFromUrl) {
      onViewerParamsChange({ ontology_viewer_version: selectedVersion });
    }
  }, [annotationLabelFromUrl, onViewerParamsChange, selectedVersion, versionFromUrl]);

  useEffect(() => {
    if (!annotationLabelFromUrl || !viewerResponse?.files?.length) return;
    const normalizedLabel = annotationLabelFromUrl.trim().toLocaleLowerCase();
    let match: { file: OntologyViewerFile; entity: OntologyEntity } | null = null;
    for (const file of viewerResponse.files) {
      for (const pane of ONTOLOGY_VIEWER_PANES) {
        if (pane === "relations") continue;
        const entity = file.model.entitiesByType[pane].find((candidate) =>
          candidate.label.some((label) => label.value.trim().toLocaleLowerCase() === normalizedLabel));
        if (entity) {
          match = { file, entity };
          break;
        }
      }
      if (match) break;
    }
    onViewerParamsChange({
      ontology_viewer_version: selectedVersion,
      ontology_file: match?.file.id ?? null,
      ontology_entity_type: match?.entity.type ?? "classes",
      ontology_entity_iri: match?.entity.iri ?? null,
      ontology_entity_label: null,
      ontology_entity_none: match ? null : "true",
    });
  }, [annotationLabelFromUrl, onViewerParamsChange, selectedVersion, viewerResponse]);

  useEffect(() => {
    if (!selectedVersion) {
      ++requestSeqRef.current;
      setLoadedViewer(null);
      return;
    }

    const requestSeq = ++requestSeqRef.current;
    const cacheKey = viewerKey;
    const cachedResponse = VIEWER_RESPONSE_CACHE.get(cacheKey);
    if (cachedResponse?.files?.length) {
      setLoadedViewer({ key: cacheKey, response: cachedResponse });
      setViewerError(null);
      setViewerLoading(false);
      return;
    }

    const loadViewer = async () => {
      try {
        setViewerLoading(true);
        setViewerError(null);
        const response = await api.get<OntologyViewerResponse>(
          withBranchQuery(
            `/api/github_ontology/viewer/${encodeURIComponent(selectedVersion)}`,
            activeBranch
          )
        );
        if (requestSeq !== requestSeqRef.current) {
          return;
        }
        if (!response.success || !response.files?.length) {
          throw new Error(response.error || response.message || FETCH_VIEWER_FALLBACK_ERROR);
        }
        VIEWER_RESPONSE_CACHE.set(cacheKey, response);
        setLoadedViewer({ key: cacheKey, response });
      } catch (err) {
        if (requestSeq !== requestSeqRef.current) {
          return;
        }
        setLoadedViewer(null);
        setViewerError(err instanceof Error ? err.message : FETCH_VIEWER_FALLBACK_ERROR);
      } finally {
        if (requestSeq === requestSeqRef.current) {
          setViewerLoading(false);
        }
      }
    };

    void loadViewer();
  }, [activeBranch, api, selectedVersion, viewerKey]);

  const selectedViewerFile: OntologyViewerFile | null = useMemo(() => {
    if (!viewerResponse?.files?.length) {
      return null;
    }
    return (
      viewerResponse.files.find((file) => file.id === fileIdFromUrl) ||
      viewerResponse.files[0]
    );
  }, [fileIdFromUrl, viewerResponse]);

  const clearImportedFile = () => {
    resetFiles();
    setAnnotationLabels(null);
  };

  const handleOntologyVersionSubmit = async (
    versionType: "major" | "minor" | "patch",
    commitMessage: string
  ): Promise<boolean> => {
    if (!ontologyFiles.length) {
      throw new Error(t("ontologyViewer.errors.noFileSelected"));
    }

    if (!canPushOntologyFiles) {
      throw new Error(t("ontologyViewer.errors.ttlEmpty"));
    }
    if (!annotationLabels?.length) {
      throw new Error(t("annotationLabelEditor.emptySelection"));
    }

    const baseVersion = latestOntologyVersion || "0.0.0";
    const nextVersion = formatVersionWithoutPrefix(
      calculateNextVersion(baseVersion, versionType)
    );

    const response = await fetchJSON<{ success?: boolean; error?: string; message?: string }>(
      apiUrl("/api/github_ontology/upload"),
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          ontology_files: labelFiles,
          ontology_identity: ontologyVersionIdentity(activeBranch, nextVersion),
          annotation_labels: annotationLabels,
          changelog_entry: commitMessage,
          commit_prefix: `[${versionType.toUpperCase()}] `,
        }),
      }
    );

    if (!response.success) {
      throw new Error(
        response.error || response.message || t("ontologyViewer.errors.uploadFailed")
      );
    }

    VIEWER_RESPONSE_CACHE.clear();
    clearImportedFile();
    setAnnotationLabels(null);
    setLabelEditorOpen(false);
    setVersionBumpDialogOpen(false);
    setOntologyImportOpen(false);
    await reloadTags();
    onViewerParamsChange({
      ontology_viewer_version: formatVersionWithPrefix(nextVersion),
      ontology_entity_iri: null,
    });
    return true;
  };

  return (
    <div className="flex-1 space-y-5 p-4">
      <div className="px-4 sm:px-0">
        <div className="min-w-[240px] flex-1">
          <VersionSelector
            id="ontology-viewer-version"
            label={t("ontologyViewer.version")}
            value={selectedVersion}
            options={versionOptions}
            onChange={(nextVersion) =>
              onViewerParamsChange({
                ontology_viewer_version: nextVersion,
                ontology_entity_iri: null,
              })
            }
            placeholder={t("ontologyViewer.chooseVersion")}
            disabled={tagsLoading}
            loadingText={tagsLoading ? t("ontologyViewer.loadingVersions") : undefined}
            errorText={tagsError ? t("ontologyViewer.errorLoading", { error: tagsError }) : null}
            actions={[
              {
                label: t("ontologyViewer.import"),
                icon: <ArrowDownTrayIcon className="h-4 w-4" />,
                onSelect: () => setOntologyImportOpen(true),
              },
            ]}
          />
        </div>
      </div>

      {viewerLoading ? (
        <LoadingIndicator label={t("ontologyViewer.loading")} className="py-10" />
      ) : null}

      {viewerError ? (
        <StatusMessage tone="error" title={t("ontologyViewer.loadError")}>
          {viewerError}
        </StatusMessage>
      ) : null}

      {!viewerLoading && !viewerError && !selectedVersion ? (
        <StatusMessage tone="info" title={t("ontologyViewer.noVersionTitle")}>
          {t("ontologyViewer.noVersionBody")}
        </StatusMessage>
      ) : null}

      {!viewerLoading && selectedViewerFile ? (
        <div className="space-y-3">
          <div className="max-w-md px-4 sm:px-0">
            <label htmlFor="ontology-viewer-file" className="app-label app-label-spaced">
              {t("ontologyViewer.file")}
            </label>
            <select
              id="ontology-viewer-file"
              className="app-select"
              value={selectedViewerFile.id}
              onChange={(event) => {
                onViewerParamsChange({
                  ontology_file: event.target.value,
                  ontology_entity_iri: null,
                  ontology_entity_label: null,
                  ontology_entity_none: null,
                });
              }}
            >
              {viewerResponse?.files?.map((file) => (
                <option key={file.id} value={file.id}>
                  {file.label}
                </option>
              ))}
            </select>
          </div>
          <OntologyViewer
            model={selectedViewerFile.model}
            rawTtl={selectedViewerFile.raw_ttl || ""}
            rawEditable={false}
            {...viewerControls}
            selectedEntityIri={selectedEntityIriFromUrl}
            selectDefaultEntity={!annotationLabelFromUrl && !noEntitySelectedFromUrl}
            storageScope={`ontologyViewer:${activeBranch}:${normalizeTagVersion(selectedVersion)}:${selectedViewerFile.id}`}
            t={t}
          />
        </div>
      ) : null}

      <OntologyImportDialog
        isOpen={ontologyImportOpen}
        manifestFiles={manifestFiles}
        selectedFiles={ontologyFiles}
        manifestLoading={manifestLoading}
        manifestError={manifestError}
        fileReadError={fileReadError}
        canPushToGithub={canPushOntologyFiles}
        onClose={() => {
          setOntologyImportOpen(false);
          clearImportedFile();
        }}
        onFileInputChange={(event) => {
          const files = event.target.files;
          if (files) {
            void handleFileRead(files);
          }
        }}
        onDragOver={(event) => {
          event.preventDefault();
          event.stopPropagation();
        }}
        onDrop={(event) => {
          event.preventDefault();
          event.stopPropagation();
          const files = event.dataTransfer.files;
          if (files?.length) {
            void handleFileRead(files);
          }
        }}
        onRemoveFile={removeFile}
        onPushToGithub={() => {
          setOntologyImportOpen(false);
          setLabelEditorOpen(true);
        }}
        t={t}
      />

      <AnnotationLabelEditorDialog
        isOpen={labelEditorOpen}
        branch={activeBranch}
        ontologyFiles={labelFiles}
        initialSelection={annotationLabels}
        onClose={() => {
          setLabelEditorOpen(false);
          setOntologyImportOpen(true);
        }}
        onSubmit={(labels) => {
          setAnnotationLabels(labels);
          setLabelEditorOpen(false);
          setVersionBumpDialogOpen(true);
        }}
      />

      <VersionBumpDialog
        isOpen={versionBumpDialogOpen}
        onClose={() => {
          setVersionBumpDialogOpen(false);
          setLabelEditorOpen(true);
        }}
        onSubmit={handleOntologyVersionSubmit}
        currentVersion={latestOntologyVersion || "0.0.0"}
      />
    </div>
  );
}
