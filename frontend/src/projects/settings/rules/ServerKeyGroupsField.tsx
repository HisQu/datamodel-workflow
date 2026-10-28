import { useTranslation } from "react-i18next";
import type { Group } from "../../../api/groupsApi";
import EmptyState from "../../../ui/feedback/EmptyState";
import FieldGroup from "../../../ui/forms/FieldGroup";
import OptionLabel from "../../../ui/forms/OptionLabel";
import { groupPathName } from "../groups/groupNames";
import { ruleName } from "../settingsTexts";

interface ServerKeyGroupsFieldProps {
  groupIds: readonly string[];
  /** The groups the project can name: its own and the installation's. */
  choices: readonly Group[];
  /** Omitted: shown read-only. */
  onChange?: (groupIds: readonly string[]) => void;
}

/**
 * The rule `server_key_groups` (MA-C4, built provisionally): the groups whose members run
 * their agent turns here on the server's paid API keys; everyone else runs on their own
 * connector. A named group the user cannot see is shown by its ID.
 */
export default function ServerKeyGroupsField({ groupIds, choices, onChange }: ServerKeyGroupsFieldProps) {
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
    <FieldGroup legend={ruleName(t, "server_key_groups")} hint={t("projects.settings.rules.serverKeyGroupsHint")} className="space-y-1">
      {rows.length === 0 ? (
        <EmptyState size="small">{t("projects.settings.rules.serverKeyGroupsNone")}</EmptyState>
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
