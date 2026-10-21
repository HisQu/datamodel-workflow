import { useState } from "react";
import { createPortal } from "react-dom";
import { useTranslation } from "react-i18next";
import { keepMemory, type Memory, type MemoryScope } from "../../../api/threads/memoriesApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { formatThreadEntryRef } from "../../../shared/references/threadReferences";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import ModalShell from "../../../ui/overlays/ModalShell";
import { FORM_CONTROL_CLASS, FORM_HELP_TEXT_CLASS, FORM_LABEL_WITH_SPACING_CLASS, FORM_OPTION_ROW_TOP_CLASS } from "../../../ui/styles/formStyles";
import { passagePreview } from "../memoryActions";
import { suggestedMemoryTitle } from "./memoryTitle";
import type { EntryPassage } from "./selectionPassages";

const MAXIMUM_TITLE = 120;
const MAXIMUM_NOTE = 1000;

interface KeepMemoryDialogProps {
  projectId: string;
  passages: readonly EntryPassage[];
  /** Selected parts that could not be quoted and are left out. */
  skipped: number;
  /** The person may keep a memory for the whole project (they may comment in it). */
  mayShare: boolean;
  onKept: (memory: Memory) => void;
  onClose: () => void;
}

/**
 * Keep the selected Thread passages as a memory (memory.md MEM-2): a title, an optional note
 * and the exact passages, for the project or only for oneself. A kept memory is active at
 * once and quotes the entries; it copies nothing out of the Thread.
 */
export default function KeepMemoryDialog({ projectId, passages, skipped, mayShare, onKept, onClose }: KeepMemoryDialogProps) {
  const { t } = useTranslation();
  const [title, setTitle] = useState(() => suggestedMemoryTitle(passages[0]?.quote ?? ""));
  const [note, setNote] = useState("");
  const [scope, setScope] = useState<MemoryScope>(mayShare ? "project" : "personal");
  const { state, submit } = useSubmission();
  const submitting = state.status === "submitting";

  const keep = () => {
    submit(async () => {
      const memory = await keepMemory(projectId, {
        scope,
        title: title.trim(),
        note: note.trim() === "" ? null : note.trim(),
        sources: passages.map(({ entry, quote, occurrence }) => ({
          entry: formatThreadEntryRef({ threadId: entry.thread_id, number: entry.number }),
          quote,
          occurrence,
        })),
      });
      onKept(memory);
    });
  };

  return createPortal(
    <ModalShell title={t("memories.keepAction")} onClose={onClose} size="lg" closeDisabled={submitting}>
      <div className="space-y-4">
        <p className={FORM_HELP_TEXT_CLASS}>{t("memories.keep.explanation")}</p>
        <ul className="max-h-48 space-y-2 overflow-auto">
          {passages.map((passage) => (
            <li key={`${passage.entry.number}:${passage.quote}`} className="app-card-muted space-y-1 border-l-4 border-l-[var(--app-accent)] p-2 text-sm">
              <blockquote>{passagePreview(passage.quote, 400)}</blockquote>
              <p className="app-text-muted text-xs">{t("memories.keep.fromEntry", { number: passage.entry.number })}</p>
            </li>
          ))}
        </ul>
        {skipped === 0 ? null : <p className="app-status-text-warning text-xs">{t("memories.keep.skipped", { count: skipped })}</p>}
        <label className="block text-sm">
          <span className={FORM_LABEL_WITH_SPACING_CLASS}>{t("memories.keep.title")}</span>
          <input className={FORM_CONTROL_CLASS} value={title} maxLength={MAXIMUM_TITLE} onChange={(event) => { setTitle(event.target.value); }} />
        </label>
        <label className="block text-sm">
          <span className={FORM_LABEL_WITH_SPACING_CLASS}>{t("memories.keep.note")}</span>
          <textarea className={FORM_CONTROL_CLASS} rows={3} value={note} maxLength={MAXIMUM_NOTE} onChange={(event) => { setNote(event.target.value); }} />
          <span className={FORM_HELP_TEXT_CLASS}>{t("memories.keep.noteHelp")}</span>
        </label>
        <fieldset className="space-y-1">
          <legend className={FORM_LABEL_WITH_SPACING_CLASS}>{t("memories.keep.scope")}</legend>
          {mayShare ? (
            <label className={FORM_OPTION_ROW_TOP_CLASS}>
              <input type="radio" name="memory-scope" className="mt-1" checked={scope === "project"} onChange={() => { setScope("project"); }} />
              <span>{t("memories.keep.scopeProject")}</span>
            </label>
          ) : null}
          <label className={FORM_OPTION_ROW_TOP_CLASS}>
            <input type="radio" name="memory-scope" className="mt-1" checked={scope === "personal"} onChange={() => { setScope("personal"); }} />
            <span>{t("memories.keep.scopePersonal")}</span>
          </label>
        </fieldset>
        {state.status === "failed" ? <ErrorNotice error={state.error} /> : null}
        <div className="flex justify-end gap-2">
          <AppButton variant="secondary" size="sm" onClick={onClose} disabled={submitting}>{t("common.cancel")}</AppButton>
          <AppButton variant="primary" size="sm" onClick={keep} disabled={submitting || title.trim() === ""}>{t("memories.keepAction")}</AppButton>
        </div>
      </div>
    </ModalShell>,
    document.body,
  );
}
