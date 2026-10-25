import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { changeMemory, deleteMemory, type Memory, type MemoryAction } from "../../api/threads/memoriesApi";
import { appPaths } from "../../shared/routing/appPaths";
import ErrorNotice from "../../errors/ErrorNotice";
import { formatDateTime } from "../../shared/formatting/dateTimes";
import { useSubmission } from "../../shared/state/useSubmission";
import AppButton from "../../ui/buttons/AppButton";
import { memoryActions, passagePreview } from "./memoryActions";

/** One memory in the catalogue: title, who kept it, its note and passages, and what the reader may do. */
export default function MemoryRow({ projectId, memory, onChanged }: { projectId: string; memory: Memory; onChanged: () => void }) {
  const { t, i18n } = useTranslation();
  const { state, submit } = useSubmission();
  const busy = state.status === "submitting";
  const act = (action: MemoryAction) => {
    submit(async () => {
      await changeMemory(projectId, memory.memoryId, action);
      onChanged();
    });
  };
  const remove = () => {
    submit(async () => {
      await deleteMemory(projectId, memory.memoryId);
      onChanged();
    });
  };
  const lastUsed = memory.lastUsedAt === null ? t("memories.neverUsed") : t("memories.lastUsed", { at: formatDateTime(memory.lastUsedAt, i18n.language) });

  return (
    <li className="app-card space-y-2 p-3">
      <div className="flex flex-wrap items-baseline gap-x-2">
        <span className="app-title text-sm font-semibold">{memory.title}</span>
        <span className="app-text-muted text-xs">
          {t(`memories.scope.${memory.scope}`)} · {t(`memories.origin.${memory.origin}`)} · {lastUsed} · {t("memories.uses", { count: memory.useCount })}
        </span>
      </div>
      {memory.note === null ? null : <p className="text-sm">{memory.note}</p>}
      {memory.reason === null ? null : <p className="app-text-muted text-xs">{t("memories.reason", { reason: memory.reason })}</p>}
      <ul className="space-y-1">
        {memory.sources.map((source) => (
          <li key={`${source.entry}:${source.text}`} className="text-sm">
            <q>{passagePreview(source.text)}</q>{" "}
            <Link to={appPaths.thread(source.entry.split("#")[0] ?? "")} className="app-link text-xs underline">
              {source.threadTitle}
            </Link>
          </li>
        ))}
      </ul>
      <div className="flex flex-wrap gap-2">
        {memoryActions(memory).map((action) => (
          <AppButton key={action} size="sm" variant={action === "confirm" ? "primary" : "secondary"} disabled={busy} onClick={() => { act(action); }}>
            {t(`memories.action.${action}`)}
          </AppButton>
        ))}
        {memory.mayChange ? (
          <AppButton size="sm" variant="ghost" disabled={busy} onClick={remove}>
            {t("memories.action.delete")}
          </AppButton>
        ) : null}
      </div>
      {state.status === "failed" ? <ErrorNotice error={state.error} compact={true} /> : null}
    </li>
  );
}
