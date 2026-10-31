import { Fragment, useCallback, useId, useState } from "react";
import { useTranslation } from "react-i18next";
import type { Group } from "../../../api/groupsApi";
import type { PermittedAction } from "../../../api/permittedActions";
import { assignKindCurator, listCuratorAssignments, removeCuratorAssignment, type CuratorAssignment } from "../../../api/curatorsApi";
import { changeMemberRole, PROJECT_ROLE_CHOICES, removeProjectMember, type PersonAccess, type ProjectRole } from "../../../api/projectsApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useSession } from "../../../session/sessionContext";
import { useLoad, type LoadHandle } from "../../../shared/loading/useLoad";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import Chip from "../../../ui/feedback/Chip";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import Field from "../../../ui/forms/Field";
import Section from "../../../ui/forms/Section";
import ConfirmAction from "../../../ui/overlays/ConfirmAction";
import { FORM_COMPACT_CONTROL_CLASS, FORM_CONTROL_CLASS } from "../../../ui/styles/formStyles";
import AddMemberField from "./AddMemberField";
import CurationCell from "./CurationCell";
import CurationEditor from "./CurationEditor";
import { curationChanges, curationSummary, ownKindWide } from "./curationSummary";

interface MembersSectionProps {
  projectId: string;
  /** Everyone with access; the settings page reads it again on every permission change. */
  people: LoadHandle<readonly PersonAccess[]>;
  /** The groups an invitation from here may name, read again with every group change. */
  invitationGroups: LoadHandle<readonly Group[]>;
  /** Preselected in the field that adds and invites (ST-1). */
  newMemberRole: ProjectRole;
  curatableKinds: readonly string[];
  permitted: ReadonlySet<PermittedAction>;
  /** A role, membership or curation changed here: what everyone may do changed. */
  onChanged: () => void;
}

/** Above this many people, a field narrows the table. */
const FILTER_FROM = 8;

/** What the project's rules give a person beyond their role, as the server says. */
const RULED_ACTIONS: readonly PermittedAction[] = ["make_release", "use_server_keys"];

/**
 * Everyone with a role in the project, by their own membership or a group's, in one table
 * (F133), as GitLab's members list shows each role and where it comes from: the role, what
 * they curate and what the project's rules give them, all as the server says. Who may
 * manage members changes own roles in place, removes members and adds people in one field
 * (F15); the last project administrator can neither leave nor step down (F12). Who may manage
 * curators sets what a member curates. Everyone else sees their own access and whom to ask.
 */
export default function MembersSection({ projectId, people: peopleRead, invitationGroups, newMemberRole, curatableKinds, permitted, onChanged }: MembersSectionProps) {
  const { t } = useTranslation();
  const { state: people, reload: reloadPeople } = peopleRead;
  const loadAssignments = useCallback((signal: AbortSignal) => listCuratorAssignments(projectId, signal), [projectId]);
  const { state: assignments, reload: reloadAssignments, refresh: refreshAssignments } = useLoad(loadAssignments);
  const [filter, setFilter] = useState("");
  const mayManageMembers = permitted.has("manage_members");
  // Refreshing keeps the table, and any open curation editor, in place.
  const refresh = () => { refreshAssignments(); onChanged(); };

  return (
    <Section title={t("projects.settings.members.title")}>
      <LoadStatus state={people} loadingLabel={t("common.loading")} onRetry={reloadPeople} />
      <LoadStatus state={assignments} loadingLabel={t("common.loading")} onRetry={reloadAssignments} />
      {people.status === "loaded" && assignments.status === "loaded" ? (
        <>
          {mayManageMembers ? null : <OwnAccess people={people.value} />}
          {people.value.length > FILTER_FROM ? (
            <Field label={t("projects.settings.members.filter")} labelHidden={true}>
              {(control) => (
                <input {...control} type="search" className={FORM_CONTROL_CLASS} placeholder={t("projects.settings.members.filter")} value={filter} onChange={(event) => { setFilter(event.target.value); }} />
              )}
            </Field>
          ) : null}
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="app-text-muted text-xs">
                <th scope="col" className="py-1 pr-3 font-semibold">{t("projects.settings.members.person")}</th>
                <th scope="col" className="py-1 pr-3 font-semibold">{t("projects.settings.members.role")}</th>
                <th scope="col" className="py-1 pr-3 font-semibold">{t("projects.settings.members.curates")}</th>
                <th scope="col" className="py-1 pr-3 font-semibold">{t("projects.settings.members.can")}</th>
                <th scope="col" className="py-1 font-semibold"><span className="sr-only">{t("projects.settings.members.actions")}</span></th>
              </tr>
            </thead>
            <tbody className="app-divide-y">
              {matching(people.value, filter).map((person) => (
                <PersonRow key={person.userId} projectId={projectId} person={person} assignments={assignments.value} curatableKinds={curatableKinds} permitted={permitted} onChanged={refresh} />
              ))}
            </tbody>
          </table>
        </>
      ) : null}
      {mayManageMembers ? <AddMemberField projectId={projectId} initialRole={newMemberRole} offeredGroups={invitationGroups} onAdded={refresh} /> : null}
    </Section>
  );
}

function matching(people: readonly PersonAccess[], filter: string): readonly PersonAccess[] {
  const wanted = filter.trim().toLocaleLowerCase();
  if (wanted === "") return people;
  return people.filter((person) => person.displayName.toLocaleLowerCase().includes(wanted) || person.email.toLocaleLowerCase().includes(wanted));
}

/** Someone who can't manage people sees their own access, and whom to ask to change it. */
function OwnAccess({ people }: { people: readonly PersonAccess[] }) {
  const { t } = useTranslation();
  const { session } = useSession();
  const userId = session.status === "signedIn" ? session.session.account.userId : null;
  const own = people.find((person) => person.userId === userId);
  const managers = people.filter((person) => person.userId !== userId && person.actions.has("manage_members")).map((person) => person.displayName);
  if (own === undefined) return null;
  return (
    <p className="text-sm">
      {t("projects.settings.members.yourRole", { role: t(`permissionHistory.roles.${own.role}`) })}
      {managers.length > 0 ? ` ${t("projects.settings.members.askToChange", { names: managers.join(", ") })}` : ""}
    </p>
  );
}

interface PersonRowProps {
  projectId: string;
  person: PersonAccess;
  assignments: readonly CuratorAssignment[];
  curatableKinds: readonly string[];
  permitted: ReadonlySet<PermittedAction>;
  onChanged: () => void;
}

function PersonRow({ projectId, person, assignments, curatableKinds, permitted, onChanged }: PersonRowProps) {
  const { t } = useTranslation();
  const lastAdministratorHintId = useId();
  const keptBy = person.lastProjectAdministrator ? lastAdministratorHintId : undefined;
  const [open, setOpen] = useState<"curation" | "remove" | null>(null);
  const roleChange = useSubmission();
  const changeRole = (role: ProjectRole) => {
    roleChange.submit(async () => {
      await changeMemberRole(projectId, person.userId, role);
      onChanged();
    });
  };
  const member = person.ownRole !== null;
  const throughGroups = new Map(person.sources.flatMap((source) => source.curatedKinds.map((kind) => [kind, source.name] as const)));
  const ruled = RULED_ACTIONS.filter((action) => person.actions.has(action));

  return (
    <Fragment>
      <tr className="align-top">
        <td className="py-2 pr-3">
          <p className="font-semibold">{person.displayName}</p>
          <p className="app-text-muted break-all text-xs">{person.email}</p>
          {person.accountState === "active" ? null : <Chip>{t(`administration.accounts.states.${person.accountState}`)}</Chip>}
        </td>
        <td className="py-2 pr-3">
          {member && permitted.has("manage_members") ? (
            <Field label={t("projects.settings.members.roleOf", { name: person.displayName })} labelHidden={true}>
              {(control) => (
                <select {...control} aria-describedby={keptBy} className={FORM_COMPACT_CONTROL_CLASS} value={person.ownRole ?? undefined} disabled={roleChange.state.status === "submitting"}
                  onChange={(event) => { changeRole(event.target.value as ProjectRole); }}>
                  {PROJECT_ROLE_CHOICES.map((role) => (
                    <option key={role} value={role} disabled={person.lastProjectAdministrator && role !== person.ownRole}>{t(`permissionHistory.roles.${role}`)}</option>
                  ))}
                </select>
              )}
            </Field>
          ) : (
            <Chip>{t(`permissionHistory.roles.${person.role}`)}</Chip>
          )}
          {person.sources.flatMap(({ groupId, name, role }) => (role === null ? [] : [
            <p key={groupId} className="app-text-muted mt-1 text-xs">
              {t("projects.settings.members.throughGroup", { group: name, role: t(`permissionHistory.roles.${role}`) })}
            </p>,
          ]))}
          {permitted.has("manage_members") && person.lastProjectAdministrator ? (
            <p id={lastAdministratorHintId} className="app-text-muted mt-1 text-xs">{t("projects.settings.members.lastAdministrator")}</p>
          ) : null}
          {roleChange.state.status === "failed" ? <ErrorNotice error={roleChange.state.error} /> : null}
        </td>
        <td className="py-2 pr-3">
          <CurationCell summary={curationSummary(person.curatedKinds, person.singleItemCurations, curatableKinds)} />
        </td>
        <td className="py-2 pr-3">
          <div className="flex flex-wrap gap-1">
            {ruled.map((action) => <Chip key={action}>{t(`projects.settings.members.ruled.${action}`)}</Chip>)}
          </div>
        </td>
        <td className="whitespace-nowrap py-2 text-right">
          {member && permitted.has("manage_curators") ? (
            <AppButton variant="ghost" size="sm" aria-expanded={open === "curation"} onClick={() => { setOpen(open === "curation" ? null : "curation"); }}>{t("projects.settings.curation.edit")}</AppButton>
          ) : null}
          {member && permitted.has("manage_members") ? (
            <AppButton variant="ghost" size="sm" disabled={person.lastProjectAdministrator} aria-describedby={keptBy} onClick={() => { setOpen("remove"); }}>{t("projects.settings.members.remove")}</AppButton>
          ) : null}
        </td>
        {open === "remove" ? (
          <ConfirmAction
            title={t("projects.settings.members.removeTitle", { name: person.displayName })}
            confirmLabel={t("projects.settings.members.remove")}
            tone="danger"
            onConfirm={async () => { await removeProjectMember(projectId, person.userId); onChanged(); }}
            onClose={() => { setOpen(null); }}
          >
            <p>{t(person.sources.some((source) => source.role !== null) ? "projects.settings.members.removeKeepsGroups" : "projects.settings.members.removeExplained")}</p>
          </ConfirmAction>
        ) : null}
      </tr>
      {open === "curation" ? (
        <tr>
          <td colSpan={5} className="pb-3">
            <CurationEditor
              title={t("projects.settings.curation.editorTitle", { name: person.displayName })}
              curatableKinds={curatableKinds}
              initial={ownKindWide(assignments, person.userId)}
              throughGroups={throughGroups}
              singleItems={person.singleItemCurations}
              onSave={async (wanted) => {
                const changes = curationChanges(assignments, person.userId, wanted);
                await Promise.all([
                  ...changes.add.map((kind) => assignKindCurator(projectId, person.userId, kind)),
                  ...changes.remove.map((assignment) => removeCuratorAssignment(projectId, assignment.assignmentId)),
                ]);
              }}
              onSaved={onChanged}
              onClose={() => { setOpen(null); }}
            />
          </td>
        </tr>
      ) : null}
    </Fragment>
  );
}
