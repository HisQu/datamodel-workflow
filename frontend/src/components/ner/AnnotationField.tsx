import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { ChevronDownIcon, ChevronUpIcon } from "@heroicons/react/20/solid";
import { IAnnotationGuidelineDelta, IHeader, ISubentry } from "../../types/regestTypes";
import { WorkflowDialogState } from "../../types/workflowTypes";
import { useAuth } from "../../auth/AuthContext";
import { useTranslation } from "react-i18next";
import NERGenerationDialog from "./NerDialog";
import { apiUrl } from "../../config/api";
import { createApiClient } from "../../api/client";
import { useGithubTags } from "../../hooks/useGithubTags";
import { useOntologyBranch } from "../../ontologyBranch/OntologyBranchContext";
import { withBranchQuery } from "../../ontologyBranch/branchUrls";
import ActionBar from "../ui/ActionBar";
import AppButton from "../ui/AppButton";
import DefinitionListItem from "../ui/DefinitionListItem";
import DropdownChevron from "../ui/DropdownChevron";
import DropdownPopover from "../ui/DropdownPopover";
import EntityTable from "../ui/EntityTable";
import MarkdownRenderer from "../ui/MarkdownRenderer";
import ModalShell from "../ui/ModalShell";
import VersionSelector from "../ui/VersionSelector";
import StatusMessage from "../ui/StatusMessage";

interface AnnotationFieldProps {
  header: IHeader;
  subentries: Record<string, ISubentry>;
  annotation_guideline_delta?: IAnnotationGuidelineDelta;
  regestId?: string;
  onDataUpdate?: () => Promise<void>;
  dialogState?: WorkflowDialogState;
  nerReviewVersionFromUrl?: string;
  onDialogStateChange?: (
    nextState: WorkflowDialogState,
    payload?: { nerVersion?: string; ontologyVersion?: string }
  ) => void;
}
interface EntityWithText {
  text: string;
  entities?: Array<{ type: string; value: string }>;
}

interface AnnotationSegmentProps {
  title: string;
  data: EntityWithText;
  expanded: boolean;
  onToggle: () => void;
  moreLabel: string;
  lessLabel: string;
  typeHeader: string;
  valueHeader: string;
}

function AnnotationSegment({
  title,
  data,
  expanded,
  onToggle,
  moreLabel,
  lessLabel,
  typeHeader,
  valueHeader,
}: AnnotationSegmentProps) {
  const entities = data.entities || [];
  const hasEntities = entities.length > 0;

  return (
    <DefinitionListItem
      term={title}
      className="px-4 py-6 sm:px-0"
      termClassName="app-title"
      valueClassName="app-detail-value-muted"
    >
        <div className="flex flex-wrap items-center justify-between gap-1">
          <span>{data.text}</span>
          {hasEntities ? (
            <AppButton type="button" onClick={onToggle} variant="secondary" size="sm">
              {expanded ? (
                <>
                  {lessLabel}
                  <ChevronUpIcon className="app-text-muted h-4 w-4" />
                </>
              ) : (
                <>
                  {moreLabel}
                  <ChevronDownIcon className="app-text-muted h-4 w-4" />
                </>
              )}
            </AppButton>
          ) : null}
        </div>
      {hasEntities && expanded ? (
        <div className="mt-4">
          <EntityTable
            entities={entities}
            typeHeader={typeHeader}
            valueHeader={valueHeader}
            getRowKey={(_, index) => index}
          />
        </div>
      ) : null}
    </DefinitionListItem>
  );
}

const AnnotationField: React.FC<AnnotationFieldProps> = ({
  header,
  subentries,
  annotation_guideline_delta,
  regestId,
  onDataUpdate,
  dialogState = "none",
  nerReviewVersionFromUrl = "",
  onDialogStateChange,

}) => {
  const { t } = useTranslation();
  const { fetchJSON } = useAuth();
  const { activeBranch } = useOntologyBranch();
  const api = createApiClient(fetchJSON);

  const [headerExpanded, setHeaderExpanded] = useState(true);
  const [expandedSubentryKeys, setExpandedSubentryKeys] = useState<Set<string>>(
    new Set(Object.keys(subentries))
  );
  const [nerDialogOpenFallback, setNerDialogOpenFallback] = useState(false);
  const [guidelineDialogOpen, setGuidelineDialogOpen] = useState(false);
  const [guidelineDropdownOpen, setGuidelineDropdownOpen] = useState(false);
  const [guidelineContent, setGuidelineContent] = useState<string>("");
  const [guidelineChangelogEntry, setGuidelineChangelogEntry] = useState<string>("");
  const [selectedTag, setSelectedTag] = useState("");
  const guidelineDropdownRef = useRef<HTMLDivElement>(null);
  const loadedBranchRef = useRef("");
  const [submitting, setSubmitting] = useState(false);
  const [submitResult, setSubmitResult] = useState<{ success: boolean; message: string } | null>(null);
  const [curationRequested, setCurationRequested] = useState(false)

  const {
    tags,
    loading: tagsLoading,
    error: tagsError,
    reload: reloadTags,
  } = useGithubTags({ api, kind: "annotation", branch: activeBranch });

  const isDialogStateControlled = typeof onDialogStateChange === "function";
  const nerDialogOpen = isDialogStateControlled
    ? dialogState === "ner-generate" || dialogState === "ner-review"
    : nerDialogOpenFallback;

  const subentriesList = useMemo(() => Object.entries(subentries), [subentries]);
  const versionSelectorOptions = useMemo(
    () =>
      tags.map((tag) => ({
        value: tag.name,
        label: t("annotationField.versionLabel", {
          version: tag.name.startsWith("v") ? tag.name.substring(1) : tag.name,
        }),
      })),
    [tags, t]
  );

  useEffect(() => {
    if (loadedBranchRef.current === activeBranch) {
      return;
    }
    loadedBranchRef.current = activeBranch;
    setSelectedTag("");
    setGuidelineContent("");
    setGuidelineChangelogEntry("");
    void reloadTags();
  }, [activeBranch, reloadTags]);

  useEffect(() => {
    const currentVersion = annotation_guideline_delta?.version
      ? `v${annotation_guideline_delta.version}`
      : "";
    setSelectedTag((previous) => {
      if (previous && tags.some((tag) => tag.name === previous)) {
        return previous;
      }
      const matchingCurrent = tags.find((tag) => tag.name === currentVersion);
      return matchingCurrent?.name || tags[0]?.name || "";
    });
  }, [annotation_guideline_delta?.version, tags]);

  const fetchGuidelineContent = useCallback(
    async (tag: string) => {
      try {
        const data = await fetchJSON<{
          success?: boolean;
          content?: string;
          changelog_entry?: string;
          error?: string;
        }>(
          apiUrl(withBranchQuery(`/api/github_annotation/file/${tag}`, activeBranch))
        );
        if (data.success) {
          setGuidelineContent(data.content || "");
          setGuidelineChangelogEntry(data.changelog_entry || "");
          return;
        }
        throw new Error(data.error || t("annotationField.errors.fetchGuideline"));
      } catch (error) {
        const message =
          error instanceof Error ? error.message : t("annotationField.errors.unknown");
        setGuidelineContent(`# Error loading guideline file: ${message}`);
        setGuidelineChangelogEntry("");
      }
    },
    [activeBranch, fetchJSON, t]
  );

  useEffect(() => {
    if (!guidelineDialogOpen || !selectedTag) {
      return;
    }
    void fetchGuidelineContent(selectedTag);
  }, [fetchGuidelineContent, guidelineDialogOpen, selectedTag]);

  useEffect(() => {
    const closeDropdown = (event: MouseEvent) => {
      if (
        guidelineDropdownRef.current &&
        !guidelineDropdownRef.current.contains(event.target as Node)
      ) {
        setGuidelineDropdownOpen(false);
      }
    };
    document.addEventListener("mousedown", closeDropdown);
    return () => document.removeEventListener("mousedown", closeDropdown);
  }, []);

  const toggleSubentry = (subentryKey: string) => {
    setExpandedSubentryKeys((previous) => {
      const next = new Set(previous);
      if (next.has(subentryKey)) {
        next.delete(subentryKey);
      } else {
        next.add(subentryKey);
      }
      return next;
    });
  };

  const openGuidelineDialog = () => {
    setGuidelineDialogOpen(true);
    setGuidelineDropdownOpen(false);
    if (tags.length === 0 && !tagsLoading) {
      void reloadTags();
    }
  };

  const checkIsCurator = () => {
    //Get information from DB
    return true
  };
  
  const userIsCurator = checkIsCurator();

  const checkAnnotations = () => {
    const entities = header.entities || [];
    const hasEntities = entities.length > 0;
    return hasEntities;
  };

  const hasAnnotations = checkAnnotations();

  const checkCurationRequested = () => {
    //Check if a curation is already requested and not finished yet either
    //by checking if the regest is in INCEpTION via API-Call or getting the info from the DB
    //setCurationRequested(false)    
  };

  checkCurationRequested();

  // Almost the same function as in AnnotationReviewDialog.tsx!!!
  const onRequestCuration = async () => {
    try {
      setSubmitting(true);
      setSubmitResult(null);
      const response = await fetchJSON<{ success?: boolean; message?: string; error?: string }>(
        apiUrl("/inception/export"), {
          method: "POST",
          headers: { "Content-Type": "application/json "},
          body: JSON.stringify({
            regest_id: regestId,
            version: annotation_guideline_delta?.version,
            historical_source: "RG" //Retrieve it from branch?
          }),
        }
      );
      if (response.success) {
        setSubmitResult({
          success: true,
          message: response.message || t("annotationReview.requestCuration.success"),
        });
        setCurationRequested(true)
        return;
      }

      setSubmitResult({
        success: false,
        message: response.error || t("annotationReview.requestCuration.failed"),
      });
    } catch (requestError) {
      setSubmitResult({
        success: false,
        message: requestError instanceof Error ? requestError.message : t("annotationReview.errors.unknown"),
      });
    } finally {
      setSubmitting(false);
    }
  };

  const onCuration = async () => {
    if (!curationRequested) {
      onRequestCuration();
    }
    //open Regest in inception in new Tab
  };

  return (
    <div>
      <div className="flex items-center justify-between px-4 sm:px-0">
        <h3 className="app-title text-base font-semibold">
          {t("annotationField.title")}
          {annotation_guideline_delta?.version ? (
            <span className="app-text-muted ml-2 text-sm font-normal">
              v{annotation_guideline_delta.version}
            </span>
          ) : null}
        </h3>

        <ActionBar>
          {regestId ? (
            <AppButton
              type="button"
              onClick={() => {
                if (isDialogStateControlled) {
                  onDialogStateChange?.("ner-generate");
                } else {
                  setNerDialogOpenFallback(true);
                }
              }}
              variant="primary"
              size="sm"
            >
              {t("annotationField.generate")}
            </AppButton>
          ) : null}
    
          {regestId ? (
            <AppButton
              type="button"
              onClick={onCuration}
              disabled={!userIsCurator || !hasAnnotations}
              variant="primary"
              size="sm"
            >
              {t("annotationField.curate")}
            </AppButton>
          ) : null}

          {regestId ? (
            <AppButton
              type="button"
              onClick={onRequestCuration}
              disabled={!userIsCurator || !hasAnnotations || curationRequested || submitting}
              variant="secondary"
              size="sm"
            >
              {t("annotationReview.actions.requestCuration")}
            </AppButton>
          ) : null}
    
          <div className="app-dropdown-anchor" ref={guidelineDropdownRef}>
            <AppButton
              type="button"
              onClick={() => setGuidelineDropdownOpen((previous) => !previous)}
              variant="secondary"
              size="sm"
            >
              {t("annotationField.guidelines")}
              <DropdownChevron open={guidelineDropdownOpen} />
            </AppButton>

            <DropdownPopover open={guidelineDropdownOpen} align="right" width="md">
              <div className="app-dropdown-panel-content">
                <p className="app-dropdown-panel-title">
                  {t("annotationField.guidelineVersion", {
                    version: annotation_guideline_delta?.version
                      ? `v${annotation_guideline_delta.version}`
                      : "",
                  })}
                </p>
                <div className="app-dropdown-panel-text">
                  {annotation_guideline_delta?.changes_summary ? (
                    <p>
                      <span className="app-title text-sm font-medium">{t("annotationField.latestChanges")} </span>
                      <span>{annotation_guideline_delta.changes_summary}</span>
                    </p>
                  ) : (
                    <p className="app-help-text">{t("annotationField.notAnnotatedHint")}</p>
                  )}
                  <div className="app-dropdown-panel-actions">
                    <AppButton
                      type="button"
                      onClick={openGuidelineDialog}
                      variant="primary"
                      size="sm"
                      fullWidth={true}
                    >
                      {t("annotationField.fullView")}
                    </AppButton>
                  </div>
                </div>
              </div>
            </DropdownPopover>
          </div>
        </ActionBar>
      </div>

      {submitResult ? (
          <StatusMessage
            tone={submitResult.success ? "success" : "error"}
            title={submitResult.success ? t("annotationReview.success") : t("annotationReview.error")}
          >
            {submitResult.message}
          </StatusMessage>
        ) : null}

      <div className="app-divider-top mt-6">
        <dl className="app-divide-y">
          <AnnotationSegment
            title={t("annotationField.header")}
            data={header}
            expanded={headerExpanded}
            onToggle={() => setHeaderExpanded((previous) => !previous)}
            moreLabel={t("annotationField.more")}
            lessLabel={t("annotationField.less")}
            typeHeader={t("annotationField.entity")}
            valueHeader={t("annotationField.instance")}
          />

          {subentriesList.map(([key, subentry]) => (
            <AnnotationSegment
              key={key}
              title={t("annotationField.subentry", { key })}
              data={subentry}
              expanded={expandedSubentryKeys.has(key)}
              onToggle={() => toggleSubentry(key)}
              moreLabel={t("annotationField.more")}
              lessLabel={t("annotationField.less")}
              typeHeader={t("annotationField.entity")}
              valueHeader={t("annotationField.instance")}
            />
          ))}
        </dl>
      </div>

      {guidelineDialogOpen ? (
        <ModalShell
          title={t("annotationField.guidelineDialogTitle", {
            version: annotation_guideline_delta?.version || "",
          })}
          onClose={() => setGuidelineDialogOpen(false)}
          size="4xl"
          footer={
            <AppButton type="button" onClick={() => setGuidelineDialogOpen(false)} variant="secondary">
              {t("common.close")}
            </AppButton>
          }
        >
          <VersionSelector
            id="annotation-guideline-version"
            label={t("annotationField.selectVersion")}
            value={selectedTag}
            options={versionSelectorOptions}
            placeholder={t("annotationField.chooseVersion")}
            onChange={setSelectedTag}
            disabled={tagsLoading || tags.length === 0}
            loadingText={tagsLoading ? t("annotationField.loadingVersions") : undefined}
            errorText={
              tagsError
                ? t("annotationField.errorLoadingVersions", {
                    error: tagsError,
                  })
                : null
            }
            hintText={t("annotationField.guidelineReadOnlyHint")}
          />

          <div className="mt-4">
            <div className="app-title mb-2 text-sm font-medium">{t("common.changelog")}</div>
            {guidelineChangelogEntry ? (
              <MarkdownRenderer
                content={guidelineChangelogEntry}
                collapsibleHeadings={false}
                className="prose prose-sm w-full max-w-none break-words"
              />
            ) : (
              <p className="app-help-text">{t("common.noChangelogEntry")}</p>
            )}
          </div>

          <MarkdownRenderer
            content={guidelineContent || ""}
            collapsibleHeadings={true}
            className="prose prose-sm mt-4 w-full max-w-none break-words"
          />
        </ModalShell>
      ) : null}

      <NERGenerationDialog
        isOpen={nerDialogOpen}
        onClose={() => {
          if (isDialogStateControlled) {
            onDialogStateChange?.("none");
          } else {
            setNerDialogOpenFallback(false);
          }
        }}
        regestId={regestId || ""}
        currentGuidelineVersion={annotation_guideline_delta?.version}
        headerText={header.text}
        subentryTexts={Object.fromEntries(subentriesList.map(([key, sub]) => [key, sub.text]))}
        onDataUpdate={onDataUpdate}
        workflowState={dialogState === "ner-review" ? "ner-review" : "ner-generate"}
        reviewVersionFromUrl={nerReviewVersionFromUrl}
        onWorkflowStateChange={(state, payload) => {
          onDialogStateChange?.(state, { nerVersion: payload?.reviewVersion });
        }}
      />
    </div>
  );
};

export default AnnotationField;
