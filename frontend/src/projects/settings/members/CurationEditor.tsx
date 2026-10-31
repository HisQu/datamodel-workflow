import { useId, useState } from "react";
import { useTranslation } from "react-i18next";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import FieldGroup from "../../../ui/forms/FieldGroup";
import OptionLabel from "../../../ui/forms/OptionLabel";
import { itemKindText } from "../../../features/workflows/inputCards/typeWords";

interface CurationEditorProps {
  /** Whose curation: a person's or a group's. */
  title: string;
  curatableKinds: readonly string[];
  /** The kinds curated every item of, as saved now. */
  initial: readonly string[];
  /** Kinds curated through a group, by the group's name: said beside the kind, changed at the
   * group. The box stays the person's own grant, so it can be removed while the group's stays. */
  throughGroups?: ReadonlyMap<string, string>;
  /** Single items curated besides; they stay as they are. */
  singleItems?: number;
  onSave: (wanted: ReadonlySet<string>) => Promise<void>;
  onSaved: () => void;
  onClose: () => void;
}

/**
 * Which kinds of item a member or a group curates every item of (FR-ACCESS-3, F133), opened in
 * place under its row, so the page stays usable.
 */
export default function CurationEditor({ title, curatableKinds, initial, throughGroups, singleItems = 0, onSave, onSaved, onClose }: CurationEditorProps) {
  const { t } = useTranslation();
  const headingId = useId();
  const [wanted, setWanted] = useState<ReadonlySet<string>>(() => new Set(initial));
  const { state, submit } = useSubmission();
  const pending = state.status === "submitting";
  const changed = wanted.size !== initial.length || initial.some((kind) => !wanted.has(kind));
  const toggle = (kind: string) => {
    setWanted((current) => {
      const next = new Set(current);
      if (next.has(kind)) next.delete(kind);
      else next.add(kind);
      return next;
    });
  };
  const save = () => {
    submit(async () => {
      try {
        await onSave(wanted);
      } finally {
        // The table shows what was saved, also when part of it failed.
        onSaved();
      }
      onClose();
    });
  };

  return (
    <section aria-labelledby={headingId} className="app-card-muted space-y-3 rounded p-3">
      <h4 id={headingId} className="text-sm font-semibold">{title}</h4>
      <FieldGroup legend={t("projects.settings.curation.kinds")} className="grid grid-cols-2 gap-x-4 gap-y-1">
        {curatableKinds.map((kind) => {
          const group = throughGroups?.get(kind);
          return (
            <OptionLabel key={kind}>
              <input type="checkbox" checked={wanted.has(kind)} disabled={pending} onChange={() => { toggle(kind); }} />
              {itemKindText(kind, t)}
              {group !== undefined ? <span className="app-text-muted text-xs">{t("projects.settings.curation.throughGroup", { group })}</span> : null}
            </OptionLabel>
          );
        })}
      </FieldGroup>
      {singleItems > 0 ? (
        <p className="app-text-muted text-sm">{t("projects.settings.curation.singleItemsStay", { count: singleItems })}</p>
      ) : null}
      {state.status === "failed" ? <ErrorNotice error={state.error} /> : null}
      <div className="flex justify-end gap-2">
        <AppButton variant="secondary" size="sm" disabled={pending} onClick={onClose}>{t("common.cancel")}</AppButton>
        <AppButton variant="primary" size="sm" disabled={pending || !changed} onClick={save}>{t("projects.settings.curation.save")}</AppButton>
      </div>
    </section>
  );
}
