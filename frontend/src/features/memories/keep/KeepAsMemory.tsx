import { BookmarkIcon, XMarkIcon } from "@heroicons/react/24/outline";
import { useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import type { ThreadEntry } from "../../../api/threads/liveMessages";
import type { Memory } from "../../../api/threads/memoriesApi";
import { appPaths } from "../../../shared/routing/appPaths";
import { chosenProjectPermits, useProjects } from "../../../projects/projectContext";
import IconButton from "../../../ui/buttons/IconButton";
import KeepMemoryDialog from "./KeepMemoryDialog";
import { selectedPassages, type SelectedPassages } from "./selectionPassages";

/** The action's width and the gap to the selection, to keep it inside the window. */
const ACTION_WIDTH = 180;
const ACTION_GAP = 8;

/**
 * **Keep as memory** (memory.md MEM-2, MEM-B6): select text in the Thread log and an action
 * appears beside the selection. It opens a dialog for the memory's title, note and scope; the
 * selected passages are quoted from their entries. Keeping needs no running Thread: it
 * writes a memory, never an entry.
 */
export default function KeepAsMemory({ projectId, entries }: { projectId: string; entries: readonly ThreadEntry[] }) {
  const { t } = useTranslation();
  const projects = useProjects();
  const byNumber = useMemo(() => new Map(entries.map((entry) => [entry.number, entry])), [entries]);
  const [selection, setSelection] = useState<SelectedPassages | null>(null);
  const [keeping, setKeeping] = useState<SelectedPassages | null>(null);
  const [kept, setKept] = useState<Memory | null>(null);
  // A person may share with the project if they may comment in it; the chosen project's
  // rights are known only for the chosen project, so for another one the server decides.
  const mayShare = projects.selectedProjectId !== projectId || chosenProjectPermits(projects, "comment");

  useEffect(() => {
    const read = () => { setSelection(selectedPassages(byNumber)); };
    document.addEventListener("selectionchange", read);
    // The log scrolls inside the page, so the action follows the selection it belongs to.
    document.addEventListener("scroll", read, { capture: true, passive: true });
    return () => {
      document.removeEventListener("selectionchange", read);
      document.removeEventListener("scroll", read, { capture: true });
    };
  }, [byNumber]);

  const finished = (memory: Memory) => {
    window.getSelection()?.removeAllRanges();
    setKeeping(null);
    setKept(memory);
  };

  return (
    <>
      {selection === null || keeping !== null ? null : (
        <button
          type="button"
          className="app-button app-button-primary app-button-sm fixed z-40 inline-flex items-center gap-1.5 shadow-lg"
          style={{ left: Math.max(ACTION_GAP, Math.min(selection.end.x, window.innerWidth - ACTION_WIDTH - ACTION_GAP)), top: selection.end.y + ACTION_GAP }}
          // Pressing it must not clear the selection it quotes.
          onMouseDown={(event) => { event.preventDefault(); }}
          onClick={() => { setKeeping(selection); }}
        >
          <BookmarkIcon className="h-4 w-4" aria-hidden="true" />
          {t("memories.keepAction")}
        </button>
      )}
      {keeping === null ? null : (
        <KeepMemoryDialog
          projectId={projectId}
          passages={keeping.passages}
          skipped={keeping.skipped}
          mayShare={mayShare}
          onKept={finished}
          onClose={() => { setKeeping(null); }}
        />
      )}
      {kept === null ? null : <MemoryKeptNotice memory={kept} onDismiss={() => { setKept(null); }} />}
    </>
  );
}

function MemoryKeptNotice({ memory, onDismiss }: { memory: Memory; onDismiss: () => void }) {
  const { t } = useTranslation();
  return (
    <div role="status" className="app-card fixed bottom-24 right-6 z-40 flex max-w-sm items-start gap-3 border-l-4 border-l-[var(--app-accent)] p-3 shadow-lg">
      <div className="min-w-0 flex-1 space-y-1 text-sm">
        <p className="app-title font-semibold">{t("memories.kept.title")}</p>
        <p className="app-text-muted truncate text-xs">{memory.title}</p>
        <Link to={appPaths.memories()} className="app-link text-xs underline">{t("memories.openCatalogue")}</Link>
      </div>
      <IconButton label={t("common.close")} onClick={onDismiss} className="h-6 w-6 p-1">
        <XMarkIcon className="h-4 w-4" />
      </IconButton>
    </div>
  );
}
