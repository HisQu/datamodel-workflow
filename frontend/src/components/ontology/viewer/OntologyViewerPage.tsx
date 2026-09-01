import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { useAuth } from "../../../auth/AuthContext";
import { createApiClient } from "../../../api/client";
import { useOntologyBranch } from "../../../ontologyBranch/OntologyBranchContext";
import { withBranchQuery } from "../../../ontologyBranch/branchUrls";
import { normalizeTagVersion, useGithubTags } from "../../../hooks/useGithubTags";
import AppButton from "../../ui/AppButton";
import StatusMessage from "../../ui/StatusMessage";
import VersionSelector from "../../ui/VersionSelector";
import LoadingIndicator from "../../ui/LoadingIndicator";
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
  onClose: () => void;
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
  onClose,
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

  const [viewerResponse, setViewerResponse] = useState<OntologyViewerResponse | null>(null);
  const [viewerLoading, setViewerLoading] = useState(false);
  const [viewerError, setViewerError] = useState<string | null>(null);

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
    (iri: string) => {
      onViewerParamsChange({ ontology_entity_iri: iri });
    },
    [onViewerParamsChange]
  );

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
            placeholder={t("ontologyField.chooseVersion")}
            disabled={tagsLoading || versionOptions.length === 0}
            loadingText={tagsLoading ? t("ontologyField.loadingVersions") : undefined}
            errorText={tagsError ? t("ontologyField.errorLoading", { error: tagsError }) : null}
          />
        </div>
        <AppButton type="button" variant="secondary" size="sm" onClick={onClose}>
          {t("ontologyViewer.backToRegest")}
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
    </div>
  );
}
