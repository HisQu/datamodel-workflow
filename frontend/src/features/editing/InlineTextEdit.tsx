import { ArrowUturnLeftIcon, PencilSquareIcon } from "@heroicons/react/24/outline";
import { useState, type KeyboardEvent, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import AppButton from "../../ui/buttons/AppButton";
import IconButton from "../../ui/buttons/IconButton";
import { changeToneClass, type ChangeKind } from "../../ui/styles/changeStyles";
import { classNames } from "../../ui/styles/classNames";
import { FORM_COMPACT_CONTROL_CLASS } from "../../ui/styles/formStyles";

interface InlineTextEditProps {
  /** The text as saved; empty for something new. */
  value: string;
  /** The unsaved new text, if this was edited. */
  staged: string | undefined;
  editing: boolean;
  onEditingChange: (editing: boolean) => void;
  /** Keep the typed text as an unsaved edit; returns why it can't be kept, or `null`. */
  onStage: (text: string) => string | null;
  onUnstage: () => void;
  /** The input's name, and what the edit button says to screen readers. */
  label: string;
  multiline?: boolean;
  /** No edit button: someone else's, an older version, or a save running. */
  readOnly?: boolean;
  /** How the saved text shows; the plain text if not given. */
  children?: ReactNode;
  /** Beside the text in every mode, such as its language. */
  aside?: ReactNode;
  /** Beside the text field while editing, such as a language field for something new. */
  editorAside?: ReactNode;
}

/**
 * One text edited where it is shown (F96, as v1 edited annotations in place): Edit turns it
 * into a field; Enter (Ctrl+Enter in a long text) keeps the change as an unsaved edit, Escape
 * leaves it. An unsaved edit shows the old text struck through and the new one marked, with
 * Undo. Saving or discarding is the session's (`EditSessionBar`), once for all edits.
 */
export default function InlineTextEdit(props: InlineTextEditProps) {
  const { value, staged, editing, onEditingChange, onUnstage, label, readOnly = false, children, aside } = props;
  const { t } = useTranslation();
  if (editing) return <InlineTextField {...props} initial={staged ?? value} />;
  const change: ChangeKind = value === "" ? "added" : "changed";
  return (
    <div className="flex min-w-0 flex-wrap items-start gap-2">
      {staged === undefined ? (
        <span className="min-w-0 flex-1 whitespace-pre-line break-words">{children ?? value}</span>
      ) : (
        <span className="min-w-0 flex-1 space-x-1 whitespace-pre-line break-words">
          {value === "" ? null : (
            <del className={classNames(changeToneClass("removed"), "rounded px-1")}>
              <span className="sr-only">{t("common.changes.removed")} </span>
              {value}
            </del>
          )}
          <ins className={classNames(changeToneClass(change), "rounded px-1 no-underline")}>
            <span className="sr-only">{t(`common.changes.${change}`)} </span>
            {staged}
          </ins>
        </span>
      )}
      {aside}
      {readOnly ? null : (
        <span className="inline-flex shrink-0 items-center">
          <IconButton label={t("editing.edit", { text: label })} className="h-6 w-6" onClick={() => { onEditingChange(true); }}>
            <PencilSquareIcon className="h-4 w-4" aria-hidden="true" />
          </IconButton>
          {staged === undefined ? null : (
            <IconButton label={t("editing.undo", { text: label })} className="h-6 w-6" onClick={onUnstage}>
              <ArrowUturnLeftIcon className="h-4 w-4" aria-hidden="true" />
            </IconButton>
          )}
        </span>
      )}
    </div>
  );
}

function InlineTextField({ initial, value, onEditingChange, onStage, onUnstage, label, multiline = false, editorAside }: InlineTextEditProps & { initial: string }) {
  const { t } = useTranslation();
  const [text, setText] = useState(initial);
  const [problem, setProblem] = useState<string | null>(null);
  const keep = () => {
    // Back to the saved text is no edit.
    if (value !== "" && text.trim() === value.trim()) {
      onUnstage();
      onEditingChange(false);
      return;
    }
    const refused = onStage(text);
    setProblem(refused);
    if (refused === null) onEditingChange(false);
  };
  const onKeyDown = (event: KeyboardEvent<HTMLInputElement | HTMLTextAreaElement>) => {
    if (event.key === "Escape") {
      event.preventDefault();
      onEditingChange(false);
    } else if (event.key === "Enter" && !event.nativeEvent.isComposing && (!multiline || event.ctrlKey || event.metaKey)) {
      event.preventDefault();
      keep();
    }
  };
  const field = {
    "aria-label": label,
    "aria-invalid": problem !== null,
    className: classNames(FORM_COMPACT_CONTROL_CLASS, "min-w-0 flex-1"),
    value: text,
    autoFocus: true,
    onKeyDown,
    onChange: (event: { target: { value: string } }) => {
      setText(event.target.value);
      setProblem(null);
    },
  };
  return (
    <div className="w-full space-y-1">
      <div className="flex flex-wrap items-start gap-2">
        {multiline ? <textarea {...field} rows={3} /> : <input {...field} />}
        {editorAside}
        <AppButton variant="primary" size="xs" onClick={keep}>
          {t("editing.keep")}
        </AppButton>
        <AppButton variant="ghost" size="xs" onClick={() => { onEditingChange(false); }}>
          {t("common.cancel")}
        </AppButton>
      </div>
      {problem !== null ? <p className="app-error-text text-xs">{problem}</p> : null}
    </div>
  );
}
