import type { TFunction } from "i18next";
import { useCallback, useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate, useSearchParams } from "react-router";
import { deleteGroup, readAccessList } from "../../../api/access/accessApi";
import type { AccessList, AccountSuggestion, ListedGroup } from "../../../api/access/accessModel";
import { overviewDecision } from "../../../api/projectsApi";
import {
  exclusionChange,
  GroupList,
  groupNamer,
  JoinLinks,
  memberAdded,
  NewGroupDialog,
  OpenInvitations,
  PeopleList,
  PersonPanel,
  RequestsToDecide,
  defaultGroupForNewMembers,
  managesPeople,
  StartsElsewhere,
  newMemberGroupId,
  useAccessChanges,
  useGivableGroups,
  useNoGroupReason,
  type AccessChange,
  type GroupNamer,
} from "../../../features/access";
import { ACCESS_PERSON_PARAMETER, appPaths } from "../../../shared/routing/appPaths";
import { useLoad, type LoadState } from "../../../shared/loading/useLoad";
import AppButton from "../../../ui/buttons/AppButton";
import { RefusalWords } from "../../../ui/feedback/BlockedState";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import SegmentedControl from "../../../ui/navigation/SegmentedControl";
import ConfirmAction from "../../../ui/overlays/ConfirmAction";
import type { MenuItem } from "../../../ui/overlays/MenuButton";
import { classNames } from "../../../ui/styles/classNames";
import AddMemberField from "../members/AddMemberField";
import { useProjectSettings } from "../projectSettingsContext";
import GroupDeletionWords from "./GroupDeletionWords";
import NewGroupButton from "./NewGroupButton";
import NewMemberGroupSetting from "./NewMemberGroupSetting";

/**
 * Project › Access (redesign R3-3 `access`, accounts.md GS-1 to GS-8): the requests one may
 * grant on top, the group new members join (GS-5), the project's join links and the invitations
 * still open into it, then the project's groups in their order beside its people; one click on a
 * person opens their access panel. On a narrow screen a Groups / People switch keeps both in one column (PV3-7).
 */
export default function ProjectAccessPage() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const { overview, settings, permissionsChanged, settingsChanged } = useProjectSettings();
  const projectId = overview.project.projectId;
  const [params, setParams] = useSearchParams();
  const personId = params.get(ACCESS_PERSON_PARAMETER);
  const load = useCallback((signal: AbortSignal) => readAccessList(projectId, signal), [projectId]);
  const { state, reload, refresh } = useLoad(load);
  const changed = useCallback(() => {
    refresh();
    permissionsChanged();
  }, [refresh, permissionsChanged]);
  const changes = useAccessChanges(changed, state);
  // On a narrow screen one column shows: People whenever a person's panel is open, by a click or by the address.
  const [narrowView, setNarrowView] = useState<"groups" | "people">(personId === null ? "groups" : "people");
  const [shownPerson, setShownPerson] = useState(personId);
  if (shownPerson !== personId) {
    setShownPerson(personId);
    if (personId !== null) setNarrowView("people");
  }
  const [creating, setCreating] = useState(false);
  const [adding, setAdding] = useState(false);
  const [invitationsSent, setInvitationsSent] = useState(0);
  const [deleting, setDeleting] = useState<ListedGroup | null>(null);
  // Who may give which group, asked once for Add people and a new join link (walk 6 of 17 Nov).
  const loaded = state.status === "loaded" ? state.value : null;
  const { state: givable } = useGivableGroups(projectId, loaded);
  // Every group whose members the server lets the viewer change: the project's own, then the installation groups it includes.
  const addable =
    loaded === null
      ? []
      : [
          ...loaded.groups.filter((group) => group.projectId !== null),
          ...loaded.groups.filter((group) => group.projectId === null),
        ].filter((group) => group.membersManageable);
  const givesNone = loaded !== null && givable.status === "loaded" && givable.value.length === 0;
  const addsNone = givesNone && addable.every((group) => group.projectId !== null);
  const noGroup = useNoGroupReason(projectId, givesNone);
  const noGroupLine = `${noGroup.need} ${noGroup.who}`.trim();

  if (state.status !== "loaded")
    return <LoadStatus state={state} loadingLabel={t("common.loading")} onRetry={reload} />;
  const list = state.value;
  const namer = groupNamer(t, list);
  const mayManage = managesPeople(list);
  const openPerson = (userId: string | null) => {
    setNarrowView("people");
    setParams(userId === null ? {} : { [ACCESS_PERSON_PARAMETER]: userId });
  };
  // One rule for both ways in: Add people and a new join link start at the project's new-member group.
  const preset = newMemberGroupId(
    list.groups.filter((group) => group.projectId === projectId),
    settings.rules.newMemberGroup,
  );

  return (
    <div className="space-y-4">
      <RequestsToDecide projectId={projectId} namer={namer} onGranted={changed} changing={changes.busy} />
      {/* Change rules is its own permission, apart from Manage people: the rule shows to all, editable by its decision. */}
      <NewMemberGroupSetting
        projectId={projectId}
        rules={settings.rules}
        list={list}
        namer={namer}
        changing={overviewDecision(overview, "manage_project_settings")}
        onChanged={settingsChanged}
      />
      {mayManage ? (
        <JoinLinks
          projectId={projectId}
          list={list}
          namer={namer}
          preset={preset}
          unavailable={givesNone ? noGroupLine : undefined}
        />
      ) : null}
      {mayManage ? <OpenInvitations projectId={projectId} namer={namer} sent={invitationsSent} /> : null}
      {/* Said once, on the page, for both unavailable buttons (walk 7 of 18 Nov: only their hover said it). */}
      {mayManage && givesNone ? <RefusalWords need={noGroup.need} who={noGroup.who} /> : null}
      <SegmentedControl<"groups" | "people">
        className="lg:hidden"
        label={t("access.view")}
        fill={true}
        selected={narrowView}
        options={[
          { key: "groups", label: t("access.groups") },
          { key: "people", label: t("access.people") },
        ]}
        onSelect={setNarrowView}
      />
      <div className="grid items-start gap-4 lg:grid-cols-2">
        <div className={classNames(narrowView === "people" && "hidden lg:block")}>
          <GroupList
            list={list}
            namer={namer}
            groupPath={(groupId) => appPaths.projectSettingsGroup(groupId)}
            changes={changes}
            action={
              mayManage ? (
                <NewGroupButton
                  list={list}
                  namer={namer}
                  changes={changes}
                  onNew={() => {
                    setCreating(true);
                  }}
                />
              ) : undefined
            }
            menuItems={(group) =>
              removalItems(
                t,
                group,
                list,
                namer,
                () => {
                  setDeleting(group);
                },
                (item) => {
                  changes.run(item);
                },
              )
            }
          />
        </div>
        <div className={classNames(narrowView === "groups" && "hidden lg:block")}>
          {personId === null ? (
            <PeopleList
              list={list}
              namer={namer}
              onOpen={openPerson}
              action={
                addable.length > 0 ? (
                  <AppButton
                    variant={addsNone ? "secondary" : "primary"}
                    size="sm"
                    aria-expanded={adding}
                    unavailable={addsNone ? noGroupLine : undefined}
                    onClick={() => {
                      setAdding(!adding);
                    }}
                  >
                    {t("access.addPeople")}
                  </AppButton>
                ) : undefined
              }
            >
              {adding ? (
                <div className="px-4 pb-3">
                  <AddPeopleField
                    givable={givable}
                    namer={namer}
                    addable={addable}
                    preset={preset}
                    onInvited={() => {
                      setInvitationsSent((count) => count + 1);
                    }}
                    onAdd={(groupId, person) => {
                      changes.run(
                        memberAdded(
                          t,
                          { groupId, name: namer.name(groupId) },
                          { userId: person.userId, name: person.displayName },
                        ),
                      );
                    }}
                  />
                </div>
              ) : null}
            </PeopleList>
          ) : (
            <PersonPanel
              key={personId}
              projectId={projectId}
              userId={personId}
              list={list}
              changes={changes}
              managingCurators={overviewDecision(overview, "manage_curators")}
              onClose={() => {
                openPerson(null);
              }}
            />
          )}
        </div>
      </div>
      {changes.feedback}
      {creating ? (
        <NewGroupDialog
          list={list}
          namer={namer}
          onClose={() => {
            setCreating(false);
          }}
          onCreated={(groupId) => {
            changed();
            void navigate(appPaths.projectSettingsGroup(groupId));
          }}
        />
      ) : null}
      {deleting === null ? null : (
        <ConfirmAction
          title={t("access.deleteTitle", { group: namer.name(deleting.groupId) })}
          confirmLabel={t("access.delete")}
          tone="danger"
          onConfirm={async () => {
            await deleteGroup(deleting.groupId);
            changed();
            settingsChanged();
          }}
          onClose={() => {
            setDeleting(null);
          }}
        >
          <GroupDeletionWords groupId={deleting.groupId} newMemberGroup={settings.rules.newMemberGroup} />
        </ConfirmAction>
      )}
    </div>
  );
}

interface AddPeopleFieldProps {
  /** The project's own groups the viewer may give (`useGivableGroups`). */
  givable: LoadState<readonly ListedGroup[]>;
  namer: GroupNamer;
  /** The groups whose members the viewer may change, the project's own first. */
  addable: readonly ListedGroup[];
  /** The project's new-member group. */
  preset: string | undefined;
  onAdd: (groupId: string, person: AccountSuggestion) => void;
  onInvited: () => void;
}

/**
 * Add people into the project's own groups the viewer may give a newcomer, as a new join link
 * offers them (walk 5 of 17 Nov: rank alone offered groups the server then refused), and the
 * included installation groups whose members they may change. It starts at the project's
 * new-member group where it is one of those, else at the least powerful, saying why. Both ask the
 * server which groups those are (`useGivableGroups`); where it fails to answer, the project's
 * groups are offered by rank with nothing preset. Where there is none, the button says why
 * instead of opening this. The server checks each addition.
 */
function AddPeopleField({ givable, namer, addable, preset, onAdd, onInvited }: AddPeopleFieldProps) {
  if (givable.status === "loading") return null;
  const offered = givable.status === "loaded" ? givable.value.filter((group) => group.membersManageable) : [];
  const own = givable.status === "loaded" ? offered : addable.filter((group) => group.projectId !== null);
  const groups = [...own, ...addable.filter((group) => group.projectId === null)];
  return (
    <>
      <AddMemberField
        groups={groups.map((group) => ({
          groupId: group.groupId,
          name: namer.name(group.groupId),
          installation: group.projectId === null,
        }))}
        defaultGroupId={defaultGroupForNewMembers(offered, preset)?.groupId ?? ""}
        onAddToGroup={onAdd}
        onInvited={onInvited}
      />
      <StartsElsewhere asked={preset} offered={offered} namer={namer} />
    </>
  );
}

/** A group's removal from its menu: delete one of the project's own groups, or stop including an installation group. */
function removalItems(
  t: TFunction,
  group: ListedGroup,
  list: AccessList,
  namer: GroupNamer,
  onDelete: () => void,
  run: (change: AccessChange) => void,
): readonly MenuItem[] {
  if (!group.manageable || group.system !== null) return [];
  if (group.projectId === null && list.projectId !== null) {
    const projectId = list.projectId;
    const included = { groupId: group.groupId, name: namer.name(group.groupId), grants: group.grants };
    const order = list.groups.map((listed) => listed.groupId);
    return [
      {
        id: "exclude",
        label: t("access.removeHere"),
        action: {
          kind: "select",
          onSelect: () => {
            run(exclusionChange(t, projectId, included, group.overrides, order));
          },
        },
      },
    ];
  }
  return [{ id: "delete", label: t("access.delete"), action: { kind: "select", onSelect: onDelete } }];
}
