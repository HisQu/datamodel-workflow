import { useTranslation } from "react-i18next";
import type { Group } from "../../../api/groupsApi";
import EmptyState from "../../../ui/feedback/EmptyState";
import FieldGroup from "../../../ui/forms/FieldGroup";
import OptionLabel from "../../../ui/forms/OptionLabel";
import { groupPathName } from "../groups/groupNames";

interface ServerKeyGroupsFieldProps {
  legend: string;
  hint: string;
  /** Shown when there is nothing to choose. */
  none: string;
  groupIds: readonly string[];
  /** The groups that can be chosen. */
  choices: readonly Group[];
  /** Omitted: shown read-only. */
  onChange?: (groupIds: readonly string[]) => void;
}

/**
 * Groups for the server's paid API keys (MA-C4, Q-SK-1; built provisionally): the
 * installation's approved groups, which account administrators choose, or a project's rule
 * `server_key_groups`, chosen among them. A chosen group the user cannot see is shown by its ID.
 */
export default function ServerKeyGroupsField({ legend, hint, none, groupIds, choices, onChange }: ServerKeyGroupsFieldProps) {
  const { t } = useTranslation();
  const named = new Set(groupIds);
  const known = new Set(choices.map((group) => group.groupId));
  const rows = [
    ...choices.map((group) => ({ id: group.groupId, name: groupPathName(group, choices) })),
    ...groupIds.filter((id) => !known.has(id)).map((id) => ({ id, name: t("projects.settings.rules.serverKeyGroupOther", { id }) })),
  ];
  const setNamed = (id: string, on: boolean) => {
    const next = new Set(named);
    if (on) next.add(id);
    else next.delete(id);
    onChange?.([...next].sort());
  };

  return (
    <FieldGroup legend={legend} hint={hint} className="space-y-1">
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
