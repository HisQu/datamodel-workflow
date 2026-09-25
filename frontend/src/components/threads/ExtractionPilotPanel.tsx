import { useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { ApiClient } from "../../api/client";
import { createThreadApi, threadErrorMessage } from "../../threads/api";
import { ExtractionPilot, ExtractionPilotSummary, ModelDraftRef, Thread } from "../../threads/types";
import AppButton from "../ui/AppButton";
import { FORM_SELECT_CLASS } from "../ui/formStyles";

interface Props { api: ApiClient; thread: Thread; busy: boolean }
type Registration = { pilot_id: string; expected_revision: number; candidate_sha256: string; model_draft?: ModelDraftRef };

export default function ExtractionPilotPanel({ api, thread, busy }: Props) {
  const { t } = useTranslation();
  const threadApi = useMemo(() => createThreadApi(api), [api]);
  const pending = useRef<Registration | null>(null);
  const mounted = useRef(true);
  const [plans, setPlans] = useState<ExtractionPilotSummary[]>([]);
  const [selectedId, setSelectedId] = useState("");
  const [pilot, setPilot] = useState<ExtractionPilot | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [working, setWorking] = useState(false);
  const [refresh, setRefresh] = useState(0);
  const [nextAfter, setNextAfter] = useState<string | null>(null);

  useEffect(() => { mounted.current = true; return () => { mounted.current = false; }; }, []);
  useEffect(() => {
    let current = true;
    void threadApi.extractionPilots(thread._id).then(page => {
      if (!current) return;
      setPlans(page.items);
      setNextAfter(page.next_after);
      setSelectedId(page.items[0]?.pilot_id || "");
    }).catch(cause => { if (current) setError(threadErrorMessage(cause)); });
    return () => { current = false; };
  }, [threadApi, thread._id, refresh]);
  useEffect(() => {
    let current = true;
    setPilot(null);
    if (selectedId) void threadApi.extractionPilot(thread._id, selectedId)
      .then(value => { if (current) setPilot(value); })
      .catch(cause => { if (current) setError(threadErrorMessage(cause)); });
    return () => { current = false; };
  }, [threadApi, thread._id, selectedId, refresh]);

  const loadMore = async () => {
    if (!nextAfter) return;
    setWorking(true); setError(null);
    try {
      const page = await threadApi.extractionPilots(thread._id, nextAfter);
      if (!mounted.current) return;
      setPlans(previous => [...previous, ...page.items.filter(row =>
        !previous.some(old => old.pilot_id === row.pilot_id))]);
      setNextAfter(page.next_after);
    } catch (cause) { if (mounted.current) setError(threadErrorMessage(cause)); }
    finally { if (mounted.current) setWorking(false); }
  };

  const register = async () => {
    setWorking(true); setError(null);
    try {
      if (!pending.current) {
        const candidate = await threadApi.extractionCandidate(thread.model_draft);
        if (!candidate.ready) throw new Error(t("threads.pilotCandidateUnavailable"));
        pending.current = {
          pilot_id: crypto.randomUUID().replaceAll("-", ""),
          expected_revision: thread.revision, candidate_sha256: candidate.candidate_sha256,
          ...(thread.model_draft ? { model_draft: thread.model_draft } : {}),
        };
      }
      const value = await threadApi.registerExtractionPilot(thread._id, pending.current);
      if (!mounted.current) return;
      pending.current = null;
      setPilot(value); setSelectedId(value.pilot_id);
      setRefresh(count => count + 1);
    } catch (cause) { if (mounted.current) setError(threadErrorMessage(cause)); }
    finally { if (mounted.current) setWorking(false); }
  };

  return <section className="threads-review" aria-label={t("threads.pilotTitle")}>
    <div className="threads-section-heading"><h3>{t("threads.pilotTitle")}</h3></div>
    <p className="threads-hint">{t("threads.pilotNotice")}</p>
    {thread.model_draft && <p className="threads-notice">{t("threads.extractionUsesModelDraft", {
      thread: thread.model_draft.model_thread_id, revision: thread.model_draft.draft_revision,
    })}</p>}
    <div className="threads-actions">
      <AppButton size="sm" onClick={register} disabled={busy || working || !thread.documents.length}>
        {pending.current ? t("threads.pilotRetryRegistration") : t("threads.pilotRegister")}</AppButton>
      {pending.current && error && <AppButton size="sm" onClick={() => {
        pending.current = null; setError(null);
      }} disabled={working}>{t("threads.pilotNewRegistration")}</AppButton>}
      {pilot?.pilot_id === selectedId && <AppButton size="sm" onClick={() => setRefresh(value => value + 1)} disabled={working}>
        {t("threads.pilotRefresh")}</AppButton>}
    </div>
    {plans.length > 1 && <label>{t("threads.pilotPrevious")}
      <select className={FORM_SELECT_CLASS} value={selectedId} onChange={event => setSelectedId(event.target.value)}>
        {plans.map(plan => <option key={plan.pilot_id} value={plan.pilot_id}>
          {plan.candidate_sha256.slice(0, 12)} · {new Date(plan.created_at).toLocaleString()}
        </option>)}
      </select>
    </label>}
    {nextAfter && <AppButton size="sm" onClick={loadMore} disabled={working}>{t("threads.pilotLoadMore")}</AppButton>}
    {error && <p role="alert" className="threads-error">{error}</p>}
    {pilot?.pilot_id === selectedId && <>
      <p className="threads-hint">{t("threads.pilotSummary", {
        count: pilot.total, hash: pilot.candidate_sha256.slice(0, 12),
      })}</p>
      <p className="threads-hint">{t("threads.pilotCounts", {
        reviewed: pilot.counts.reviewed ?? 0,
        failed: (pilot.counts.failed ?? 0) + (pilot.counts.technical_failed ?? 0) + (pilot.counts.identity_mismatch ?? 0),
        missing: pilot.counts.missing ?? 0, unassessed: pilot.unassessed_cq_count,
      })}</p>
      <ul>{pilot.members.map(member => <li key={`${member.source.corpus_id}:${member.source.document_id}:${member.source.revision}`}>
        {member.source.document_id} ({member.source.revision}): {t(`threads.pilotStatus.${member.status}`, { defaultValue: member.status })}
        {member.unassessed_cqs?.length ? `; ${t("threads.pilotUnassessed", { count: member.unassessed_cqs.length })}` : ""}
      </li>)}</ul>
    </>}
  </section>;
}
