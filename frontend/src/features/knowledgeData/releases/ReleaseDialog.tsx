import { useCallback, useReducer, useState } from "react";
import { useTranslation } from "react-i18next";
import type { ContentVersion } from "../../../api/content/workflowsApi";
import { listDatasets } from "../../../api/knowledgeData/knowledgeDataApi";
import type { Dataset } from "../../../api/knowledgeData/knowledgeDataDecoders";
import { createRelease, getResearchSpaceProject, publishToResearchSpace } from "../../../api/knowledgeData/releasesApi";
import type { ReleaseSummary, ResearchSpaceProject } from "../../../api/knowledgeData/releaseDecoders";
import ErrorNotice from "../../../errors/ErrorNotice";
import { toUiError } from "../../../errors/uiError";
import { useLoad } from "../../../shared/loading/useLoad";
import { listModelVersions } from "../../ontology/modelVersions";
import AppButton from "../../../ui/buttons/AppButton";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import StepList from "../../../ui/navigation/StepList";
import ModalShell from "../../../ui/overlays/ModalShell";
import { includedMembers, loadAcceptedChoices, type AcceptedChoice } from "../datasets/acceptedResults";
import MemberProblems from "../datasets/MemberProblems";
import RefusedReleaseChecks from "../datasets/RefusedReleaseChecks";
import ReleaseOutcome from "./ReleaseOutcome";
import { MetadataStep, WhatStep, WhereStep } from "./ReleaseSteps";
import {
  INITIAL_RELEASE_DIALOG,
  RELEASE_STEPS,
  firstIncompleteStep,
  releaseDialogTransition,
  stepComplete,
  type ReleaseDraft,
} from "./releaseDialogMachine";

interface ReleaseContext {
  readonly versions: readonly ContentVersion[];
  readonly choices: readonly AcceptedChoice[];
  /** The release series a new release continues: the dataset changed most recently. */
  readonly series: Dataset | null;
  readonly researchSpace: ResearchSpaceProject;
}

async function loadContext(projectId: string, signal: AbortSignal): Promise<ReleaseContext> {
  const [versions, choices, datasets, researchSpace] = await Promise.all([
    listModelVersions(projectId, signal),
    loadAcceptedChoices(projectId, signal),
    listDatasets(projectId, signal),
    getResearchSpaceProject(projectId, signal),
  ]);
  return { versions, choices, series: datasets[0] ?? null, researchSpace };
}

/**
 * "Release…" on the Ontology page (K-12, F2): what (the data model version and the
 * accepted results), metadata (from the last release), where (ResearchSpace). The first
 * release creates the project's dataset.
 */
export default function ReleaseDialog({ projectId, onClose, onReleased }: { projectId: string; onClose: () => void; onReleased: () => void }) {
  const { t } = useTranslation();
  const load = useCallback((signal: AbortSignal) => loadContext(projectId, signal), [projectId]);
  const context = useLoad(load);
  return context.state.status === "loaded" ? (
    <LoadedReleaseDialog projectId={projectId} context={context.state.value} onClose={onClose} onReleased={onReleased} />
  ) : (
    <ModalShell title={t("data.release.title")} onClose={onClose} size="4xl">
      <LoadStatus state={context.state} loadingLabel={t("common.loading")} onRetry={context.reload} />
    </ModalShell>
  );
}

function LoadedReleaseDialog({
  projectId,
  context,
  onClose,
  onReleased,
}: {
  projectId: string;
  context: ReleaseContext;
  onClose: () => void;
  onReleased: () => void;
}) {
  const { t } = useTranslation();
  const [state, dispatch] = useReducer(releaseDialogTransition, INITIAL_RELEASE_DIALOG);
  const last = context.series?.metadata;
  const [draft, setDraft] = useState<ReleaseDraft>({
    modelVersion: context.versions[0]?.commit ?? null,
    overrides: new Map(),
    title: last?.title ?? "",
    licence: last?.licence ?? "CC-BY-4.0",
    description: last?.description ?? "",
    toResearchSpace: true,
  });
  const change = (update: Partial<ReleaseDraft>) => { setDraft((previous) => ({ ...previous, ...update })); };
  const members = includedMembers(context.choices, draft.overrides);
  const canPublish = context.researchSpace.available && context.researchSpace.publishes;
  const publishes = canPublish && draft.toResearchSpace;

  const release = async () => {
    dispatch({ type: "submit" });
    let made: ReleaseSummary;
    try {
      made = await createRelease(projectId, {
        metadata: { title: draft.title.trim(), licence: draft.licence.trim(), description: draft.description.trim(), keywords: last?.keywords ?? [] },
        members,
        modelVersion: draft.modelVersion,
        expectedLatestVersion: context.series?.latestVersion ?? 0,
      });
    } catch (caught) {
      dispatch({ type: "refused", error: toUiError(caught) });
      return;
    }
    dispatch({ type: "released", release: made, publish: publishes });
    onReleased();
    if (!publishes) return;
    try {
      dispatch({ type: "published", publication: await publishToResearchSpace(made.datasetId, made.version.number) });
    } catch (caught) {
      dispatch({ type: "publishFailed", error: toUiError(caught) });
    }
    onReleased();
  };

  if (state.status !== "editing") {
    return (
      <ModalShell title={t("data.release.title")} onClose={onClose} closeDisabled={state.status !== "done"} size="4xl">
        <ReleaseOutcome state={state} />
      </ModalShell>
    );
  }
  const index = RELEASE_STEPS.indexOf(state.step);
  const next = RELEASE_STEPS[index + 1];
  const previous = RELEASE_STEPS[index - 1];
  const blocked = firstIncompleteStep(draft, members);
  const footer = (
    <div className="flex items-center justify-end gap-2">
      {previous !== undefined ? <AppButton variant="secondary" size="sm" onClick={() => { dispatch({ type: "go", step: previous }); }}>{t("data.release.back")}</AppButton> : null}
      {next !== undefined ? (
        <AppButton variant="primary" size="sm" disabled={!stepComplete(state.step, draft, members)} onClick={() => { dispatch({ type: "go", step: next }); }}>
          {t("data.release.next")}
        </AppButton>
      ) : (
        <AppButton variant="primary" size="sm" disabled={blocked !== null} onClick={() => { void release(); }}>
          {t("data.release.release", { count: members.length })}
        </AppButton>
      )}
    </div>
  );
  return (
    <ModalShell title={t("data.release.title")} subtitle={t("data.release.subtitle")} onClose={onClose} size="4xl" footer={footer}>
      <div className="space-y-4">
        <StepList
          label={t("data.release.steps")}
          current={state.step}
          steps={RELEASE_STEPS.map((step) => ({ key: step, label: t(`data.release.stepNames.${step}`), complete: stepComplete(step, draft, members) }))}
          onSelect={(step) => { dispatch({ type: "go", step }); }}
        />
        {state.error !== null ? (
          <div className="space-y-2">
            <ErrorNotice error={state.error} compact={true} />
            <MemberProblems error={state.error} />
            <RefusedReleaseChecks error={state.error} />
          </div>
        ) : null}
        {state.step === "what" ? <WhatStep draft={draft} onChange={change} versions={context.versions} choices={context.choices} /> : null}
        {state.step === "metadata" ? <MetadataStep draft={draft} onChange={change} firstRelease={context.series === null} /> : null}
        {state.step === "where" ? <WhereStep draft={draft} onChange={change} available={context.researchSpace.available} canPublish={canPublish} /> : null}
      </div>
    </ModalShell>
  );
}
