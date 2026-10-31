import { useTranslation } from "react-i18next";
import type { Group } from "../../../api/groupsApi";
import EmptyState from "../../../ui/feedback/EmptyState";
import HoverHint from "../../../ui/feedback/HoverHint";
import FieldGroup from "../../../ui/forms/FieldGroup";
import OptionLabel from "../../../ui/forms/OptionLabel";
import { groupPathName } from "./groupNames";

interface GroupChoiceFieldProps {
  legend: string;
  /** What the choice does, on hover or focus beside the legend. */
  hint?: string;
  /** Shown when there is nothing to choose. */
  none: string;
  groupIds: readonly string[];
  /** The groups whose names the user can see. */
  groups: readonly Group[];
  /**
   * The IDs that may be chosen: the approved groups, for a project's rule. A chosen group
   * outside them is shown as having no effect, so it can be removed. `null`: every group in
   * `groups`, for the approval itself.
   */
  offered: ReadonlySet<string> | null;
  /** Omitted: shown read-only. */
  onChange?: (groupIds: readonly string[]) => void;
}

/**
 * Choosing groups, the one way the web app does it: the groups approved for the server's paid
 * API keys (MA-C4, Q-SK-1) and a project's rule `server_key_groups` among them, the groups new
 * accounts join, and the groups an invitation names (F133). A chosen group the user cannot see
 * is shown by its ID; one no longer offered says it has no effect.
 */
export default function GroupChoiceField({ legend, hint, none, groupIds, groups, offered, onChange }: GroupChoiceFieldProps) {
  const { t } = useTranslation();
  const named = new Set(groupIds);
  const byId = new Map(groups.map((group) => [group.groupId, group]));
  const isOffered = (id: string) => offered === null || offered.has(id);
  const nameOf = (id: string) => {
    const group = byId.get(id);
    return group === undefined ? t("projects.settings.rules.serverKeyGroupOther", { id }) : groupPathName(group, groups);
  };
  const rows = [
    ...groups.filter((group) => isOffered(group.groupId)).map((group) => ({ id: group.groupId, name: nameOf(group.groupId) })),
    ...groupIds
      .filter((id) => !byId.has(id) || !isOffered(id))
      .map((id) => ({ id, name: isOffered(id) ? nameOf(id) : t("projects.settings.rules.serverKeyGroupWithdrawn", { name: nameOf(id) }) })),
  ];
  const setNamed = (id: string, on: boolean) => {
    const next = new Set(named);
    if (on) next.add(id);
    else next.delete(id);
    onChange?.([...next].sort());
  };

  return (
    <FieldGroup legend={hint === undefined ? legend : <span className="inline-flex items-center gap-1">{legend}<HoverHint name={legend}>{hint}</HoverHint></span>} className="space-y-1">
      {rows.length === 0 ? (
        <EmptyState size="small">{none}</EmptyState>
      ) : (
        rows.map((row) => (
          <OptionLabel key={row.id}>
            <input type="checkbox" checked={named.has(row.id)} disabled={onChange === undefined}
              onChange={(event) => { setNamed(row.id, event.target.checked); }} />
            {row.name}
          </OptionLabel>
        ))
      )}
    </FieldGroup>
  );
}
