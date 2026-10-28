import { Fragment, useCallback, useId, useState } from "react";
import { useTranslation } from "react-i18next";
import type { PermittedAction } from "../../../api/permittedActions";
import { listCuratorAssignments, type CuratorAssignment } from "../../../api/curatorsApi";
import { changeMemberRole, listProjectMembers, PROJECT_ROLE_CHOICES, removeProjectMember, type ProjectMember, type ProjectRole } from "../../../api/projectsApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useLoad } from "../../../shared/loading/useLoad";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import Chip from "../../../ui/feedback/Chip";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import Field from "../../../ui/forms/Field";
import Section from "../../../ui/forms/Section";
import ConfirmAction from "../../../ui/overlays/ConfirmAction";
import { FORM_COMPACT_CONTROL_CLASS } from "../../../ui/styles/formStyles";
import { itemKindText } from "../../../features/workflows/inputCards/typeWords";
import AddMemberField from "./AddMemberField";
import CurationEditor from "./CurationEditor";
import { curationSummary, type CurationSummary } from "./curationSummary";

interface MembersSectionProps {
  projectId: string;
  projectName: string;
  /** Preselected in the field that adds and invites (ST-1). */
  newMemberRole: ProjectRole;
  curatableKinds: readonly string[];
  permitted: ReadonlySet<PermittedAction>;
}

/**
 * Members, their roles and what they curate (web-app.md WA-5), as one table: GitHub's
 * "Collaborators" with GitLab's per-member role. Who may manage members changes a role in
 * place, removes a member and adds people in one field (F15); the last project administrator
 * can neither leave nor step down, so those controls are greyed out with the reason (F12).
 * Who may manage curators sets the kinds a member curates, in place under the member's row.
 * Everyone else reads it.
 */
export default function MembersSection({ projectId, projectName, newMemberRole, curatableKinds, permitted }: MembersSectionProps) {
  const { t } = useTranslation();
  const loadMembers = useCallback((signal: AbortSignal) => listProjectMembers(projectId, signal), [projectId]);
  const { state: members, reload: reloadMembers, refresh: refreshMembers } = useLoad(loadMembers);
  const loadAssignments = useCallback((signal: AbortSignal) => listCuratorAssignments(projectId, signal), [projectId]);
  const { state: assignments, reload: reloadAssignments, refresh: refreshAssignments } = useLoad(loadAssignments);
  const mayManageMembers = permitted.has("manage_members");
  // Refreshing keeps the table, and any other open curation editor, in place.
  const refresh = () => { refreshMembers(); refreshAssignments(); };

  return (
    <Section title={t("projects.settings.members.title")} hint={t("projects.settings.members.hint", { project: projectName })}>
      <LoadStatus state={members} loadingLabel={t("common.loading")} onRetry={reloadMembers} />
      <LoadStatus state={assignments} loadingLabel={t("common.loading")} onRetry={reloadAssignments} />
      {members.status === "loaded" && assignments.status === "loaded" ? (
        <table className="w-full text-left text-sm">
          <thead>
            <tr className="app-text-muted text-xs">
              <th scope="col" className="py-1 pr-3 font-semibold">{t("projects.settings.members.person")}</th>
              <th scope="col" className="py-1 pr-3 font-semibold">{t("projects.settings.members.role")}</th>
              <th scope="col" className="py-1 pr-3 font-semibold">{t("projects.settings.members.curates")}</th>
              <th scope="col" className="py-1 font-semibold"><span className="sr-only">{t("projects.settings.members.actions")}</span></th>
            </tr>
          </thead>
          <tbody className="app-divide-y">
            {members.value.map((member) => (
              <MemberRow key={member.userId} projectId={projectId} member={member} assignments={assignments.value} curatableKinds={curatableKinds} permitted={permitted} onChanged={refresh} />
            ))}
          </tbody>
        </table>
      ) : null}
      {mayManageMembers ? <AddMemberField projectId={projectId} initialRole={newMemberRole} onAdded={refresh} /> : null}
    </Section>
  );
}

interface MemberRowProps {
  projectId: string;
  member: ProjectMember;
  assignments: readonly CuratorAssignment[];
  curatableKinds: readonly string[];
  permitted: ReadonlySet<PermittedAction>;
  onChanged: () => void;
}

function MemberRow({ projectId, member, assignments, curatableKinds, permitted, onChanged }: MemberRowProps) {
  const { t } = useTranslation();
  const lastAdministratorHintId = useId();
  const keptBy = member.lastProjectAdministrator ? lastAdministratorHintId : undefined;
  const [open, setOpen] = useState<"curation" | "remove" | null>(null);
  const roleChange = useSubmission();
  const changeRole = (role: ProjectRole) => {
    roleChange.submit(async () => {
      await changeMemberRole(projectId, member.userId, role);
      onChanged();
    });
  };

  return (
    <Fragment>
      <tr className="align-top">
        <td className="py-2 pr-3">
          <p className="font-semibold">{member.displayName}</p>
          <p className="app-text-muted break-all text-xs">{member.email}</p>
        </td>
        <td className="py-2 pr-3">
          {permitted.has("manage_members") ? (
            <Field label={t("projects.settings.members.roleOf", { name: member.displayName })} labelHidden={true}>
              {(control) => (
                <select {...control} aria-describedby={keptBy} className={FORM_COMPACT_CONTROL_CLASS} value={member.role} disabled={roleChange.state.status === "submitting"}
                  onChange={(event) => { changeRole(event.target.value as ProjectRole); }}>
                  {PROJECT_ROLE_CHOICES.map((role) => (
                    <option key={role} value={role} disabled={member.lastProjectAdministrator && role !== member.role}>{t(`permissionHistory.roles.${role}`)}</option>
                  ))}
                </select>
              )}
            </Field>
          ) : (
            <Chip>{t(`permissionHistory.roles.${member.role}`)}</Chip>
          )}
          {permitted.has("manage_members") && member.lastProjectAdministrator ? (
            <p id={lastAdministratorHintId} className="app-text-muted mt-1 text-xs">{t("projects.settings.members.lastAdministrator")}</p>
          ) : null}
          {roleChange.state.status === "failed" ? <ErrorNotice error={roleChange.state.error} /> : null}
        </td>
        <td className="py-2 pr-3">
          <CurationCell summary={curationSummary(assignments, member.userId, curatableKinds)} />
        </td>
        <td className="whitespace-nowrap py-2 text-right">
          {permitted.has("manage_curators") ? (
            <AppButton variant="ghost" size="sm" aria-expanded={open === "curation"} onClick={() => { setOpen(open === "curation" ? null : "curation"); }}>{t("projects.settings.curation.edit")}</AppButton>
          ) : null}
          {permitted.has("manage_members") ? (
            <AppButton variant="ghost" size="sm" disabled={member.lastProjectAdministrator} aria-describedby={keptBy} onClick={() => { setOpen("remove"); }}>{t("projects.settings.members.remove")}</AppButton>
          ) : null}
        </td>
        {open === "remove" ? (
          <ConfirmAction
            title={t("projects.settings.members.removeTitle", { name: member.displayName })}
            confirmLabel={t("projects.settings.members.remove")}
            tone="danger"
            onConfirm={async () => { await removeProjectMember(projectId, member.userId); onChanged(); }}
            onClose={() => { setOpen(null); }}
          >
            <p>{t("projects.settings.members.removeExplained")}</p>
          </ConfirmAction>
        ) : null}
      </tr>
      {open === "curation" ? (
        <tr>
          <td colSpan={4} className="pb-3">
            <CurationEditor projectId={projectId} member={member} assignments={assignments} curatableKinds={curatableKinds} onSaved={onChanged} onClose={() => { setOpen(null); }} />
          </td>
        </tr>
      ) : null}
    </Fragment>
  );
}

function CurationCell({ summary }: { summary: CurationSummary }) {
  const { t } = useTranslation();
  const { kindWide: kinds, everyKind, singleItems } = summary;
  if (kinds.length === 0 && singleItems === 0) {
    return <span className="app-text-muted text-xs">{t("projects.settings.curation.nothing")}</span>;
  }
  return (
    <div className="flex flex-wrap gap-1">
      {everyKind ? <Chip tone="info">{t("projects.settings.curation.everyKind")}</Chip> : kinds.map((kind) => <Chip key={kind}>{itemKindText(kind, t)}</Chip>)}
      {singleItems > 0 ? <Chip>{t("projects.settings.curation.singleItems", { count: singleItems })}</Chip> : null}
    </div>
  );
}
