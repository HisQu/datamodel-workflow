import { useCallback, useId, useState } from "react";
import { useTranslation } from "react-i18next";
import { readAccessList, readPersonPanel } from "../../../api/access/accessApi";
import { readProjectSettings } from "../../../api/settingsApi";
import { chosenProjectDecision, useProjectList, useProjects } from "../../../projects/projectContext";
import ProjectScopeProvider from "../../../projects/ProjectScopeProvider";
import { useLoad } from "../../../shared/loading/useLoad";
import AppButton from "../../../ui/buttons/AppButton";
import BlockedState, { RefusalWords } from "../../../ui/feedback/BlockedState";
import EmptyState from "../../../ui/feedback/EmptyState";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import Field from "../../../ui/forms/Field";
import ModalShell from "../../../ui/overlays/ModalShell";
import { FORM_HELP_TEXT_CLASS, FORM_SELECT_CLASS } from "../../../ui/styles/formStyles";
import {
  defaultGroupForNewMembers,
  groupNamer,
  memberAdded,
  newMemberGroupId,
  StartsElsewhere,
  useNoGroupReason,
  type AccessChange,
  type AccessChanges,
} from "../../access";

interface AddToProjectProps {
  person: { readonly userId: string; readonly name: string };
  /** The page's changes: they outlive the dialog, and with them Undo and what it answers. */
  changes: AccessChanges;
  /** Closed, by the person or because the account was added. */
  onClose: () => void;
}

/**
 * Administration › Accounts › Add to project… (F127; accounts.md GS-3 to GS-5): puts an existing
 * account into one of a project's own groups, as Project › Access › Add people does, at once and
 * with Undo. The projects are those the viewer sees. The dialog stands in the scope of the chosen
 * one, so it follows the window's newest answer about it: whether the viewer may manage its people,
 * with why not in place of its groups, and that it is out of reach. The groups offered are those the
 * server would let the viewer put this person into. It starts at the project's new-member group;
 * for someone in a group there already, at none.
 */
export default function AddToProject(props: AddToProjectProps) {
  const [projectId, setProjectId] = useState<string | null>(null);
  const { decisionsChanged } = useProjectList();
  const { clear } = props.changes;
  const choose = (chosen: string) => {
    // Asked anew: the window may hold an older decision. A refusal said so far is about another project.
    decisionsChanged(chosen);
    clear();
    setProjectId(chosen);
  };
  return (
    <ProjectScopeProvider projectId={projectId} outOfReach={null}>
      <Dialog {...props} onChooseProject={choose} />
    </ProjectScopeProvider>
  );
}

function Dialog({
  person,
  changes,
  onClose,
  onChooseProject,
}: AddToProjectProps & { onChooseProject: (projectId: string) => void }) {
  const { t, i18n } = useTranslation();
  const formId = useId();
  const scope = useProjects();
  const { projects, selectedProject, refreshSelectedProject } = scope;
  const { decisionsRevision, decisionsChanged } = useProjectList();
  const projectId = scope.selectedProjectId ?? "";
  const listed = projects.status === "loaded" ? projects.value.filter(scope.mayChoose) : [];
  const project = listed.find((candidate) => candidate.projectId === projectId);
  const managing = chosenProjectDecision(scope, "manage_members");
  const revision = decisionsRevision(projectId);
  // Refused, or out of reach meanwhile (the scope serves no decision then): no group of it is read or named.
  const mayRead = managing.refusal === null;
  const load = useCallback(
    async (signal: AbortSignal) => {
      if (!mayRead) return null;
      const [list, settings, panel] = await Promise.all([
        readAccessList(projectId, signal),
        readProjectSettings(projectId, signal),
        readPersonPanel(projectId, person.userId, signal),
      ]);
      return { revision, list, newMemberGroup: settings.rules.newMemberGroup, panel };
    },
    [mayRead, projectId, revision, person.userId],
  );
  // Who may do what there changed, here or elsewhere in the window: groups offered before are none now.
  const { state, reload } = useLoad(load);
  const here = state.status === "loaded" ? state.value : null;
  const [picked, setPicked] = useState({ projectId: "", groupId: "" });
  const own = here === null ? [] : here.list.groups.filter((group) => group.projectId === projectId);
  const offered = own.filter((group) => here?.panel.groupChanges.addable.includes(group.groupId));
  const reaching = here?.list.people.find((listed) => listed.userId === person.userId)?.groupIds ?? [];
  const inEvery = own.every((group) => reaching.includes(group.groupId));
  const signsIn = here?.panel.person.active ?? true;
  const noGroup = useNoGroupReason(projectId, here !== null && offered.length === 0 && signsIn && !inEvery);

  const asked = here === null ? undefined : newMemberGroupId(own, here.newMemberGroup);
  // A newcomer's start is for a newcomer: whoever is in a group there already is given another only by hand.
  const starts = reaching.length === 0 ? defaultGroupForNewMembers(offered, asked) : undefined;
  const pickedHere = picked.projectId === projectId ? picked.groupId : "";
  const chosen = project === undefined ? undefined : (offered.find((group) => group.groupId === pickedHere) ?? starts);
  const namer = here === null ? null : groupNamer(t, here.list, here.panel.namedGroups);

  const add = () => {
    if (chosen === undefined || namer === null || project === undefined) return;
    // Written or refused, who may do what there may have changed: its pages in the window read it again.
    const announced = (change: AccessChange, then?: () => void): AccessChange => ({
      ...change,
      apply: async (reason) => {
        await change.apply(reason).finally(() => {
          decisionsChanged(projectId);
        });
        then?.();
      },
    });
    const group = { groupId: chosen.groupId, name: `${namer.name(chosen.groupId)} (${project.name})` };
    const added = memberAdded(t, group, person);
    changes.run({
      ...announced(added, onClose),
      inverse: added.inverse === null ? null : announced(added.inverse),
    });
  };

  return (
    <ModalShell
      title={t("administration.accounts.addToProjectTitle", { name: person.name })}
      onClose={onClose}
      closeDisabled={changes.busy}
      size="md"
      zIndexClassName="z-[60]"
      footer={
        <div className="flex justify-end gap-2">
          <AppButton variant="secondary" size="sm" disabled={changes.busy} onClick={onClose}>
            {t("common.cancel")}
          </AppButton>
          <AppButton
            type="submit"
            form={formId}
            variant="primary"
            size="sm"
            disabled={changes.busy || chosen === undefined}
          >
            {t("access.add")}
          </AppButton>
        </div>
      }
    >
      <div className="space-y-3 text-sm">
        {projects.status !== "loaded" ? (
          <LoadStatus
            state={projects}
            loadingLabel={t("common.loading")}
            onRetry={scope.reloadProjects}
            compact={true}
          />
        ) : listed.length === 0 ? (
          <EmptyState size="small">{t("administration.accounts.noProjects")}</EmptyState>
        ) : (
          <Field label={t("projects.menu.label")}>
            {(control) => (
              <select
                {...control}
                className={FORM_SELECT_CLASS}
                value={project === undefined ? "" : projectId}
                disabled={changes.busy}
                onChange={(event) => {
                  onChooseProject(event.target.value);
                }}
              >
                {project === undefined ? <option value="">{t("projects.menu.choose")}</option> : null}
                {listed.map((project) => (
                  <option key={project.projectId} value={project.projectId}>
                    {project.name}
                  </option>
                ))}
              </select>
            )}
          </Field>
        )}
        {selectedProject === null ? null : projects.status === "loaded" && project === undefined ? (
          <p>{t("projects.outOfReach.title")}</p>
        ) : selectedProject.status !== "loaded" ? (
          <LoadStatus
            state={selectedProject}
            loadingLabel={t("common.loading")}
            onRetry={refreshSelectedProject}
            compact={true}
          />
        ) : (
          <BlockedState decision={managing}>
            <LoadStatus state={state} loadingLabel={t("common.loading")} onRetry={reload} compact={true} />
            {namer === null ? null : (
              <>
                {reaching.length === 0 || inEvery ? null : (
                  <p className={FORM_HELP_TEXT_CLASS}>
                    {t("administration.accounts.alreadyIn", {
                      name: person.name,
                      groups: new Intl.ListFormat(i18n.resolvedLanguage, { type: "conjunction" }).format(
                        reaching.map((groupId) => namer.name(groupId)),
                      ),
                    })}
                  </p>
                )}
                {offered.length > 0 ? (
                  // Around the group alone: a refusal may bring a form of its own, to ask for access.
                  <form
                    id={formId}
                    onSubmit={(event) => {
                      event.preventDefault();
                      add();
                    }}
                  >
                    <Field label={t("access.group")}>
                      {(control) => (
                        <select
                          {...control}
                          className={FORM_SELECT_CLASS}
                          value={chosen?.groupId ?? ""}
                          disabled={changes.busy}
                          onChange={(event) => {
                            setPicked({ projectId, groupId: event.target.value });
                          }}
                        >
                          {chosen === undefined ? <option value="">{t("projects.members.add.noGroup")}</option> : null}
                          {offered.map((group) => (
                            <option key={group.groupId} value={group.groupId}>
                              {namer.name(group.groupId)}
                            </option>
                          ))}
                        </select>
                      )}
                    </Field>
                    {pickedHere === "" && reaching.length === 0 ? (
                      <StartsElsewhere asked={asked} offered={offered} namer={namer} />
                    ) : null}
                  </form>
                ) : !signsIn ? (
                  <p>{t("administration.accounts.cannotSignIn", { name: person.name })}</p>
                ) : inEvery ? (
                  <p>{t("administration.accounts.inEveryGroup", { name: person.name })}</p>
                ) : (
                  <RefusalWords need={noGroup.need} who={noGroup.who} />
                )}
              </>
            )}
          </BlockedState>
        )}
        {/* What a refused Add says is about its project: gone with it. */}
        {project === undefined ? null : changes.feedback}
      </div>
    </ModalShell>
  );
}
