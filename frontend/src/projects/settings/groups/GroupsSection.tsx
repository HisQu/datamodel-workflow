import { useCallback, useState, type SubmitEvent } from "react";
import { useTranslation } from "react-i18next";
import { createProjectGroup, giveGroupRole, listGrantableGroups, listProjectGroups, type Group } from "../../../api/groupsApi";
import type { PermittedAction } from "../../../api/permittedActions";
import { PROJECT_ROLE_CHOICES, type ProjectRole } from "../../../api/projectsApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useLoad } from "../../../shared/loading/useLoad";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import EmptyState from "../../../ui/feedback/EmptyState";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import Field from "../../../ui/forms/Field";
import Section from "../../../ui/forms/Section";
import { FORM_COMPACT_CONTROL_CLASS } from "../../../ui/styles/formStyles";
import GroupRow from "./GroupRow";
import { groupPathName } from "./groupNames";

interface GroupsSectionProps {
  projectId: string;
  curatableKinds: readonly string[];
  permitted: ReadonlySet<PermittedAction>;
  /** A group's role or curation changed: what people may do changed. */
  onChanged: () => void;
}

/**
 * The groups this project gives a role or curation, and its own groups (F18, F133, built
 * provisionally, awaiting acceptance), as GitHub's teams beside the people with access. A role
 * and curation reach everyone in the group and in the groups inside it; a person holds the
 * strongest role their membership or a group gives. Who may manage members gives roles and
 * keeps the project's own groups, who may manage curators sets what a group curates; everyone
 * else reads it, and sees nothing while there are none.
 */
export default function GroupsSection({ projectId, curatableKinds, permitted, onChanged }: GroupsSectionProps) {
  const { t } = useTranslation();
  const mayManage = permitted.has("manage_members");
  const loadGroups = useCallback((signal: AbortSignal) => listProjectGroups(projectId, signal), [projectId]);
  const { state: groups, refresh } = useLoad(loadGroups);
  const loadGrantable = useCallback(
    (signal: AbortSignal) => (mayManage ? listGrantableGroups(projectId, signal) : Promise.resolve<readonly Group[]>([])),
    [projectId, mayManage],
  );
  const { state: grantable, refresh: refreshGrantable } = useLoad(loadGrantable);
  const changed = () => { refresh(); refreshGrantable(); onChanged(); };
  const known = grantable.status === "loaded" ? grantable.value : [];

  // Hidden from someone who can't add a group while there are none (P-B, W-09b); loading and errors still show.
  if (!mayManage && groups.status === "loaded" && groups.value.length === 0) return null;
  return (
    <Section title={t("projects.settings.groups.title")}>
      <LoadStatus state={groups} loadingLabel={t("common.loading")} onRetry={refresh} />
      {groups.status === "loaded" ? (
        groups.value.length === 0 ? (
          <EmptyState>{t("projects.settings.groups.none")}</EmptyState>
        ) : (
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="app-text-muted text-xs">
                <th scope="col" className="py-1 pr-3 font-semibold">{t("projects.settings.groups.group")}</th>
                <th scope="col" className="py-1 pr-3 font-semibold">{t("projects.settings.members.role")}</th>
                <th scope="col" className="py-1 pr-3 font-semibold">{t("projects.settings.members.curates")}</th>
                <th scope="col" className="py-1 pr-3 font-semibold">{t("projects.settings.groups.people")}</th>
                <th scope="col" className="py-1 font-semibold"><span className="sr-only">{t("projects.settings.members.actions")}</span></th>
              </tr>
            </thead>
            <tbody className="app-divide-y">
              {groups.value.map((group) => (
                <GroupRow key={group.groupId} projectId={projectId} group={group} pathName={groupPathName(group, known)} curatableKinds={curatableKinds} mayManage={mayManage} mayManageCurators={permitted.has("manage_curators")} onChanged={changed} />
              ))}
            </tbody>
          </table>
        )
      ) : null}
      {mayManage && groups.status === "loaded" ? (
        <div className="flex flex-wrap gap-6">
          <GiveRoleForm projectId={projectId} candidates={known.filter((group) => !groups.value.some((shown) => shown.groupId === group.groupId && shown.role !== null))} allGroups={known} onGiven={changed} />
          <NewProjectGroupForm projectId={projectId} onCreated={changed} />
        </div>
      ) : null}
    </Section>
  );
}

function GiveRoleForm({ projectId, candidates, allGroups, onGiven }: { projectId: string; candidates: readonly Group[]; allGroups: readonly Group[]; onGiven: () => void }) {
  const { t } = useTranslation();
  const [groupId, setGroupId] = useState("");
  const [role, setRole] = useState<ProjectRole>("contributor");
  const { state, submit } = useSubmission();
  const chosen = candidates.some((group) => group.groupId === groupId) ? groupId : "";
  const give = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();
    submit(async () => {
      await giveGroupRole(projectId, chosen, role);
      setGroupId("");
      onGiven();
    });
  };
  return (
    <form onSubmit={give} className="flex flex-wrap items-end gap-2">
      <Field label={t("projects.settings.groups.giveRoleTo")}>
        {(control) => (
          <select {...control} className={FORM_COMPACT_CONTROL_CLASS} value={chosen} onChange={(event) => { setGroupId(event.target.value); }}>
            <option value="">{candidates.length === 0 ? t("projects.settings.groups.noCandidates") : t("projects.settings.groups.chooseGroup")}</option>
            {candidates.map((group) => <option key={group.groupId} value={group.groupId}>{groupPathName(group, allGroups)}</option>)}
          </select>
        )}
      </Field>
      <Field label={t("projects.settings.members.role")}>
        {(control) => (
          <select {...control} className={FORM_COMPACT_CONTROL_CLASS} value={role} onChange={(event) => { setRole(event.target.value as ProjectRole); }}>
            {PROJECT_ROLE_CHOICES.map((choice) => <option key={choice} value={choice}>{t(`permissionHistory.roles.${choice}`)}</option>)}
          </select>
        )}
      </Field>
      <AppButton type="submit" variant="secondary" size="sm" disabled={chosen === "" || state.status === "submitting"}>{t("projects.settings.groups.giveRole")}</AppButton>
      {state.status === "failed" ? <ErrorNotice error={state.error} /> : null}
    </form>
  );
}

function NewProjectGroupForm({ projectId, onCreated }: { projectId: string; onCreated: () => void }) {
  const { t } = useTranslation();
  const [name, setName] = useState("");
  const { state, submit } = useSubmission();
  const create = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();
    submit(async () => {
      await createProjectGroup(projectId, name.trim());
      setName("");
      onCreated();
    });
  };
  return (
    <form onSubmit={create} className="flex flex-wrap items-end gap-2">
      <Field label={t("projects.settings.groups.newGroup")}>
        {(control) => <input {...control} className={FORM_COMPACT_CONTROL_CLASS} value={name} onChange={(event) => { setName(event.target.value); }} />}
      </Field>
      <AppButton type="submit" variant="secondary" size="sm" disabled={name.trim() === "" || state.status === "submitting"}>{t("projects.settings.groups.create")}</AppButton>
      {state.status === "failed" ? <ErrorNotice error={state.error} /> : null}
    </form>
  );
}
