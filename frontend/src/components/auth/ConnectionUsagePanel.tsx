import React, { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import {
  ConnectionUsagePolicy, ConnectionUsageSummary, PersonalConnection, createConnectionApi,
} from "../../connections/api";
import AppButton from "../ui/AppButton";
import { FORM_CONTROL_CLASS, FORM_LABEL_WITH_SPACING_CLASS } from "../ui/formStyles";

interface Props {
  ownerId: string;
  connection: PersonalConnection;
  api: ReturnType<typeof createConnectionApi>;
}
type Draft = Record<keyof ConnectionUsagePolicy, string>;
const emptyDraft: Draft = { max_calls: "", max_estimated_tokens: "", max_output_tokens: "" };
const policyFields: (keyof ConnectionUsagePolicy)[] = [
  "max_calls", "max_estimated_tokens", "max_output_tokens",
];
const draftFrom = (policy: ConnectionUsagePolicy | null): Draft => policy ? {
  max_calls: String(policy.max_calls),
  max_estimated_tokens: String(policy.max_estimated_tokens),
  max_output_tokens: policy.max_output_tokens === null ? "" : String(policy.max_output_tokens),
} : emptyDraft;
const validNumber = (value: string) => /^\d+$/.test(value) &&
  Number.isSafeInteger(Number(value)) && Number(value) >= 1;

export default function ConnectionUsagePanel({ ownerId, connection, api }: Props) {
  const { t } = useTranslation();
  const epoch = useRef(0);
  const [summary, setSummary] = useState<ConnectionUsageSummary | null>(null);
  const [draft, setDraft] = useState<Draft>(emptyDraft);
  const [loading, setLoading] = useState(false);
  const [editing, setEditing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    epoch.current += 1;
    setSummary(null); setDraft(emptyDraft); setEditing(false); setLoading(false); setError(null);
    return () => { epoch.current += 1; };
  }, [ownerId, connection.id]);

  const read = async () => {
    const current = epoch.current;
    setLoading(true); setError(null);
    try {
      const result = await api.usage(connection.id);
      if (epoch.current !== current) return;
      setSummary(result);
      setDraft(draftFrom(result.policy));
      setEditing(false);
    } catch {
      if (epoch.current === current) setError(t("profile.connectionUsageLoadFailed"));
    } finally { if (epoch.current === current) setLoading(false); }
  };
  const valid = validNumber(draft.max_calls) && validNumber(draft.max_estimated_tokens) &&
    (draft.max_output_tokens === "" || validNumber(draft.max_output_tokens));
  const save = async () => {
    if (!summary || !valid) return;
    const current = epoch.current;
    setLoading(true); setError(null);
    try {
      const result = await api.setUsagePolicy(connection.id, {
        expected_version: summary.policy_version,
        max_calls: Number(draft.max_calls),
        max_estimated_tokens: Number(draft.max_estimated_tokens),
        max_output_tokens: draft.max_output_tokens === "" ? null : Number(draft.max_output_tokens),
      });
      if (epoch.current !== current) return;
      setSummary(result); setDraft(draftFrom(result.policy)); setEditing(false);
    } catch {
      if (epoch.current !== current) return;
      setError(t("profile.connectionUsageSaveFailed"));
      try {
        const currentSummary = await api.usage(connection.id);
        if (epoch.current === current) setSummary(currentSummary);
      } catch { /* Keep the current draft available for a later retry. */ }
    } finally { if (epoch.current === current) setLoading(false); }
  };
  const reported = (value: number | null) => value === null ? t("profile.connectionUsageUnknown") : String(value);

  return <div className="mt-3 border-t pt-3" style={{ borderColor: "var(--app-border)" }}>
    <AppButton size="sm" onClick={() => void read()} disabled={loading}>
      {summary ? t("profile.connectionUsageRefresh") : t("profile.connectionUsageCheck")}</AppButton>
    {error && <p role="alert" className="threads-error">{error}</p>}
    {summary && <div className="mt-3 space-y-2 text-sm">
      <p className="app-text-muted">{t("profile.connectionUsageSource")}
        {summary.observed_at ? ` · ${t("profile.connectionUsageObserved", { time: new Date(summary.observed_at).toLocaleString() })}` : ""}</p>
      <dl className="grid grid-cols-2 gap-x-3 gap-y-1">
        <dt>{t("profile.connectionUsageCalls")}</dt><dd>{summary.reserved_calls}</dd>
        <dt>{t("profile.connectionUsageCompleted")}</dt><dd>{summary.completed_calls}</dd>
        <dt>{t("profile.connectionUsagePending")}</dt><dd>{summary.pending_calls}</dd>
        <dt>{t("profile.connectionUsageUnknownCalls")}</dt><dd>{summary.unknown_calls}</dd>
        <dt>{t("profile.connectionUsageGuardTokens")}</dt><dd>{summary.guard_tokens}</dd>
        <dt>{t("profile.connectionUsageInput", { count: summary.reported_input_calls })}</dt><dd>{reported(summary.reported_input_tokens)}</dd>
        <dt>{t("profile.connectionUsageOutput", { count: summary.reported_output_calls })}</dt><dd>{reported(summary.reported_output_tokens)}</dd>
        <dt>{t("profile.connectionUsageCached", { count: summary.reported_cached_input_calls })}</dt><dd>{reported(summary.reported_cached_input_tokens)}</dd>
        <dt>{t("profile.connectionUsageQuota")}</dt><dd>{t("profile.connectionUsageUnknown")}</dd>
        <dt>{t("profile.connectionUsageCost")}</dt><dd>{t("profile.connectionUsageUnknown")}</dd>
      </dl>
      <p>{summary.policy ? t(summary.policy.max_output_tokens === null
        ? "profile.connectionUsageProviderManagedPolicy" : "profile.connectionUsagePolicySet", {
        max_calls: summary.policy.max_calls,
        max_estimated_tokens: summary.policy.max_estimated_tokens,
        max_output_tokens: summary.policy.max_output_tokens,
      }) : t("profile.connectionUsageNoPolicy")}</p>
      <p className="app-text-muted">{t("profile.connectionUsageGuardHelp")}</p>
      {connection.status === "active" && (editing ? <div className="space-y-2">
        {policyFields.map(name => <div key={name}>
          <label htmlFor={`usage-${connection.id}-${name}`} className={FORM_LABEL_WITH_SPACING_CLASS}>
            {t(`profile.connectionUsageField.${name}`)}</label>
          <input id={`usage-${connection.id}-${name}`} className={FORM_CONTROL_CLASS} type="number"
            min="1" step="1" value={draft[name]} disabled={loading}
            aria-describedby={name === "max_output_tokens" ? `usage-${connection.id}-output-help` : undefined}
            onChange={event => setDraft(previous => ({ ...previous, [name]: event.target.value }))} />
          {name === "max_output_tokens" && <p id={`usage-${connection.id}-output-help`} className="app-text-muted">{t("profile.connectionUsageProviderManagedHint")}</p>}
        </div>)}
        <div className="flex gap-2">
          <AppButton size="sm" variant="primary" disabled={loading || !valid} onClick={() => void save()}>
            {t("profile.connectionUsageSave")}</AppButton>
          <AppButton size="sm" disabled={loading} onClick={() => { setDraft(draftFrom(summary.policy)); setEditing(false); }}>
            {t("profile.connectionUsageCancel")}</AppButton>
        </div>
      </div> : <AppButton size="sm" onClick={() => setEditing(true)} disabled={loading}>
        {t("profile.connectionUsageEdit")}</AppButton>)}
    </div>}
  </div>;
}
