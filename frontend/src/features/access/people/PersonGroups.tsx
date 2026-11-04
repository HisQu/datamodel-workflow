import { XMarkIcon } from "@heroicons/react/20/solid";
import { useTranslation } from "react-i18next";
import type { AccessList, ListedGroup } from "../../../api/access/accessModel";
import AppButton from "../../../ui/buttons/AppButton";
import IconButton from "../../../ui/buttons/IconButton";
import Chip from "../../../ui/feedback/Chip";
import MenuButton, { type MenuItem } from "../../../ui/overlays/MenuButton";
import { memberAdded, memberRemoved } from "../changes/accessChanges";
import type { AccessChanges } from "../changes/useAccessChanges";
import type { GroupNamer } from "../model/groupNames";

interface PersonGroupsProps {
  list: AccessList;
  person: { readonly userId: string; readonly name: string };
  namer: GroupNamer;
  changes: AccessChanges;
}

/**
 * A person's groups here, which give them what they may do (Johannes, 4 Nov: "i would expect i can
 * add their permissions here or groups"). The viewer puts them into a group whose members the
 * server lets them change, an included installation group too, and takes them out of one it lists
 * them as removable from; each change applies at once, with Undo.
 */
export default function PersonGroups({ list, person, namer, changes }: PersonGroupsProps) {
  const { t } = useTranslation();
  const reaching = list.people.find((listed) => listed.userId === person.userId)?.groupIds ?? [];
  const named = (groupId: string) => ({ groupId, name: namer.name(groupId) });
  const offered = list.groups.filter((group) => group.membersManageable && !reaching.includes(group.groupId));
  const addItem = (group: ListedGroup): MenuItem => ({
    id: group.groupId,
    label: namer.name(group.groupId),
    action: { kind: "select", onSelect: () => { changes.run(memberAdded(t, named(group.groupId), person)); } },
  });
  const removable = new Set(list.groups.filter((group) => group.removableMemberIds.includes(person.userId)).map((group) => group.groupId));

  return (
    <div className="space-y-1">
      <div className="flex items-center justify-between gap-2">
        <h4 className="app-label text-xs">{t("access.panel.groupsHere")}</h4>
        <MenuButton
          align="right"
          sections={[
            { id: "project", items: offered.filter((group) => group.projectId !== null).map(addItem) },
            { id: "installation", heading: t("access.installationGroups"), items: offered.filter((group) => group.projectId === null).map(addItem) },
          ]}
          renderTrigger={(trigger) => (
            <AppButton {...trigger} variant="secondary" size="sm" disabled={changes.busy}>{t("access.panel.addToGroup")}</AppButton>
          )}
        />
      </div>
      <p className="flex flex-wrap items-center gap-1">
        {reaching.length === 0 ? <span className="app-text-muted text-sm">{t("access.panel.noGroup")}</span> : null}
        {reaching.map((groupId) => (
          <span key={groupId} className="inline-flex items-center gap-0.5">
            <Chip>{namer.name(groupId)}</Chip>
            {removable.has(groupId) ? (
              <IconButton label={t("access.takeOut", { name: person.name, group: namer.name(groupId) })} disabled={changes.busy}
                onClick={() => { changes.run(memberRemoved(t, named(groupId), person)); }}>
                <XMarkIcon className="h-4 w-4" aria-hidden="true" />
              </IconButton>
            ) : null}
          </span>
        ))}
      </p>
    </div>
  );
}
