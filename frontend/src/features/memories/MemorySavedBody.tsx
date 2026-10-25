import { BookmarkIcon } from "@heroicons/react/24/outline";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import type { ToolCallPayload } from "../../api/threads/liveMessages";
import { appPaths } from "../../shared/routing/appPaths";
import { ToolCallBody } from "../threads/entries/TurnEntries";
import type { AgentMemorySave } from "./agentSave";

/**
 * The visible notice when an agent's `save_memory` kept a memory or proposed one (memory.md
 * MEM-2, MEM-B6): what happened, and a link into the catalogue, at the proposals when one
 * waits. The call's own record stays below it, collapsed.
 */
export default function MemorySavedBody({ save, payload }: { save: AgentMemorySave; payload: ToolCallPayload }) {
  const { t } = useTranslation();
  const proposed = save.state === "proposed";
  const outcome = proposed ? "proposed" : "kept";
  const sentence = save.title === null
    ? t(`memories.saved.${outcome}Personal`)
    : t(`memories.saved.${outcome}`, { title: save.title });
  return (
    <div className="space-y-1">
      <p className="app-text flex flex-wrap items-center gap-x-2 gap-y-1 text-sm">
        <BookmarkIcon className="h-4 w-4 shrink-0" aria-hidden="true" />
        <span role="status">{sentence}</span>
        <Link to={appPaths.memories(proposed ? "proposed" : "active")} className="app-link text-xs underline">
          {t(proposed ? "memories.saved.review" : "memories.openCatalogue")}
        </Link>
      </p>
      <div className="text-xs"><ToolCallBody payload={payload} /></div>
    </div>
  );
}
