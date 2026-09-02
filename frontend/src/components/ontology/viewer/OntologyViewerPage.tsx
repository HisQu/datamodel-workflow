import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { useAuth } from "../../../auth/AuthContext";
import { createApiClient } from "../../../api/client";
import { apiUrl } from "../../../config/api";
import { useOntologyBranch } from "../../../ontologyBranch/OntologyBranchContext";
import { withBranchQuery } from "../../../ontologyBranch/branchUrls";
import { normalizeTagVersion, useGithubTags } from "../../../hooks/useGithubTags";
import { ontologyVersionIdentity } from "../../../types/ontologyContracts";
import {
  calculateNextVersion,
  formatVersionWithPrefix,
  formatVersionWithoutPrefix,
} from "../../../utils/versionUtils";
import AppButton from "../../ui/AppButton";
import StatusMessage from "../../ui/StatusMessage";
import VersionSelector from "../../ui/VersionSelector";
import LoadingIndicator from "../../ui/LoadingIndicator";
import VersionBumpDialog from "../../VersionBump";
import OntologyImportDialog from "../OntologyImportDialog";
import OntologyViewer from "./OntologyViewer";
import {
  OntologyDisplayMode,
  OntologyEntityType,
  OntologyViewerResponse,
  isOntologyDisplayMode,
  isOntologyEntityType,
} from "./types";

interface OntologyViewerPageProps {
  versionFromUrl: string;
  displayModeFromUrl: string | null;
  entityTypeFromUrl: string | null;
  selectedEntityIriFromUrl: string | null;
  onViewerParamsChange: (updates: Record<string, string | null | undefined>) => void;
}

const DEFAULT_DISPLAY_MODE: OntologyDisplayMode = "structured";
const DEFAULT_ENTITY_TYPE: OntologyEntityType = "classes";
const FETCH_VIEWER_FALLBACK_ERROR = "Failed to load ontology viewer data.";
const VIEWER_RESPONSE_CACHE = new Map<string, OntologyViewerResponse>();

export default function OntologyViewerPage({
  versionFromUrl,
  displayModeFromUrl,
  entityTypeFromUrl,
  selectedEntityIriFromUrl,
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
  const entityType = isOntologyEntityType(entityTypeFromUrl)
    ? entityTypeFromUrl
    : DEFAULT_ENTITY_TYPE;

  const {
    tags,
    loading: tagsLoading,
    error: tagsError,
    reload: reloadTags,
  } = useGithubTags({ api, kind: "ontology", branch: activeBranch });

  const versionOptions = useMemo(
    () =>
      tags.map((tag) => ({
        value: tag.name,
        label: tag.name,
      })),
    [tags]
  );
  const selectedVersion = versionFromUrl || tags[0]?.name || "";
  const latestOntologyVersion = normalizeTagVersion(tags[0]?.name || "");

  const [viewerResponse, setViewerResponse] = useState<OntologyViewerResponse | null>(null);
  const [viewerLoading, setViewerLoading] = useState(false);
  const [viewerError, setViewerError] = useState<string | null>(null);
  const [ontologyImportOpen, setOntologyImportOpen] = useState(false);
  const [versionBumpDialogOpen, setVersionBumpDialogOpen] = useState(false);
  const [ttlContent, setTtlContent] = useState("");
  const [ttlFile, setTtlFile] = useState<File | null>(null);

  useEffect(() => {
    void reloadTags();
  }, [reloadTags]);

  useEffect(() => {
    if (!versionFromUrl && tags[0]?.name) {
      onViewerParamsChange({ ontology_viewer_version: tags[0].name });
    }
  }, [onViewerParamsChange, tags, versionFromUrl]);

  useEffect(() => {
    if (!selectedVersion) {
      setViewerResponse(null);
      return;
    }

    const requestSeq = ++requestSeqRef.current;
    const cacheKey = `${activeBranch}:${selectedVersion}`;
    const cachedResponse = VIEWER_RESPONSE_CACHE.get(cacheKey);
    if (cachedResponse?.model) {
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
        if (!response.success || !response.model) {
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

  const updateDisplayMode = useCallback(
    (mode: OntologyDisplayMode) => {
      onViewerParamsChange({ ontology_display: mode });
    },
    [onViewerParamsChange]
  );

  const updateEntityType = useCallback(
    (nextEntityType: OntologyEntityType) => {
      onViewerParamsChange({
        ontology_entity_type: nextEntityType,
        ontology_entity_iri: null,
      });
    },
    [onViewerParamsChange]
  );

  const updateSelectedEntity = useCallback(
    (iri: string, nextEntityType?: OntologyEntityType) => {
      onViewerParamsChange({
        ...(nextEntityType ? { ontology_entity_type: nextEntityType } : {}),
        ontology_entity_iri: iri,
      });
    },
    [onViewerParamsChange]
  );

  const clearImportedFile = () => {
    setTtlFile(null);
    setTtlContent("");
  };

  const handleFileRead = (file: File) => {
    setTtlFile(file);
    const reader = new FileReader();
    reader.onload = (event) => {
      setTtlContent((event.target?.result as string) || "");
    };
    reader.readAsText(file);
  };

  const handleOntologyVersionSubmit = async (
    versionType: "major" | "minor" | "patch",
    commitMessage: string
  ): Promise<boolean> => {
    if (!ttlFile) {
      throw new Error(t("ontologyViewer.errors.noFileSelected"));
    }

    if (!ttlContent.trim()) {
      throw new Error(t("ontologyViewer.errors.ttlEmpty"));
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
          ttl_content: ttlContent,
          ontology_identity: ontologyVersionIdentity(activeBranch, nextVersion),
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
      <div className="flex flex-wrap items-end justify-between gap-3 px-4 sm:px-0">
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
            disabled={tagsLoading || versionOptions.length === 0}
            loadingText={tagsLoading ? t("ontologyViewer.loadingVersions") : undefined}
            errorText={tagsError ? t("ontologyViewer.errorLoading", { error: tagsError }) : null}
          />
        </div>
        <AppButton
          type="button"
          variant="primary"
          size="sm"
          onClick={() => setOntologyImportOpen(true)}
        >
          {t("ontologyViewer.import")}
        </AppButton>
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

      {!viewerLoading && viewerResponse?.model ? (
        <OntologyViewer
          model={viewerResponse.model}
          rawTtl={viewerResponse.raw_ttl || ""}
          rawEditable={false}
          displayMode={displayMode}
          entityType={entityType}
          selectedEntityIri={selectedEntityIriFromUrl}
          storageScope={`ontologyViewer:${activeBranch}:${normalizeTagVersion(selectedVersion)}`}
          onDisplayModeChange={updateDisplayMode}
          onEntityTypeChange={updateEntityType}
          onSelectEntity={updateSelectedEntity}
          t={t}
        />
      ) : null}

      <OntologyImportDialog
        isOpen={ontologyImportOpen}
        ttlFile={ttlFile}
        ttlContent={ttlContent}
        canPushToGithub={Boolean(ttlFile && ttlContent.trim())}
        onClose={() => {
          setOntologyImportOpen(false);
          clearImportedFile();
        }}
        onFileInputChange={(event) => {
          const file = event.target.files?.[0];
          if (file) {
            handleFileRead(file);
          }
        }}
        onDragOver={(event) => {
          event.preventDefault();
          event.stopPropagation();
        }}
        onDrop={(event) => {
          event.preventDefault();
          event.stopPropagation();
          const file = event.dataTransfer.files?.[0];
          if (file && file.name.endsWith(".ttl")) {
            handleFileRead(file);
          }
        }}
        onRemoveFile={clearImportedFile}
        onPushToGithub={() => setVersionBumpDialogOpen(true)}
        t={t}
      />

      <VersionBumpDialog
        isOpen={versionBumpDialogOpen}
        onClose={() => setVersionBumpDialogOpen(false)}
        onSubmit={handleOntologyVersionSubmit}
        currentVersion={latestOntologyVersion || "0.0.0"}
      />
    </div>
  );
}
