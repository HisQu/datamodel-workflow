import { useCallback, useMemo, useState } from "react";
import { createPortal } from "react-dom";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router";
import type { CollectionVersionSummary } from "../../../api/content/contentDecoders";
import { listCorpusVersions } from "../../../api/content/corporaApi";
import { listWorkflows } from "../../../api/content/workflowsApi";
import { forkThread, newClientKey, readForkPoint, type ForkChoice } from "../../../api/threads/threadsApi";
import { appPaths } from "../../../shared/routing/appPaths";
import ErrorNotice from "../../../errors/ErrorNotice";
import LoadingIndicator from "../../../ui/feedback/LoadingIndicator";
import { useLoad } from "../../../shared/loading/useLoad";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import ModalShell from "../../../ui/overlays/ModalShell";
import { FORM_CONTROL_CLASS, FORM_HELP_TEXT_CLASS, FORM_LABEL_WITH_SPACING_CLASS, FORM_SELECT_CLASS } from "../../../ui/styles/formStyles";
import { notifyThreadListChanged } from "../data/threadListEvents";
import { versionLabel } from "../data/versionLabels";
import ForkPreviewList from "./ForkPreviewList";
import { boundCorpusId, changesVersions, forkOntoNewest, otherCorpusVersion, type ForkVersions } from "./forkVersions";

interface ForkDialogProps {
  threadId: string;
  threadTitle: string;
  projectId: string;
  atEntry: number;
  onClose: () => void;
}

/**
 * Fork at an entry (FR-THREAD-2, T-10): a new Thread with the history up to there, hosted by
 * the user and saved until they attach a connector. Nothing runs at a fork. The fork may run
 * on the newest model and Workflow versions, to try a merged change of the process on the
 * same history, and on another version of its corpus, to run it on newer data (D6); the
 * original stays as it was.
 */
export default function ForkDialog({ threadId, threadTitle, projectId, atEntry, onClose }: ForkDialogProps) {
  const { t } = useTranslation();
  // What a fork at this entry inherits, not the Thread's latest bindings (RF-04).
  const loadPoint = useCallback((signal: AbortSignal) => readForkPoint(threadId, atEntry, signal), [threadId, atEntry]);
  const { state: point, reload } = useLoad(loadPoint);
  return createPortal(
    <ModalShell title={t("threads.fork.title", { entry: atEntry })} onClose={onClose} size="lg">
      {point.status === "loading" ? <LoadingIndicator label={t("threads.fork.loadingPoint")} /> : null}
      {point.status === "failed" ? <ErrorNotice error={point.error} onRetry={reload} /> : null}
      {point.status === "loaded" ? (
        <ForkForm threadId={threadId} threadTitle={threadTitle} projectId={projectId} atEntry={atEntry} current={point.value} onClose={onClose} />
      ) : null}
    </ModalShell>,
    document.body,
  );
}

interface ForkFormProps extends ForkDialogProps {
  /** The bindings and Workflow at the fork point. */
  current: ForkVersions;
}

function ForkForm({ threadId, threadTitle, projectId, current, atEntry, onClose }: ForkFormProps) {
  const { t, i18n } = useTranslation();
  const navigate = useNavigate();
  const suggested = t("threads.fork.defaultTitle", { title: threadTitle, entry: atEntry });
  const [title, setTitle] = useState("");
  const [onNewest, setOnNewest] = useState(false);
  const [clientRequestId] = useState(newClientKey);
  const { state, submit } = useSubmission();
  const loadLatest = useCallback((signal: AbortSignal) => listWorkflows(projectId, null, signal), [projectId]);
  const { state: latest } = useLoad(loadLatest);
  const newest = useMemo(() => (latest.status === "loaded" ? forkOntoNewest(current, latest.value) : null), [latest, current]);
  const newerExists = newest !== null && changesVersions(current, newest);
  const corpusId = boundCorpusId(current);
  const loadCorpusVersions = useCallback(
    (signal: AbortSignal): Promise<readonly CollectionVersionSummary[]> => (corpusId === null ? Promise.resolve([]) : listCorpusVersions(corpusId, signal)),
    [corpusId],
  );
  const { state: corpusVersions } = useLoad(loadCorpusVersions);
  const ownCorpusVersion = current.bindings.corpus_version;
  const [corpusVersion, setCorpusVersion] = useState(ownCorpusVersion);
  const corpusVersionLabel = (version: CollectionVersionSummary, index: number) =>
    versionLabel(
      version,
      [...(index === 0 ? [t("threads.start.newest")] : []), ...(version.reference === ownCorpusVersion ? [t("threads.fork.atThisEntry")] : [])],
      i18n.resolvedLanguage,
    );
  const ownCorpusVersionListed = corpusVersions.status !== "loaded" || ownCorpusVersion === null || corpusVersions.value.some((version) => version.reference === ownCorpusVersion);
  // One request for the preview and the fork, so what is shown is what is made (D37).
  const choice = useMemo((): ForkChoice => {
    const onto = onNewest && newest !== null ? newest : undefined;
    const onCorpus = otherCorpusVersion(current, corpusVersion);
    return { atEntry, ...(onto === undefined ? {} : { onto }), ...(onCorpus === undefined ? {} : { corpusVersion: onCorpus }) };
  }, [atEntry, onNewest, newest, current, corpusVersion]);

  const fork = () => {
    submit(async () => {
      const created = await forkThread(threadId, { ...choice, title: title.trim() === "" ? suggested : title.trim(), clientRequestId });
      notifyThreadListChanged();
      onClose();
      void navigate(appPaths.thread(created.threadId));
    });
  };

  return (
    <div className="space-y-4">
      <p className={FORM_HELP_TEXT_CLASS}>{t("threads.fork.explanation")}</p>
      <label className="block text-sm">
        <span className={FORM_LABEL_WITH_SPACING_CLASS}>{t("threads.start.threadTitle")}</span>
        <input className={FORM_CONTROL_CLASS} value={title} placeholder={suggested} maxLength={200} onChange={(event) => { setTitle(event.target.value); }} />
      </label>
      {newerExists ? (
        <label className="flex items-start gap-2 text-sm">
          <input type="checkbox" className="mt-1" checked={onNewest} onChange={(event) => { setOnNewest(event.target.checked); }} />
          <span>
            <span className="block">{t("threads.fork.onNewest")}</span>
            <span className={FORM_HELP_TEXT_CLASS}>
              {t("threads.fork.onNewestDetail")}
            </span>
          </span>
        </label>
      ) : null}
      {corpusVersions.status === "loaded" && corpusVersions.value.length > 1 ? (
        <label className="block text-sm">
          <span className={FORM_LABEL_WITH_SPACING_CLASS}>{t("threads.fork.corpusVersion")}</span>
          <select className={FORM_SELECT_CLASS} value={corpusVersion ?? ""} onChange={(event) => { setCorpusVersion(event.target.value); }}>
            {corpusVersions.value.map((version, index) => (
              <option key={version.reference} value={version.reference}>
                {corpusVersionLabel(version, index)}
              </option>
            ))}
            {ownCorpusVersionListed ? null : <option value={ownCorpusVersion}>{t("threads.fork.atThisEntry")}</option>}
          </select>
          <span className={FORM_HELP_TEXT_CLASS}>{t("threads.fork.corpusVersionDetail")}</span>
        </label>
      ) : null}
      <ForkPreviewList threadId={threadId} projectId={projectId} choice={choice} />
      {latest.status === "failed" ? <ErrorNotice error={latest.error} compact={true} /> : null}
      {corpusVersions.status === "failed" ? <ErrorNotice error={corpusVersions.error} compact={true} /> : null}
      {state.status === "failed" ? <ErrorNotice error={state.error} /> : null}
      <div className="flex justify-end gap-2">
        <AppButton variant="secondary" size="sm" onClick={onClose} disabled={state.status === "submitting"}>{t("common.cancel")}</AppButton>
        <AppButton variant="primary" size="sm" onClick={fork} disabled={state.status === "submitting"}>{t("threads.fork.submit")}</AppButton>
      </div>
    </div>
  );
}
