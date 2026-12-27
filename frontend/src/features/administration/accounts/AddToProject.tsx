import { useCallback, useId, useState } from "react";
import { useTranslation } from "react-i18next";
import { readAccessList, readPersonPanel } from "../../../api/access/accessApi";
import { overviewDecision } from "../../../api/projectsApi";
import { readProjectSettings } from "../../../api/settingsApi";
import { useProjectList } from "../../../projects/projectContext";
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
  useAccessChanges,
  useNoGroupReason,
  type AccessChange,
} from "../../access";

interface AddToProjectProps {
  person: { readonly userId: string; readonly name: string };
  /** The dialog was closed with nothing added. */
  onCancel: () => void;
}

/**
 * Administration › Accounts › Add to project… (F127; accounts.md GS-3 to GS-5): puts an existing
 * account into one of a project's own groups, as Project › Access › Add people does, at once and
 * with Undo. The projects are those the viewer sees; a chosen one first answers whether they may
 * manage its people, and says why not in place of its groups. The groups offered are those the
 * server would let the viewer put this person into. It starts at the project's new-member group;
 * for someone in a group there already, at none. Once added, the dialog is gone and its Undo stays;
 * a host mounts it anew for each opening.
 */
export default function AddToProject({ person, onCancel }: AddToProjectProps) {
  const { t, i18n } = useTranslation();
  const formId = useId();
  const { projects, reloadProjects, mayChoose, readOverview, decisionsRevision, decisionsChanged } = useProjectList();
  const [open, setOpen] = useState(true);
  const [projectId, setProjectId] = useState("");
  const [picked, setPicked] = useState({ projectId: "", groupId: "" });
  // Nothing the page shows follows a project's groups: a change is read back once it is written.
  const [readBack, setReadBack] = useState({});
  const changes = useAccessChanges(
    useCallback(() => {
      setReadBack({});
    }, []),
    readBack,
  );
  const revision = decisionsRevision(projectId);
  const load = useCallback(
    async (signal: AbortSignal) => {
      if (!open || projectId === "") return null;
      const managing = overviewDecision(await readOverview(projectId, revision, signal), "manage_members");
      // Refused, no group of the project is read or named.
      if (managing.refusal !== null) return { managing, here: null };
      const [list, settings, panel] = await Promise.all([
        readAccessList(projectId, signal),
        readProjectSettings(projectId, signal),
        readPersonPanel(projectId, person.userId, signal),
      ]);
      return { managing, here: { list, newMemberGroup: settings.rules.newMemberGroup, panel } };
    },
    [open, projectId, revision, readOverview, person.userId],
  );
  const { state, reload } = useLoad(load);
  const loaded = state.status === "loaded" ? state.value : null;
  const here = loaded?.here ?? null;
  const own = here === null ? [] : here.list.groups.filter((group) => group.projectId === projectId);
  const offered = own.filter((group) => here?.panel.groupChanges.addable.includes(group.groupId));
  const reaching = here?.list.people.find((listed) => listed.userId === person.userId)?.groupIds ?? [];
  const inEvery = own.every((group) => reaching.includes(group.groupId));
  const signsIn = here?.panel.person.active ?? true;
  const noGroup = useNoGroupReason(projectId, here !== null && offered.length === 0 && signsIn && !inEvery);

  const listed = projects.status === "loaded" ? projects.value.filter(mayChoose) : [];
  const projectName = listed.find((project) => project.projectId === projectId)?.name ?? "";
  const asked = here === null ? undefined : newMemberGroupId(own, here.newMemberGroup);
  const starts =
    offered.find((group) => group.groupId === asked) ??
    (reaching.length === 0 ? defaultGroupForNewMembers(offered, asked) : undefined);
  const pickedHere = picked.projectId === projectId ? picked.groupId : "";
  const chosen = offered.find((group) => group.groupId === pickedHere) ?? starts;
  const namer = here === null ? null : groupNamer(t, here.list, here.panel.namedGroups);

  const add = () => {
    if (chosen === undefined || namer === null) return;
    const group = { groupId: chosen.groupId, name: `${namer.name(chosen.groupId)} (${projectName})` };
    // Written or refused, who may do what there may have changed: this dialog and the project's other pages
    // in the window read it again.
    const announced = (change: AccessChange, then?: () => void): AccessChange => ({
      ...change,
      apply: async (reason) => {
        await change.apply(reason).finally(() => {
          decisionsChanged(projectId);
        });
        then?.();
      },
    });
    const added = memberAdded(t, group, person);
    const undone = added.inverse === null ? null : announced(added.inverse);
    const closing = announced(added, () => {
      setOpen(false);
    });
    changes.run({ ...closing, inverse: undone });
  };

  if (!open) return changes.feedback;
  return (
    <ModalShell
      title={t("administration.accounts.addToProjectTitle", { name: person.name })}
      onClose={onCancel}
      closeDisabled={changes.busy}
      size="md"
      zIndexClassName="z-[60]"
      footer={
        <div className="flex justify-end gap-2">
          <AppButton variant="secondary" size="sm" disabled={changes.busy} onClick={onCancel}>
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
      <form
        id={formId}
        className="space-y-3 text-sm"
        onSubmit={(event) => {
          event.preventDefault();
          add();
        }}
      >
        {projects.status !== "loaded" ? (
          <LoadStatus state={projects} loadingLabel={t("common.loading")} onRetry={reloadProjects} compact={true} />
        ) : listed.length === 0 ? (
          <EmptyState size="small">{t("administration.accounts.noProjects")}</EmptyState>
        ) : (
          <Field label={t("administration.accounts.project")}>
            {(control) => (
              <select
                {...control}
                className={FORM_SELECT_CLASS}
                value={projectId}
                disabled={changes.busy}
                onChange={(event) => {
                  setProjectId(event.target.value);
                }}
              >
                {projectId === "" ? <option value="">{t("administration.accounts.chooseProject")}</option> : null}
                {listed.map((project) => (
                  <option key={project.projectId} value={project.projectId}>
                    {project.name}
                  </option>
                ))}
              </select>
            )}
          </Field>
        )}
        <LoadStatus state={state} loadingLabel={t("common.loading")} onRetry={reload} compact={true} />
        {loaded === null || state.status !== "loaded" ? null : (
          <BlockedState decision={loaded.managing}>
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
                  <>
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
                  </>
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
        {changes.feedback}
      </form>
    </ModalShell>
  );
}
