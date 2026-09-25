import React, { useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { FetchJSON } from "../../api/client";
import { createRunnerApi, PersonalRunner, RunnerPairing } from "../../connections/runnerApi";
import AppButton from "../ui/AppButton";
import StatusMessage from "../ui/StatusMessage";

interface Props { fetchJSON: FetchJSON; ownerId: string }

export default function LocalRunnerPanel({ fetchJSON, ownerId }: Props) {
  const { t } = useTranslation();
  const tRef = useRef(t);
  tRef.current = t;
  const api = useMemo(() => createRunnerApi(fetchJSON), [fetchJSON]);
  const ownerEpoch = useRef(0);
  const requestSerial = useRef(0);
  const [items, setItems] = useState<PersonalRunner[]>([]);
  const [nextCursor, setNextCursor] = useState<string | null>(null);
  const [pairing, setPairing] = useState<RunnerPairing | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const epoch = ++ownerEpoch.current;
    const serial = ++requestSerial.current;
    setItems([]); setNextCursor(null); setPairing(null); setError(null); setBusy(null); setLoading(true);
    void api.list().then(response => {
      if (ownerEpoch.current === epoch && requestSerial.current === serial) {
        setItems(response.items); setNextCursor(response.next_cursor ?? null);
      }
    }).catch(() => {
      if (ownerEpoch.current === epoch) setError(tRef.current("profile.runnerLoadFailed"));
    }).finally(() => {
      if (ownerEpoch.current === epoch && requestSerial.current === serial) setLoading(false);
    });
    return () => { ownerEpoch.current += 1; };
  }, [api, ownerId]);

  const refresh = async (epoch: number) => {
    const serial = ++requestSerial.current;
    const response = await api.list();
    if (ownerEpoch.current === epoch && requestSerial.current === serial) {
      setItems(response.items); setNextCursor(response.next_cursor ?? null);
    }
  };
  const loadMore = async () => {
    if (!nextCursor) return;
    const epoch = ownerEpoch.current;
    const serial = ++requestSerial.current;
    setBusy("more"); setError(null);
    try {
      const response = await api.list(nextCursor);
      if (ownerEpoch.current === epoch && requestSerial.current === serial) {
        setItems(previous => [...previous, ...response.items]);
        setNextCursor(response.next_cursor ?? null);
      }
    } catch {
      if (ownerEpoch.current === epoch) setError(t("profile.runnerLoadFailed"));
    } finally { if (ownerEpoch.current === epoch) setBusy(null); }
  };
  const refreshStatus = async () => {
    const epoch = ownerEpoch.current;
    setBusy("refresh"); setError(null);
    try { await refresh(epoch); }
    catch { if (ownerEpoch.current === epoch) setError(t("profile.runnerLoadFailed")); }
    finally { if (ownerEpoch.current === epoch) setBusy(null); }
  };
  const pair = async () => {
    const epoch = ownerEpoch.current;
    setBusy("pair"); setPairing(null); setError(null);
    try {
      const result = await api.pair();
      if (ownerEpoch.current === epoch) setPairing(result);
    } catch {
      if (ownerEpoch.current === epoch) setError(t("profile.runnerPairFailed"));
    } finally { if (ownerEpoch.current === epoch) setBusy(null); }
  };
  const revoke = async (id: string) => {
    const epoch = ownerEpoch.current;
    setBusy(id); setError(null);
    try {
      await api.revoke(id);
      if (ownerEpoch.current !== epoch) return;
      await refresh(epoch);
    } catch {
      if (ownerEpoch.current === epoch) setError(t("profile.runnerRevokeFailed"));
    } finally { if (ownerEpoch.current === epoch) setBusy(null); }
  };
  const localAvailable = items.some(item => item.status === "active" && item.online && item.ready);

  return <section className="mt-6 border-t pt-5" style={{ borderColor: "var(--app-border)" }} aria-label={t("profile.runnerTitle")}>
    <h2 className="app-title text-base font-semibold">{t("profile.runnerTitle")}</h2>
    <p className="app-text-muted mt-1 text-sm">{t("profile.runnerHint")}</p>
    <StatusMessage tone={localAvailable ? "success" : "info"} className="mt-3">
      {t(localAvailable ? "profile.runnerAvailable" : "profile.runnerUnavailable")}</StatusMessage>
    <ol className="mt-3 list-decimal space-y-1 pl-5 text-sm">
      <li>{t("profile.runnerInstallStep")}</li>
      <li>{t("profile.runnerPairStep")}</li>
      <li>{t("profile.runnerSignInStep")}</li>
      <li>{t("profile.runnerCheckStep")}</li>
    </ol>
    {error && <p role="alert" className="threads-error">{error}</p>}
    <div className="mt-3 flex flex-wrap gap-2">
      <AppButton size="sm" onClick={() => void pair()} disabled={Boolean(busy)}>{t("profile.runnerPair")}</AppButton>
      <AppButton size="sm" onClick={() => void refreshStatus()} disabled={Boolean(busy) || loading}>
        {t("profile.runnerRefreshStatus")}</AppButton>
    </div>
    {pairing && <StatusMessage tone="info" className="mt-3">
      <p>{t("profile.runnerPairCode")}: <strong className="select-all font-mono">{pairing.code}</strong></p>
      <p>{t("profile.runnerPairExpiry", { time: new Date(pairing.expires_at).toLocaleString() })}</p>
      <p>{t("profile.runnerPairUse")}</p>
    </StatusMessage>}
    {loading ? <p role="status" className="mt-3">{t("profile.runnerLoading")}</p> :
      items.length ? <ul className="mt-3 space-y-3">{items.map(item => <li key={item.id} className="app-card p-3">
        <strong>{item.label}</strong> · {t(`profile.runnerStatus.${item.status}`)} · {item.online ? t("profile.runnerOnline") : t("profile.runnerOffline")}
        <p className="app-text-muted mt-1 text-sm">{item.ready ? t("profile.runnerReady") : t("profile.runnerNotReady")}</p>
        {item.last_seen_at && <p className="app-text-muted text-sm">{t("profile.runnerLastSeen", { time: new Date(item.last_seen_at).toLocaleString() })}</p>}
        {item.reported_providers.length ? <ul className="mt-2 space-y-1 text-sm">{item.reported_providers.map(provider =>
          <li key={provider.provider}>{provider.provider} · {t(`profile.runnerAuth.${provider.auth_state}`)} · {
            provider.ready ? t("profile.runnerProviderReady") : t(`profile.runnerCapability.${provider.capability_state}`)
          }</li>)}</ul> : <p className="app-text-muted mt-1 text-sm">{t("profile.runnerNoProviderStatus")}</p>}
        {item.status === "active" && <AppButton size="sm" variant="danger" className="mt-2" onClick={() => void revoke(item.id)} disabled={Boolean(busy)}>
          {t("profile.runnerRevoke")}</AppButton>}
      </li>)}</ul> : <p className="app-text-muted mt-3 text-sm">{t("profile.runnerEmpty")}</p>}
    {nextCursor && <AppButton size="sm" className="mt-2" onClick={() => void loadMore()} disabled={Boolean(busy)}>
      {t("profile.runnerLoadMore")}</AppButton>}
  </section>;
}
