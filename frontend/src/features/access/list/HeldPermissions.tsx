import { useTranslation } from "react-i18next";
import type { Permission } from "../../../api/access/accessModel";
import { itemKindText } from "../../../api/content/processTermWords";

interface HeldPermissionsProps {
  /** What the list answers, such as "You may:". */
  lead: string;
  /** Curate aside (accounts.md GS-2), in screen order. */
  permissions: readonly Permission[];
  curatedKinds: readonly string[];
}

/**
 * What a holding lets its holder do, a line each, by the permissions' full names
 * (`access.permissions`), never the short ones a group's chips use: where an invitation or a join
 * link hands permissions out, they read in full (round 4 of 16 Nov). A full name may hold a comma
 * ("View, comment and clone"), so the names are never joined into one line. Curate, by its full
 * name too, names its kinds after it.
 */
export default function HeldPermissions({ lead, permissions, curatedKinds }: HeldPermissionsProps) {
  const { t } = useTranslation();
  if (permissions.length === 0 && curatedKinds.length === 0) return null;
  return (
    <div>
      <p>{lead}</p>
      <ul className="list-disc pl-5">
        {permissions.map((permission) => (
          <li key={permission}>{t(`access.permissions.${permission}`)}</li>
        ))}
        {curatedKinds.length === 0 ? null : (
          <li>
            {t("access.heldCurate", {
              permission: t("access.permissions.curate"),
              kinds: curatedKinds.map((kind) => itemKindText(kind, t)).join(", "),
            })}
          </li>
        )}
      </ul>
    </div>
  );
}
