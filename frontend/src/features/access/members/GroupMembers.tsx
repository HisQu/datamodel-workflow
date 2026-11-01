import { XMarkIcon } from "@heroicons/react/20/solid";
import { useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { suggestGroupMembers } from "../../../api/access/accessApi";
import type { AccessList, ListedGroup } from "../../../api/access/accessModel";
import AppButton from "../../../ui/buttons/AppButton";
import IconButton from "../../../ui/buttons/IconButton";
import PersonAvatar from "../../../ui/avatars/PersonAvatar";
import EmptyState from "../../../ui/feedback/EmptyState";
import ListCard from "../../../ui/layout/ListCard";
import { memberAdded, memberRemoved } from "../changes/accessChanges";
import type { AccessChanges } from "../changes/useAccessChanges";
import type { GroupNamer } from "../model/groupNames";
import PersonSuggestField from "./PersonSuggestField";

interface GroupMembersProps {
  group: ListedGroup;
  list: AccessList;
  namer: GroupNamer;
  changes: AccessChanges;
  /** False where its members are managed elsewhere: an installation group in a project (PV3-6). */
  editable: boolean;
}

/**
 * Who is in a group: its own members, and those it reaches through a group inside it ("via
 * Student assistants"). Who manages the group adds people from the account suggestions and
 * takes them out; each change applies at once, with Undo.
 */
export default function GroupMembers({ group, list, namer, changes, editable }: GroupMembersProps) {
  const { t } = useTranslation();
  const [adding, setAdding] = useState(false);
  const mayChange = editable && group.manageable;
  const suggest = useMemo(() => (query: string, signal: AbortSignal) => suggestGroupMembers(group.groupId, query, signal), [group.groupId]);
  const named = { groupId: group.groupId, name: namer.name(group.groupId) };
  const personName = (userId: string) => list.namedPeople.get(userId)?.displayName ?? "";
  const via = innerGroupOf(list.groups, group.groupId);
  const people = [...group.peopleIds].sort((left, right) => personName(left).localeCompare(personName(right)));
  // Taking someone out needs their highest group below the viewer's too (GS-3), as the server says per person.
  const mayTakeOut = new Set(list.people.filter((person) => person.manageable).map((person) => person.userId));

  return (
    <ListCard title={t("access.members")} actions={mayChange && group.system !== "everyone" ? (
      <AppButton variant="secondary" size="sm" aria-expanded={adding} onClick={() => { setAdding(!adding); }}>{t("access.add")}</AppButton>
    ) : undefined}>
      {adding ? (
        <div className="px-4 pb-3">
          <PersonSuggestField label={t("access.addTo", { group: named.name })} suggest={suggest} clearOnChoose={true} autoFocus={true}
            onChoose={(suggestion) => { changes.run(memberAdded(t, named, { userId: suggestion.userId, name: suggestion.displayName })); }} />
        </div>
      ) : null}
      {group.system === "everyone" ? <p className="app-text-muted px-4 pb-3 text-sm">{t("access.everyoneWithAccount")}</p> : people.length === 0 ? (
        <EmptyState size="small" className="px-4 pb-3">{t("access.noMembers")}</EmptyState>
      ) : (
        <ul className="app-divide-y text-sm">
          {people.map((userId) => {
            const own = group.memberIds.includes(userId);
            const inner = own ? null : via(userId);
            return (
              <li key={userId} className="flex items-center gap-2 px-4 py-2">
                <PersonAvatar userId={userId} name={personName(userId)} size="xs" />
                <span className="min-w-0 flex-1 truncate">{personName(userId)}</span>
                {inner === null ? null : <span className="app-text-muted text-xs">{t("access.via", { group: namer.name(inner) })}</span>}
                {mayChange && own && mayTakeOut.has(userId) ? (
                  <IconButton label={t("access.takeOut", { name: personName(userId), group: named.name })} disabled={changes.busy}
                    onClick={() => { changes.run(memberRemoved(t, named, { userId, name: personName(userId) })); }}>
                    <XMarkIcon className="h-4 w-4" aria-hidden="true" />
                  </IconButton>
                ) : null}
              </li>
            );
          })}
        </ul>
      )}
      {editable ? null : <p className="app-text-muted app-divider-top px-4 py-2 text-xs">{t("access.membersInAdministration")}</p>}
    </ListCard>
  );
}

/** For a person the group reaches through a group inside it: the innermost group of the list holding them. */
function innerGroupOf(groups: readonly ListedGroup[], groupId: string): (userId: string) => string | null {
  const parents = new Map(groups.map((group) => [group.groupId, group.parentId]));
  const isInside = (group: ListedGroup) => {
    let parentId = group.parentId;
    while (parentId !== null) {
      if (parentId === groupId) return true;
      parentId = parents.get(parentId) ?? null;
    }
    return false;
  };
  const inside = groups.filter(isInside).reverse();
  return (userId) => inside.find((group) => group.memberIds.includes(userId))?.groupId ?? null;
}
