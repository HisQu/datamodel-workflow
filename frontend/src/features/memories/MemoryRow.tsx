import { useState } from "react";
import { WorkspaceLink } from "../../shell/workspace";
import { useTranslation } from "react-i18next";
import { changeMemory, deleteMemory, type Memory, type MemoryAction } from "../../api/threads/memoriesApi";
import { appPaths, placeAddress } from "../../shared/routing/appPaths";
import { parseThreadEntryRef } from "../../shared/references/threadReferences";
import ErrorNotice from "../../errors/ErrorNotice";
import { formatDateTime } from "../../shared/formatting/dateTimes";
import { useSubmission } from "../../shared/state/useSubmission";
import AppButton from "../../ui/buttons/AppButton";
import ConfirmAction from "../../ui/overlays/ConfirmAction";
import { memoryActions, passagePreview } from "./memoryActions";
import { announceDecision, notifyMemoriesChanged } from "./memoryEvents";
import MemoryWording from "./steps/MemoryWording";
import { useKeptFocus } from "./steps/useKeptFocus";

/**
 * One memory: its wording (editable where the reader may), who kept it, its passages, its own
 * Thread, and what the reader may do. In a Thread's memories and in "My memories".
 * `underReview`: its review step decides, beside it or in its own Thread; the card only shows
 * it and links to that Thread (OW-07). `settled`: Confirm is offered (the table of `ReviewMemoryStep`).
 * Deleting asks first, since nothing brings a deleted memory back (MEM-5); its links name the
 * memory's project, which the page around it may not be in.
 */
export default function MemoryRow({
  projectId,
  memory,
  settled,
  onChanged,
  underReview = false,
}: {
  projectId: string;
  memory: Memory;
  settled: boolean;
  onChanged: () => void;
  underReview?: boolean;
}) {
  const { t, i18n } = useTranslation();
  const { state, submit } = useSubmission();
  const [askingDelete, setAskingDelete] = useState(false);
  const [deleted, setDeleted] = useState(false);
  const keptFocus = useKeptFocus<HTMLLIElement>();
  const busy = state.status === "submitting";
  const actions = memoryActions(memory);
  const act = (action: MemoryAction) => {
    submit(async () => {
      await announceDecision(changeMemory(projectId, memory.memoryId, action));
      onChanged();
    });
  };
  const remove = async () => {
    await deleteMemory(projectId, memory.memoryId);
    setDeleted(true);
    onChanged();
    notifyMemoriesChanged();
  };
  // Also while the list that showed it can't be read again.
  if (deleted) return null;
  const lastUsed =
    memory.lastUsedAt === null
      ? t("memories.neverUsed")
      : t("memories.lastUsed", { at: formatDateTime(memory.lastUsedAt, i18n.language) });

  return (
    <li {...keptFocus} aria-label={memory.title} className="app-card space-y-2 p-3">
      <MemoryWording projectId={projectId} memory={memory} onChanged={onChanged} readOnly={underReview} />
      <p className="app-text-muted text-xs">
        {t(`memories.state.${memory.state}`)} · {t(`memories.origin.${memory.origin}`)} · {lastUsed} ·{" "}
        {t("memories.uses", { count: memory.useCount })}
        {memory.keptIn === null ? null : (
          <>
            {" · "}
            <WorkspaceLink
              route={placeAddress(projectId, appPaths.thread(memory.keptIn))}
              className="app-link underline"
            >
              {t("memories.openThread")}
            </WorkspaceLink>
          </>
        )}
      </p>
      {memory.reason === null ? null : (
        <p className="app-text-muted text-xs">{t("memories.reason", { reason: memory.reason })}</p>
      )}
      <ul className="space-y-1">
        {memory.sources.map(({ entry, passage }, place) =>
          passage === null ? (
            <li key={place} className="app-text-muted text-sm">
              {t("memories.passageUnavailable")}
            </li>
          ) : (
            <li key={place} className="text-sm">
              <q>{passagePreview(passage.text)}</q>{" "}
              <WorkspaceLink
                route={placeAddress(projectId, appPaths.thread(parseThreadEntryRef(entry)?.threadId ?? entry))}
                className="app-link text-xs underline"
              >
                {passage.threadTitle}
              </WorkspaceLink>
            </li>
          ),
        )}
      </ul>
      {underReview ? null : (
        <div className="flex flex-wrap gap-2">
          {actions.map((action) => (
            <AppButton
              key={action}
              size="sm"
              variant={action === "confirm" ? "primary" : "secondary"}
              disabled={busy || (action === "confirm" && !settled)}
              onClick={() => {
                act(action);
              }}
            >
              {t(`memories.action.${action}`)}
            </AppButton>
          ))}
          {memory.mayChange ? (
            <AppButton
              size="sm"
              variant="ghost"
              disabled={busy}
              onClick={() => {
                setAskingDelete(true);
              }}
            >
              {t("memories.action.delete")}
            </AppButton>
          ) : null}
        </div>
      )}
      {state.status === "failed" ? <ErrorNotice error={state.error} compact={true} /> : null}
      {askingDelete ? (
        <ConfirmAction
          title={t("memories.delete.title", { title: memory.title })}
          confirmLabel={t("memories.action.delete")}
          tone="dangerSolid"
          onConfirm={remove}
          onClose={() => {
            setAskingDelete(false);
          }}
        >
          <p>{t("memories.delete.final")}</p>
          {actions.includes("retire") ? <p>{t("memories.delete.retireInstead")}</p> : null}
        </ConfirmAction>
      ) : null}
    </li>
  );
}
