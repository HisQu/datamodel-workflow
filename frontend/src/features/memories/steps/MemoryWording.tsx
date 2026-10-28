import { useState } from "react";
import { useTranslation } from "react-i18next";
import { editMemory, type Memory } from "../../../api/threads/memoriesApi";
import { notifyMemoriesChanged } from "../memoryEvents";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import Field from "../../../ui/forms/Field";
import { FORM_CONTROL_CLASS } from "../../../ui/styles/formStyles";

const MAXIMUM_TITLE = 120;
const MAXIMUM_NOTE = 1000;

/**
 * A memory's title and note, edited in place where it is used: its Thread, the Thread it was
 * kept from, or a person's own list (ADR-0031 D5: "memory edits are possible through
 * accessing them from the respective thread or workflow views"). Only whoever may change it
 * sees Edit; an edit keeps its state (MEM-5). `readOnly`: another place owns the wording now,
 * such as the memory's review step (OW-07).
 */
export default function MemoryWording({ projectId, memory, onChanged, readOnly = false }: { projectId: string; memory: Memory; onChanged: () => void; readOnly?: boolean }) {
  const { t } = useTranslation();
  const [editing, setEditing] = useState(false);
  const [title, setTitle] = useState(memory.title);
  const [note, setNote] = useState(memory.note ?? "");
  const { state, submit } = useSubmission();
  const saving = state.status === "submitting";

  if (!editing) {
    return (
      <div className="space-y-1">
        <div className="flex flex-wrap items-baseline gap-2">
          <span className="app-title text-sm font-semibold">{memory.title}</span>
          {memory.mayChange && !readOnly ? (
            <AppButton variant="ghost" size="xs" onClick={() => { setTitle(memory.title); setNote(memory.note ?? ""); setEditing(true); }}>{t("memories.wording.edit")}</AppButton>
          ) : null}
        </div>
        {memory.note === null ? null : <p className="text-sm">{memory.note}</p>}
      </div>
    );
  }
  const save = () => {
    submit(async () => {
      await editMemory(projectId, memory.memoryId, { title: title.trim(), note: note.trim() === "" ? null : note.trim() });
      setEditing(false);
      onChanged();
      notifyMemoriesChanged();
    });
  };
  return (
    <div className="space-y-2">
      <Field label={t("memories.keep.title")}>
        {(control) => <input {...control} className={FORM_CONTROL_CLASS} value={title} maxLength={MAXIMUM_TITLE} disabled={saving} onChange={(event) => { setTitle(event.target.value); }} />}
      </Field>
      <Field label={t("memories.keep.note")}>
        {(control) => <textarea {...control} className={FORM_CONTROL_CLASS} rows={3} value={note} maxLength={MAXIMUM_NOTE} disabled={saving} onChange={(event) => { setNote(event.target.value); }} />}
      </Field>
      {state.status === "failed" ? <ErrorNotice error={state.error} compact={true} /> : null}
      <div className="flex gap-2">
        <AppButton variant="primary" size="sm" disabled={saving || title.trim() === ""} onClick={save}>{t("memories.wording.save")}</AppButton>
        <AppButton variant="secondary" size="sm" disabled={saving} onClick={() => { setEditing(false); }}>{t("common.cancel")}</AppButton>
      </div>
    </div>
  );
}
