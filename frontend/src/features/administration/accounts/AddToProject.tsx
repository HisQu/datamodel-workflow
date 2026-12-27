import { useCallback, useEffect, useId, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { readAccessList, readPersonPanel } from "../../../api/access/accessApi";
import { overviewDecision } from "../../../api/projectsApi";
import { readProjectSettings } from "../../../api/settingsApi";
import { toUiError, type UiError } from "../../../errors/uiError";
import { useProjectList } from "../../../projects/projectContext";
import { isProjectRefusal } from "../../../projects/projectBelief";
import { useLoad } from "../../../shared/loading/useLoad";
import AppButton from "../../../ui/buttons/AppButton";
import BlockedState, { RefusalWords } from "../../../ui/feedback/BlockedState";
import EmptyState from "../../../ui/feedback/EmptyState";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import StatusMessage from "../../../ui/feedback/StatusMessage";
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

/** How a write ended; a server that failed may have written it all the same. */
type Ending = "done" | "refused" | "unknown";
const endingOf = (error: UiError): Ending =>
  error.kind === "problem" && error.problem.status < 500 ? "refused" : "unknown";

interface AddToProjectProps {
  person: { readonly userId: string; readonly name: string };
  /** The page's changes: no other adding starts while one is written, an Undo included. */
  changes: AccessChanges;
  /** Whether the dialog shows; closed, what it wrote and its Undo do. */
  open: boolean;
  /** Closed, by the person or because the account was added. */
  onClose: () => void;
}

/**
 * Administration › Accounts › Add to project… (F127; accounts.md GS-3 to GS-5): puts an existing
 * account into one of a project's own groups, as Project › Access › Add people does, at once and
 * with Undo. The projects are those the viewer sees; a chosen one first answers whether they may
 * manage its people, with why not in place of its groups. The groups offered are those the server
 * would let the viewer put this person into. It starts at the project's new-member group; for
 * someone in a group there already, at none.
 *
 * An answer counts only for the moment it was asked at, the project's reach and decisions revision
 * in this window (`useProjectList`): once either turns, nothing older is offered. Only a project known
 * to be in reach is named, with its groups, Undo and refusals; while that is unknown they wait, and out
 * of reach they are forgotten, after closing too, and how the latest write ended is told without them.
 */
export default function AddToProject({ person, changes, open, onClose }: AddToProjectProps) {
  const { t, i18n } = useTranslation();
  const formId = useId();
  const { projects, reloadProjects, mayChoose, readOverview, decisionsRevision, decisionsChanged } = useProjectList();
  const { busy, clear } = changes;
  const [projectId, setProjectId] = useState("");
  const [picked, setPicked] = useState({ projectId: "", groupId: "" });
  // How the latest write ended: said in place of its notice, which names the project, once that is out of reach.
  const [ending, setEnding] = useState<Ending | null>(null);
  // A read of its groups was refused: whether the project is still in reach is asked again, once.
  const [doubted, setDoubted] = useState(false);
  const askedAgain = useRef(false);
  const listed = projects.status === "loaded" ? projects.value.filter(mayChoose) : [];
  const project = listed.find((candidate) => candidate.projectId === projectId);
  const isListed = project !== undefined;
  const outOfReach = projectId !== "" && projects.status === "loaded" && !isListed;
  const inReach = isListed && !doubted;
  useEffect(() => {
    if (outOfReach && !busy) clear();
  }, [outOfReach, busy, clear]);

  const revision = decisionsRevision(projectId);
  const load = useCallback(
    async (signal: AbortSignal) => {
      if (!open || !isListed) return null;
      const managing = overviewDecision(await readOverview(projectId, revision, signal), "manage_members");
      setDoubted(false);
      // Refused, no group of the project is read or named.
      if (managing.refusal !== null) return { managing, here: null };
      const [list, settings, panel] = await Promise.all([
        readAccessList(projectId, signal),
        readProjectSettings(projectId, signal),
        readPersonPanel(projectId, person.userId, signal),
      ]).catch((refusal: unknown) => {
        if (isProjectRefusal(toUiError(refusal)) && !askedAgain.current) {
          askedAgain.current = true;
          setDoubted(true);
          decisionsChanged(projectId);
        }
        throw refusal;
      });
      askedAgain.current = false;
      return { managing, here: { list, newMemberGroup: settings.rules.newMemberGroup, panel } };
    },
    [open, isListed, projectId, revision, readOverview, decisionsChanged, person.userId],
  );
  const { state, reload } = useLoad(load);
  const answer = state.status === "loaded" ? state.value : null;
  const here = answer?.here ?? null;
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
  const chosen = offered.find((group) => group.groupId === pickedHere) ?? starts;
  const namer = here === null ? null : groupNamer(t, here.list, here.panel.namedGroups);

  const add = () => {
    if (chosen === undefined || namer === null || project === undefined) return;
    // Written or refused, who may do what there may have changed: its pages in the window read it again.
    const announced = (change: AccessChange, then?: () => void): AccessChange => ({
      ...change,
      apply: async (reason) => {
        // Until this one is answered, how the one before it ended says nothing.
        setEnding(null);
        try {
          await change.apply(reason);
          setEnding("done");
        } catch (failure) {
          setEnding(endingOf(toUiError(failure)));
          throw failure;
        } finally {
          decisionsChanged(projectId);
        }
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

  const told = inReach ? (
    changes.feedback
  ) : outOfReach && ending !== null ? (
    <StatusMessage tone="info">{t(`administration.accounts.untold.${ending}`, { name: person.name })}</StatusMessage>
  ) : null;
  if (!open) return told;
  const cancel = () => {
    clear();
    setEnding(null);
    onClose();
  };
  return (
    <ModalShell
      title={t("administration.accounts.addToProjectTitle", { name: person.name })}
      onClose={cancel}
      closeDisabled={busy}
      size="md"
      zIndexClassName="z-[60]"
      footer={
        <div className="flex justify-end gap-2">
          <AppButton variant="secondary" size="sm" disabled={busy} onClick={cancel}>
            {t("common.cancel")}
          </AppButton>
          <AppButton type="submit" form={formId} variant="primary" size="sm" disabled={busy || chosen === undefined}>
            {t("access.add")}
          </AppButton>
        </div>
      }
    >
      <div className="space-y-3 text-sm">
        {projects.status !== "loaded" ? (
          <LoadStatus state={projects} loadingLabel={t("common.loading")} onRetry={reloadProjects} compact={true} />
        ) : listed.length === 0 ? (
          <EmptyState size="small">{t("administration.accounts.noProjects")}</EmptyState>
        ) : (
          <Field label={t("projects.menu.label")}>
            {(control) => (
              <select
                {...control}
                className={FORM_SELECT_CLASS}
                value={inReach ? projectId : ""}
                disabled={busy}
                onChange={(event) => {
                  // Asked anew: the window may hold an older decision. A refusal said so far was another project's.
                  decisionsChanged(event.target.value);
                  clear();
                  setEnding(null);
                  setDoubted(false);
                  askedAgain.current = false;
                  setProjectId(event.target.value);
                }}
              >
                {!inReach ? <option value="">{t("projects.menu.choose")}</option> : null}
                {(doubted ? listed.filter((other) => other !== project) : listed).map((project) => (
                  <option key={project.projectId} value={project.projectId}>
                    {project.name}
                  </option>
                ))}
              </select>
            )}
          </Field>
        )}
        {outOfReach && ending === null ? <p>{t("projects.outOfReach.title")}</p> : null}
        {isListed && state.status !== "loaded" ? (
          <LoadStatus state={state} loadingLabel={t("common.loading")} onRetry={reload} compact={true} />
        ) : null}
        {answer === null ? null : (
          <BlockedState decision={answer.managing}>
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
                          disabled={busy}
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
        {told}
      </div>
    </ModalShell>
  );
}
