import { useId, useState } from "react";
import { useTranslation } from "react-i18next";
import { assignKindCurator, removeCuratorAssignment, type CuratorAssignment } from "../../../api/curatorsApi";
import type { ProjectMember } from "../../../api/projectsApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import FieldGroup from "../../../ui/forms/FieldGroup";
import OptionLabel from "../../../ui/forms/OptionLabel";
import { itemKindText } from "../../../features/workflows/inputCards/typeWords";
import { curationChanges, curationSummary } from "./curationSummary";

interface CurationEditorProps {
  projectId: string;
  member: ProjectMember;
  assignments: readonly CuratorAssignment[];
  curatableKinds: readonly string[];
  onSaved: () => void;
  onClose: () => void;
}

/**
 * Which kinds one member curates every item of (FR-ACCESS-3), opened in place under the
 * member's row, so the page stays usable. Single-item assignments stay.
 */
export default function CurationEditor({ projectId, member, assignments, curatableKinds, onSaved, onClose }: CurationEditorProps) {
  const { t } = useTranslation();
  const headingId = useId();
  const summary = curationSummary(assignments, member.userId, curatableKinds);
  const [wanted, setWanted] = useState<ReadonlySet<string>>(() => new Set(summary.kindWide));
  const { state, submit } = useSubmission();
  const pending = state.status === "submitting";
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
      const changes = curationChanges(assignments, member.userId, wanted);
      try {
        await Promise.all([
          ...changes.add.map((kind) => assignKindCurator(projectId, member.userId, kind)),
          ...changes.remove.map((assignment) => removeCuratorAssignment(projectId, assignment.assignmentId)),
        ]);
      } finally {
        // The table shows what was saved, also when part of it failed.
        onSaved();
      }
      onClose();
    });
  };

  return (
    <section aria-labelledby={headingId} className="app-card-muted space-y-3 rounded p-3">
      <h4 id={headingId} className="text-sm font-semibold">{t("projects.settings.curation.editorTitle", { name: member.displayName })}</h4>
      <FieldGroup legend={t("projects.settings.curation.kinds")} hint={t("projects.settings.curation.hint")} className="grid grid-cols-2 gap-x-4 gap-y-1">
        {curatableKinds.map((kind) => (
          <OptionLabel key={kind}>
            <input type="checkbox" checked={wanted.has(kind)} disabled={pending} onChange={() => { toggle(kind); }} />
            {itemKindText(kind, t)}
          </OptionLabel>
        ))}
      </FieldGroup>
      {summary.singleItems > 0 ? (
        <p className="app-text-muted text-sm">{t("projects.settings.curation.singleItemsStay", { count: summary.singleItems })}</p>
      ) : null}
      {state.status === "failed" ? <ErrorNotice error={state.error} /> : null}
      <div className="flex justify-end gap-2">
        <AppButton variant="secondary" size="sm" disabled={pending} onClick={onClose}>{t("common.cancel")}</AppButton>
        <AppButton variant="primary" size="sm" disabled={pending} onClick={save}>{t("projects.settings.curation.save")}</AppButton>
      </div>
    </section>
  );
}
