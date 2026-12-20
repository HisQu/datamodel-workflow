import { useId, useRef, useState, type DragEvent } from "react";
import { useTranslation } from "react-i18next";
import { FolderOpenIcon, TrashIcon } from "@heroicons/react/24/outline";
import AppButton from "../buttons/AppButton";
import IconButton from "../buttons/IconButton";
import StatusMessage from "../feedback/StatusMessage";
import { classNames } from "../styles/classNames";
import type { FieldControlProps } from "./Field";
import { pickedFromDrop, pickedFromInput, type PickedFiles } from "./pickedFiles";

interface FileDropzoneProps {
  /** From Field, so its label names the drop zone. */
  control: FieldControlProps;
  picked: PickedFiles | null;
  onPick: (picked: PickedFiles | null) => void;
  /** What may be dropped, such as the formats; under the prompt. */
  hint?: string;
  /** Offer a whole folder too; off where only loose files make sense. */
  folders?: boolean;
  /**
   * Click to choose files from a dialog. Off where files only arrive by dropping or pasting
   * (#225): the area then takes the keyboard focus, so a paste can land there.
   */
  chooser?: boolean;
  disabled?: boolean;
}

/**
 * Choose files or a folder by clicking or dropping, as v1's import dialog did
 * (`legacy/dmw/datamodel-workflow/frontend/src/components/ontology/OntologyImportDialog.tsx`).
 * What was chosen shows as one line with its file count and a button to remove it.
 */
export default function FileDropzone({
  control,
  picked,
  onPick,
  hint,
  folders = true,
  chooser = true,
  disabled = false,
}: FileDropzoneProps) {
  const { t } = useTranslation();
  const promptId = useId();
  const hintId = useId();
  const filesInput = useRef<HTMLInputElement | null>(null);
  const folderInput = useRef<HTMLInputElement | null>(null);
  const [dragging, setDragging] = useState(false);

  if (picked !== null) {
    return (
      <StatusMessage tone="success">
        <div className="flex items-center justify-between gap-3">
          <span className="min-w-0 break-all font-medium" role="status">
            {t("fileDropzone.chosen", {
              name: picked.name ?? t("fileDropzone.severalFiles"),
              count: picked.files.length,
            })}
          </span>
          <IconButton
            label={t("fileDropzone.remove")}
            disabled={disabled}
            onClick={() => {
              onPick(null);
            }}
            className="app-action-link-danger p-1"
          >
            <TrashIcon className="h-4 w-4" aria-hidden="true" />
          </IconButton>
        </div>
      </StatusMessage>
    );
  }
  // A disabled zone still catches a drag, so the browser doesn't open the file in place of
  // the page, but shows it won't take it.
  const dropTarget = {
    onDragOver: (event: DragEvent) => {
      event.preventDefault();
      if (disabled) event.dataTransfer.dropEffect = "none";
      else setDragging(true);
    },
    onDragLeave: () => {
      setDragging(false);
    },
    onDrop: (event: DragEvent) => {
      event.preventDefault();
      setDragging(false);
      if (disabled) return;
      // Loose files are handed over at once; only a folder needs reading first.
      if (folders) void pickedFromDrop(event.dataTransfer).then(onPick);
      else onPick(pickedFromInput(event.dataTransfer.files));
    },
  };
  const area = classNames("app-dropzone block w-full p-6 text-center", dragging && "app-dropzone-active");
  const content = (
    <>
      <span id={promptId} className="app-text-muted block text-sm">
        {t(!chooser ? "fileDropzone.promptDrop" : folders ? "fileDropzone.prompt" : "fileDropzone.promptFiles")}
      </span>
      {hint === undefined ? null : (
        <span id={hintId} className="app-help-text mt-1 block">
          {hint}
        </span>
      )}
    </>
  );
  if (!chooser) {
    // Disabled, it leaves the focus order altogether, as a disabled button does: a click
    // can't focus it, so no paste lands there meanwhile.
    const describedBy = [control["aria-describedby"], hint === undefined ? undefined : hintId]
      .filter((id) => id !== undefined)
      .join(" ");
    return (
      <div
        {...control}
        {...dropTarget}
        role="group"
        aria-labelledby={promptId}
        aria-describedby={describedBy === "" ? undefined : describedBy}
        aria-disabled={disabled || undefined}
        tabIndex={disabled ? undefined : 0}
        className={area}
      >
        {content}
      </div>
    );
  }
  return (
    <div className="space-y-2">
      <button
        {...control}
        {...dropTarget}
        type="button"
        disabled={disabled}
        className={classNames(area, "cursor-pointer")}
        onClick={() => filesInput.current?.click()}
      >
        {content}
      </button>
      {folders ? (
        <AppButton size="xs" disabled={disabled} onClick={() => folderInput.current?.click()}>
          <FolderOpenIcon className="mr-1 h-4 w-4" aria-hidden="true" />
          {t("fileDropzone.chooseFolder")}
        </AppButton>
      ) : null}
      <input
        ref={filesInput}
        type="file"
        multiple
        hidden
        tabIndex={-1}
        onChange={(event) => {
          onPick(pickedFromInput(event.target.files));
          // The same file can be chosen again after it was removed.
          event.target.value = "";
        }}
      />
      <input
        ref={(element) => {
          element?.setAttribute("webkitdirectory", "");
          folderInput.current = element;
        }}
        type="file"
        hidden
        tabIndex={-1}
        onChange={(event) => {
          onPick(pickedFromInput(event.target.files));
        }}
      />
    </div>
  );
}
