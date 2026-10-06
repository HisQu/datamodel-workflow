import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { useAuth } from "../../../auth/AuthContext";
import { createApiClient } from "../../../api/client";
import { apiUrl } from "../../../config/api";
import { useOntologyBranch } from "../../../ontologyBranch/OntologyBranchContext";
import { withBranchQuery } from "../../../ontologyBranch/branchUrls";
import { normalizeTagVersion, useGithubTags } from "../../../hooks/useGithubTags";
import { useOntologyFileManifest } from "../../../hooks/useOntologyFileManifest";
import { ontologyVersionIdentity } from "../../../types/ontologyContracts";
import { ArrowDownTrayIcon, ChevronDownIcon } from "@heroicons/react/20/solid";
import {
  calculateNextVersion,
  formatVersionWithPrefix,
  formatVersionWithoutPrefix,
} from "../../../utils/versionUtils";
import StatusMessage from "../../ui/StatusMessage";
import VersionSelector from "../../ui/VersionSelector";
import LoadingIndicator from "../../ui/LoadingIndicator";
import VersionBumpDialog from "../../VersionBump";
import AnnotationLabelEditorDialog, {
  OntologyLabelFileContent,
} from "../AnnotationLabelEditorDialog";
import OntologyImportDialog, {
  OntologyImportFileSelection,
} from "../OntologyImportDialog";
import OntologyViewer from "./OntologyViewer";
import {
  OntologyDisplayMode,
  OntologyEntity,
  OntologyViewerFile,
  OntologyViewerPane,
  OntologyViewerResponse,
  ONTOLOGY_VIEWER_PANES,
  isOntologyDisplayMode,
  isOntologyViewerPane,
  OntologyEntityType,
} from "./types";

interface OntologyViewerPageProps {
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

const DEFAULT_DISPLAY_MODE: OntologyDisplayMode = "structured";
const DEFAULT_ENTITY_TYPE: OntologyViewerPane = "classes";
const FETCH_VIEWER_FALLBACK_ERROR = "Failed to load ontology viewer data.";
const VIEWER_RESPONSE_CACHE = new Map<string, OntologyViewerResponse>();

export default function OntologyViewerPage({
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

  const displayMode = isOntologyDisplayMode(displayModeFromUrl)
    ? displayModeFromUrl
    : DEFAULT_DISPLAY_MODE;
  const entityType = isOntologyViewerPane(entityTypeFromUrl)
    ? entityTypeFromUrl
    : DEFAULT_ENTITY_TYPE;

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
  const preferredTag = preferredVersionFromRegest
    ? tags.find(
        (tag) =>
          normalizeTagVersion(tag.name) === normalizeTagVersion(preferredVersionFromRegest)
      )
    : undefined;
  const selectedVersion = versionFromUrl || preferredTag?.name || tags[0]?.name || "";
  const latestOntologyVersion = normalizeTagVersion(tags[0]?.name || "");

  const [viewerResponse, setViewerResponse] = useState<OntologyViewerResponse | null>(null);
  const [viewerLoading, setViewerLoading] = useState(false);
  const [viewerError, setViewerError] = useState<string | null>(null);
  const [ontologyImportOpen, setOntologyImportOpen] = useState(false);
  const [labelEditorOpen, setLabelEditorOpen] = useState(false);
  const [versionBumpDialogOpen, setVersionBumpDialogOpen] = useState(false);
  const [annotationLabels, setAnnotationLabels] = useState<string[] | null>(null);
  const [ontologyFiles, setOntologyFiles] = useState<OntologyImportFileSelection[]>([]);
  const manifestByFilename = useMemo(
    () => new Map(manifestFiles.map((file) => [file.filename, file])),
    [manifestFiles]
  );
  const selectedFileIds = useMemo(
    () => new Set(ontologyFiles.filter((file) => file.known).map((file) => file.id)),
    [ontologyFiles]
  );
  const canPushOntologyFiles =
    manifestFiles.length > 0 &&
    ontologyFiles.length > 0 &&
    !manifestLoading &&
    !manifestError &&
    ontologyFiles.every((file) => file.known && file.ttlContent.trim()) &&
    manifestFiles.every((file) => selectedFileIds.has(file.id));
  const labelFiles = useMemo<OntologyLabelFileContent[]>(
    () =>
      ontologyFiles
        .filter((file) => file.known)
        .map((file) => ({ id: file.id, ttl_content: file.ttlContent })),
    [ontologyFiles]
  );

  useEffect(() => {
    void reloadTags();
  }, [reloadTags]);

  useEffect(() => {
    if (!versionFromUrl && selectedVersion) {
      onViewerParamsChange({ ontology_viewer_version: selectedVersion });
    }
  }, [onViewerParamsChange, selectedVersion, versionFromUrl]);

  useEffect(() => {
    if (!annotationLabelFromUrl || !viewerResponse?.files?.length) {
      return;
    }
    const responseVersion = viewerResponse.version || viewerResponse.files[0].model.source.version;
    const versionMarker = responseVersion.lastIndexOf("_v");
    const unscopedResponseVersion =
      versionMarker >= 0
        ? responseVersion.slice(versionMarker + 2).split(":", 1)[0]
        : responseVersion.split(":", 1)[0];
    const responseMatchesVersion =
      normalizeTagVersion(unscopedResponseVersion) ===
      normalizeTagVersion(selectedVersion);
    if (!responseMatchesVersion) return;

    const normalizedLabel = annotationLabelFromUrl.trim().toLocaleLowerCase();
    let match: { file: OntologyViewerFile; entity: OntologyEntity } | null = null;
    for (const file of viewerResponse.files) {
      for (const pane of ONTOLOGY_VIEWER_PANES) {
        if (pane === "relations") continue;
        const entity = file.model.entitiesByType[pane].find((candidate) =>
          candidate.label.some(
            (label) => label.value.trim().toLocaleLowerCase() === normalizedLabel
          )
        );
        if (entity) {
          match = { file, entity };
          break;
        }
      }
      if (match) break;
    }

    onViewerParamsChange(
      match
        ? {
            ontology_file: match.file.id,
            ontology_entity_type: match.entity.type,
            ontology_entity_iri: match.entity.iri,
            ontology_entity_label: null,
            ontology_entity_none: null,
          }
        : {
            ontology_file: null,
            ontology_entity_type: "classes",
            ontology_entity_iri: null,
            ontology_entity_label: null,
            ontology_entity_none: "true",
          }
    );
  }, [annotationLabelFromUrl, onViewerParamsChange, selectedVersion, viewerResponse]);

  useEffect(() => {
    if (!selectedVersion) {
      setViewerResponse(null);
      return;
    }

    const requestSeq = ++requestSeqRef.current;
    const cacheKey = `${activeBranch}:${selectedVersion}`;
    const cachedResponse = VIEWER_RESPONSE_CACHE.get(cacheKey);
    if (cachedResponse?.files?.length) {
      setViewerResponse(cachedResponse);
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
        setViewerResponse(response);
      } catch (err) {
        if (requestSeq !== requestSeqRef.current) {
          return;
        }
        setViewerResponse(null);
        setViewerError(err instanceof Error ? err.message : FETCH_VIEWER_FALLBACK_ERROR);
      } finally {
        if (requestSeq === requestSeqRef.current) {
          setViewerLoading(false);
        }
      }
    };

    void loadViewer();
  }, [activeBranch, api, selectedVersion]);

  const selectedViewerFile: OntologyViewerFile | null = useMemo(() => {
    if (!viewerResponse?.files?.length) {
      return null;
    }
    return (
      viewerResponse.files.find((file) => file.id === fileIdFromUrl) ||
      viewerResponse.files[0]
    );
  }, [fileIdFromUrl, viewerResponse]);

  const updateDisplayMode = useCallback(
    (mode: OntologyDisplayMode) => {
      onViewerParamsChange({ ontology_display: mode });
    },
    [onViewerParamsChange]
  );

  const updateEntityType = useCallback(
    (nextEntityType: OntologyViewerPane) => {
      onViewerParamsChange({
        ontology_entity_type: nextEntityType,
        ontology_entity_iri: null,
        ontology_entity_none: null,
      });
    },
    [onViewerParamsChange]
  );

  const updateSelectedEntity = useCallback(
    (iri: string, nextEntityType?: OntologyEntityType) => {
      onViewerParamsChange({
        ...(nextEntityType ? { ontology_entity_type: nextEntityType } : {}),
        ontology_entity_iri: iri,
        ontology_entity_none: null,
      });
    },
    [onViewerParamsChange]
  );

  const clearImportedFile = () => {
    setOntologyFiles([]);
    setAnnotationLabels(null);
  };

  const handleFileRead = useCallback(
    async (fileList: FileList | File[]) => {
      const files = Array.from(fileList).filter((file) => file.name.endsWith(".ttl"));
      const selections = await Promise.all(
        files.map(
          (file) =>
            new Promise<OntologyImportFileSelection>((resolve) => {
              const manifestFile = manifestByFilename.get(file.name);
              const reader = new FileReader();
              reader.onload = (event) => {
                resolve({
                  id: manifestFile?.id || `unknown:${file.name}`,
                  filename: file.name,
                  ttlContent: (event.target?.result as string) || "",
                  known: Boolean(manifestFile),
                  label: manifestFile?.label,
                });
              };
              reader.readAsText(file);
            })
        )
      );
      setOntologyFiles((previous) => {
        const byId = new Map(previous.map((file) => [file.id, file]));
        selections.forEach((file) => byId.set(file.id, file));
        return Array.from(byId.values());
      });
    },
    [manifestByFilename]
  );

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
          ontology_files: ontologyFiles
            .filter((file) => file.known)
            .map((file) => ({
              id: file.id,
              ttl_content: file.ttlContent,
            })),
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
      ontology_entity_label: null,
      ontology_entity_none: null,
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
                ontology_entity_label: null,
                ontology_entity_none: null,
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
          <OntologyViewer
            model={selectedViewerFile.model}
            rawTtl={selectedViewerFile.raw_ttl || ""}
            rawEditable={false}
            hideHeading
            leadingControl={
              <div className="relative inline-flex min-w-0">
                <select
                  id="ontology-viewer-file"
                  aria-label={t("ontologyViewer.file")}
                  className="app-button app-button-secondary app-button-sm app-select inline-flex min-w-[13rem] max-w-[22rem] cursor-pointer items-center justify-start pr-9 text-left focus:outline-none"
                  value={selectedViewerFile.id}
                  onChange={(event) => {
                    onViewerParamsChange({
                      ontology_file: event.target.value,
                      ontology_entity_iri: null,
                      ontology_entity_none: null,
                    });
                  }}
                >
                  {viewerResponse?.files?.map((file) => (
                    <option key={file.id} value={file.id}>
                      {file.id === "all" ? t("ontologyViewer.allFiles") : file.label}
                    </option>
                  ))}
                </select>
                <ChevronDownIcon
                  aria-hidden="true"
                  className="app-text-muted pointer-events-none absolute right-2 h-4 w-4 self-center"
                />
              </div>
            }
            displayMode={displayMode}
            entityType={entityType}
            selectedEntityIri={selectedEntityIriFromUrl}
            selectDefaultEntity={!noEntitySelectedFromUrl}
            storageScope={`ontologyViewer:${activeBranch}:${normalizeTagVersion(selectedVersion)}:${selectedViewerFile.id}`}
            onDisplayModeChange={updateDisplayMode}
            onEntityTypeChange={updateEntityType}
            onSelectEntity={updateSelectedEntity}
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
        onRemoveFile={(id) =>
          setOntologyFiles((previous) => previous.filter((file) => file.id !== id))
        }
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
