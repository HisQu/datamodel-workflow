import React, { useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { FetchJSON } from "../../api/client";
import { ConnectionProvider, ConnectionTestResult, createConnectionApi, PersonalConnection } from "../../connections/api";
import AppButton from "../ui/AppButton";
import { FORM_CONTROL_CLASS, FORM_LABEL_WITH_SPACING_CLASS } from "../ui/formStyles";
import ConnectionUsagePanel from "./ConnectionUsagePanel";

interface Props { fetchJSON: FetchJSON; ownerId: string }
const providers: ConnectionProvider[] = ["openai", "google", "kisski", "anthropic"];

export default function ConnectionsPanel({ fetchJSON, ownerId }: Props) {
  const { t } = useTranslation();
  const tRef = useRef(t);
  tRef.current = t;
  const api = useMemo(() => createConnectionApi(fetchJSON), [fetchJSON]);
  const ownerEpoch = useRef(0);
  const listSerial = useRef(0);
  const [items, setItems] = useState<PersonalConnection[]>([]);
  const [nextCursor, setNextCursor] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [provider, setProvider] = useState<ConnectionProvider>("openai");
  const [label, setLabel] = useState("");
  const [apiKey, setApiKey] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [results, setResults] = useState<Record<string, ConnectionTestResult>>({});

  useEffect(() => {
    const epoch = ++ownerEpoch.current;
    const serial = ++listSerial.current;
    setItems([]); setNextCursor(null); setResults({}); setApiKey(""); setLabel(""); setProvider("openai");
    setError(null); setBusyId(null); setLoading(true);
    void api.list().then(response => {
      if (ownerEpoch.current === epoch && listSerial.current === serial) {
        setItems(response.items); setNextCursor(response.next_cursor ?? null);
      }
    }).catch(() => {
      if (ownerEpoch.current === epoch) setError(tRef.current("profile.connectionsLoadFailed"));
    }).finally(() => {
      if (ownerEpoch.current === epoch && listSerial.current === serial) setLoading(false);
    });
    return () => { ownerEpoch.current += 1; };
  }, [api, ownerId]);

  const refresh = async (epoch: number) => {
    const serial = ++listSerial.current;
    const response = await api.list();
    if (ownerEpoch.current === epoch && listSerial.current === serial) {
      setItems(response.items); setNextCursor(response.next_cursor ?? null);
    }
  };
  const loadMore = async () => {
    if (!nextCursor) return;
    const epoch = ownerEpoch.current;
    const serial = ++listSerial.current;
    setBusyId("more"); setError(null);
    try {
      const response = await api.list(nextCursor);
      if (ownerEpoch.current === epoch && listSerial.current === serial) {
        setItems(previous => [...previous, ...response.items]);
        setNextCursor(response.next_cursor ?? null);
      }
    } catch {
      if (ownerEpoch.current === epoch) setError(t("profile.connectionsLoadFailed"));
    } finally { if (ownerEpoch.current === epoch) setBusyId(null); }
  };
  const create = async () => {
    const key = apiKey;
    const name = label.trim();
    if (!key || !name) return;
    const epoch = ownerEpoch.current;
    setApiKey(""); setBusyId("create"); setError(null);
    try {
      await api.create({ provider, label: name, api_key: key });
      if (ownerEpoch.current !== epoch) return;
      setLabel("");
      await refresh(epoch);
    } catch {
      if (ownerEpoch.current === epoch) setError(t("profile.connectionCreateFailed"));
    } finally { if (ownerEpoch.current === epoch) setBusyId(null); }
  };
  const test = async (id: string) => {
    const epoch = ownerEpoch.current;
    setBusyId(id); setError(null);
    try {
      const result = await api.test(id);
      if (ownerEpoch.current === epoch) setResults(previous => ({ ...previous, [id]: result }));
    } catch {
      if (ownerEpoch.current === epoch) setError(t("profile.connectionTestFailed"));
    } finally { if (ownerEpoch.current === epoch) setBusyId(null); }
  };
  const revoke = async (id: string) => {
    const epoch = ownerEpoch.current;
    setBusyId(id); setError(null);
    try {
      await api.revoke(id);
      if (ownerEpoch.current !== epoch) return;
      setResults(previous => { const next = { ...previous }; delete next[id]; return next; });
      await refresh(epoch);
    } catch {
      if (ownerEpoch.current === epoch) setError(t("profile.connectionRevokeFailed"));
    } finally { if (ownerEpoch.current === epoch) setBusyId(null); }
  };

  return <section className="mt-6 border-t pt-5" style={{ borderColor: "var(--app-border)" }} aria-label={t("profile.connectionsTitle")}>
    <h2 className="app-title text-base font-semibold">{t("profile.connectionsTitle")}</h2>
    <p className="app-text-muted mt-1 text-sm">{t("profile.connectionsHint")}</p>
    {error && <p role="alert" className="threads-error">{error}</p>}
    {loading ? <p role="status">{t("profile.connectionsLoading")}</p> :
      <ul className="mt-3 space-y-3">{items.map(item => <li key={item.id} className="app-card p-3">
        <strong>{item.label}</strong> · {item.provider} · {t(`profile.connectionStatus.${item.status}`)}
        {item.status === "active" && <div className="mt-2 flex gap-2">
          <AppButton size="sm" onClick={() => void test(item.id)} disabled={Boolean(busyId)}>{t("profile.connectionTest")}</AppButton>
          <AppButton size="sm" variant="danger" onClick={() => void revoke(item.id)} disabled={Boolean(busyId)}>
            {t("profile.connectionRevoke")}</AppButton></div>}
        {results[item.id] && <p role="status" className="app-text-muted mt-2 text-sm">
          {t(`profile.connectionDiscovery.${results[item.id].status}`, { count: results[item.id].model_count ?? undefined })}</p>}
        <ConnectionUsagePanel ownerId={ownerId} connection={item} api={api} />
      </li>)}</ul>}
    {nextCursor && <AppButton size="sm" onClick={() => void loadMore()} disabled={Boolean(busyId)}>
      {t("profile.connectionsLoadMore")}</AppButton>}
    <div className="mt-4 space-y-3">
      <div><label htmlFor="profile-connection-provider" className={FORM_LABEL_WITH_SPACING_CLASS}>{t("profile.connectionProvider")}</label>
        <select id="profile-connection-provider" className={FORM_CONTROL_CLASS} value={provider}
          onChange={event => setProvider(event.target.value as ConnectionProvider)} disabled={Boolean(busyId)}>
          {providers.map(value => <option key={value} value={value}>{value}</option>)}</select></div>
      <div><label htmlFor="profile-connection-label" className={FORM_LABEL_WITH_SPACING_CLASS}>{t("profile.connectionLabel")}</label>
        <input id="profile-connection-label" className={FORM_CONTROL_CLASS} value={label} maxLength={120}
          onChange={event => setLabel(event.target.value)} disabled={Boolean(busyId)} /></div>
      <div><label htmlFor="profile-connection-key" className={FORM_LABEL_WITH_SPACING_CLASS}>{t("profile.connectionKey")}</label>
        <input id="profile-connection-key" className={FORM_CONTROL_CLASS} type="password" autoComplete="new-password"
          spellCheck={false} value={apiKey} onChange={event => setApiKey(event.target.value)} disabled={Boolean(busyId)} /></div>
      <AppButton variant="primary" onClick={() => void create()} disabled={Boolean(busyId) || !label.trim() || !apiKey}>
        {t("profile.connectionCreate")}</AppButton>
    </div>
  </section>;
}
