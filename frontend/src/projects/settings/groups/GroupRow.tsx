import { Fragment, useCallback, useState } from "react";
import { useTranslation } from "react-i18next";
import { deleteGroup, giveGroupRole, setGroupCuration, takeGroupRole, type ProjectGroup } from "../../../api/groupsApi";
import { listProjectMembers, PROJECT_ROLE_CHOICES, type ProjectRole } from "../../../api/projectsApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useLoad } from "../../../shared/loading/useLoad";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import Chip from "../../../ui/feedback/Chip";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import Field from "../../../ui/forms/Field";
import ConfirmAction from "../../../ui/overlays/ConfirmAction";
import { FORM_COMPACT_CONTROL_CLASS } from "../../../ui/styles/formStyles";
import CurationCell from "../members/CurationCell";
import CurationEditor from "../members/CurationEditor";
import { curationSummary } from "../members/curationSummary";
import GroupMembersEditor from "./GroupMembersEditor";
import { shortNameList } from "./groupNames";

interface GroupRowProps {
  projectId: string;
  group: ProjectGroup;
  /** The name with the installation groups around it, where known. */
  pathName: string;
  curatableKinds: readonly string[];
  mayManage: boolean;
  mayManageCurators: boolean;
  onChanged: () => void;
}

/** One group in the project's settings: its role and curation here, who they reach, and, for
 * the project's own groups, its members in place. */
export default function GroupRow({ projectId, group, pathName, curatableKinds, mayManage, mayManageCurators, onChanged }: GroupRowProps) {
  const { t } = useTranslation();
  const own = group.projectId === projectId;
  const [open, setOpen] = useState<"members" | "curation" | "delete" | null>(null);
  const roleChange = useSubmission();
  const changeRole = (role: ProjectRole | "") => {
    roleChange.submit(async () => {
      await (role === "" ? takeGroupRole(projectId, group.groupId) : giveGroupRole(projectId, group.groupId, role));
      onChanged();
    });
  };
  const reached = shortNameList(group.peopleReached.map((person) => person.displayName));

  return (
    <Fragment>
      <tr className="align-top">
        <td className="py-2 pr-3">
          <p className="font-semibold">{pathName === "" ? group.name : pathName}</p>
          {own ? <Chip>{t("projects.settings.groups.projectGroup")}</Chip> : null}
        </td>
        <td className="py-2 pr-3">
          {mayManage ? (
            <Field label={t("projects.settings.groups.roleOf", { name: group.name })} labelHidden={true}>
              {(control) => (
                <select {...control} className={`${FORM_COMPACT_CONTROL_CLASS} min-w-max`} value={group.role ?? ""} disabled={roleChange.state.status === "submitting"}
                  onChange={(event) => { changeRole(event.target.value as ProjectRole | ""); }}>
                  <option value="">{t("projects.settings.groups.noRole")}</option>
                  {PROJECT_ROLE_CHOICES.map((role) => <option key={role} value={role}>{t(`permissionHistory.roles.${role}`)}</option>)}
                </select>
              )}
            </Field>
          ) : (
            <Chip>{group.role === null ? t("projects.settings.groups.noRole") : t(`permissionHistory.roles.${group.role}`)}</Chip>
          )}
          {roleChange.state.status === "failed" ? <ErrorNotice error={roleChange.state.error} /> : null}
        </td>
        <td className="py-2 pr-3">
          <CurationCell summary={curationSummary(group.curatedKinds, 0, curatableKinds)} />
        </td>
        <td className="py-2 pr-3">
          {reached.names.length === 0 ? (
            <span className="app-text-muted text-xs">{t("projects.settings.groups.nobody")}</span>
          ) : (
            <span className="text-xs">
              {reached.names.join(", ")}
              {reached.more > 0 ? ` ${t("projects.settings.groups.andMore", { count: reached.more })}` : ""}
            </span>
          )}
        </td>
        <td className="py-2">
          <div className="flex flex-wrap justify-end gap-x-1">
            {mayManageCurators ? (
              <AppButton variant="ghost" size="sm" aria-expanded={open === "curation"} onClick={() => { setOpen(open === "curation" ? null : "curation"); }}>{t("projects.settings.curation.edit")}</AppButton>
            ) : null}
            {mayManage && own ? (
              <>
                <AppButton variant="ghost" size="sm" aria-expanded={open === "members"} onClick={() => { setOpen(open === "members" ? null : "members"); }}>{t("projects.settings.groups.members")}</AppButton>
                <AppButton variant="ghost" size="sm" onClick={() => { setOpen("delete"); }}>{t("projects.settings.groups.delete")}</AppButton>
              </>
            ) : null}
          </div>
          {open === "delete" ? (
            <ConfirmAction
              title={t("projects.settings.groups.deleteTitle", { name: group.name })}
              confirmLabel={t("projects.settings.groups.delete")}
              tone="danger"
              onConfirm={async () => { await deleteGroup(group.groupId); onChanged(); }}
              onClose={() => { setOpen(null); }}
            >
              <p>{t("projects.settings.groups.deleteExplained")}</p>
            </ConfirmAction>
          ) : null}
        </td>
      </tr>
      {open === "members" ? (
        <tr>
          <td colSpan={5} className="pb-3">
            <ProjectGroupMembers projectId={projectId} group={group} onChanged={onChanged} />
          </td>
        </tr>
      ) : null}
      {open === "curation" ? (
        <tr>
          <td colSpan={5} className="pb-3">
            <CurationEditor
              title={t("projects.settings.curation.editorTitle", { name: group.name })}
              curatableKinds={curatableKinds}
              initial={group.curatedKinds}
              onSave={(wanted) => setGroupCuration(projectId, group.groupId, [...wanted])}
              onSaved={onChanged}
              onClose={() => { setOpen(null); }}
            />
          </td>
        </tr>
      ) : null}
    </Fragment>
  );
}

/** A project's own group takes its people from the project's members. */
function ProjectGroupMembers({ projectId, group, onChanged }: { projectId: string; group: ProjectGroup; onChanged: () => void }) {
  const { t } = useTranslation();
  const load = useCallback((signal: AbortSignal) => listProjectMembers(projectId, signal), [projectId]);
  const { state, reload } = useLoad(load);
  if (state.status !== "loaded") return <LoadStatus state={state} loadingLabel={t("common.loading")} onRetry={reload} />;
  return <GroupMembersEditor group={group} candidates={state.value.map((member) => ({ userId: member.userId, displayName: member.displayName }))} onChanged={onChanged} />;
}
