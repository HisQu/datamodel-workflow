import { useId, useState } from "react";
import { useTranslation } from "react-i18next";
import AppButton from "../../../ui/buttons/AppButton";
import { classNames } from "../../../ui/styles/classNames";
import { FORM_COMPACT_CONTROL_CLASS } from "../../../ui/styles/formStyles";
import type { LibraryItem } from "../library/libraryItems";
import type { WorkflowRole } from "../model/workflowDraft";
import { writePaletteDrag, type PaletteItem } from "./paletteDrag";
import Chip from "../../../ui/feedback/Chip";
import Field from "../../../ui/forms/Field";

interface EditPaletteProps {
  items: readonly LibraryItem[];
  /** The edited Workflow's item ID: it cannot be its own sub-workflow. */
  selfItemId: string;
  onAdd: (item: PaletteItem, role: WorkflowRole) => void;
  onNewStep: () => void;
}

/**
 * The steps and Workflows that can be placed (AU-6): drag one onto the main row or the
 * inputs lane, or add it with its buttons. Proposed versions from the user's open change
 * sets are marked; they run once merged.
 */
export default function EditPalette({ items, selfItemId, onAdd, onNewStep }: EditPaletteProps) {
  const { t } = useTranslation();
  const filterId = useId();
  const [filter, setFilter] = useState("");
  const words = filter.trim().toLowerCase();
  const shown = (kind: "step" | "workflow") =>
    items.filter((item) => item.kind === kind && item.itemId !== selfItemId && (words === "" || item.name.toLowerCase().includes(words))).sort((left, right) => left.name.localeCompare(right.name));

  return (
    <aside className="app-card space-y-3 p-3" aria-label={t("workflows.edit.palette")}>
      <Field id={filterId} labelHidden label={t("workflows.edit.paletteFilter")}>
        {(control) => (
          <input {...control} type="search" className={FORM_COMPACT_CONTROL_CLASS} placeholder={t("workflows.edit.paletteFilter")} value={filter} onChange={(event) => { setFilter(event.target.value); }} />
        )}
      </Field>
      {(["step", "workflow"] as const).map((kind) => (
        <section key={kind} className="space-y-1">
          <h3 className="app-label text-xs">{t(kind === "step" ? "workflows.edit.paletteSteps" : "workflows.edit.paletteWorkflows")}</h3>
          <ul className="max-h-64 space-y-1 overflow-y-auto">
            {shown(kind).map((item) => {
              const paletteItem: PaletteItem = { kind, reference: item.reference, name: item.name };
              return (
                <li
                  key={`${item.reference} ${item.proposedIn?.changeSetId ?? "main"}`}
                  className={classNames("app-surface-muted app-flow-palette-item space-y-0.5 rounded px-2 py-1 text-xs")}
                  draggable={true}
                  onDragStart={(event) => {
                    writePaletteDrag(event.dataTransfer, paletteItem);
                  }}
                >
                  <span className="flex items-center gap-1">
                    <span className="min-w-0 flex-1 truncate font-semibold" title={item.name}>{item.name}</span>
                    {item.proposedIn === null ? null : <Chip size="compact" title={item.proposedIn.title}>{t("workflows.edit.proposed")}</Chip>}
                  </span>
                  <span className="flex gap-1">
                    <AppButton variant="ghost" size="xs" aria-label={t("workflows.edit.addMainNamed", { name: item.name })} onClick={() => { onAdd(paletteItem, "main"); }}>
                      {t("workflows.edit.addMain")}
                    </AppButton>
                    <AppButton variant="ghost" size="xs" aria-label={t("workflows.edit.addInputNamed", { name: item.name })} onClick={() => { onAdd(paletteItem, "input"); }}>
                      {t("workflows.edit.addInput")}
                    </AppButton>
                  </span>
                </li>
              );
            })}
          </ul>
        </section>
      ))}
      <AppButton variant="secondary" size="sm" fullWidth={true} onClick={onNewStep}>{t("workflows.edit.newStep")}</AppButton>
      <p className="app-help-text text-xs">{t("workflows.edit.paletteHint")}</p>
    </aside>
  );
}
