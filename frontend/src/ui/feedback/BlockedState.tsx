import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { Link, useLocation } from "react-router";
import type { Decision } from "../../api/access/decisions";
import { appPaths, placeAddress } from "../../shared/routing/appPaths";
import AskForAccess from "./AskForAccess";
import { decisionReason, needText, remedyGroupName } from "./refusalWords";

/**
 * A refused action, said once for every screen (accounts.md GS-8, redesign R3-5 `blocked`): for a
 * permission one lacks, what is missing, the groups that give it and who can add one, as the
 * remedy names them ("an administrator" where it names nobody), the way to the project's Access
 * page, which shows who has it and where those who manage access give it (Johannes, 12 Nov 10:38,
 * `docs/sources/johannes-intent-2026-10-27-frontend.md`), and Ask where one may; for any other
 * refusal, its words. `children` are what the decision opens, such as a form or a page:
 * shown in its place once it is allowed, so a screen never branches on the decision itself.
 * `action` names what the person tried where the permission's own name would not say it,
 * such as renaming a project, which needs "Delete the project".
 */
export default function BlockedState({ decision, action, children = null }: { decision: Decision; action?: string; children?: ReactNode }) {
  const { t, i18n } = useTranslation();
  const { remedy } = decision;
  if (decision.refusal === null) return children;
  if (decision.refusal !== "missing_permission" || remedy === null) return <p className="text-sm">{decisionReason(t, decision)}</p>;
  const list = (names: readonly string[], type: "conjunction" | "disjunction") => new Intl.ListFormat(i18n.resolvedLanguage, { type }).format(names);
  const who = [
    remedy.holders.length === 0 ? null : t("refusals.blocked.haveIt", { groups: list(remedy.holders.map((group) => remedyGroupName(t, group)), "conjunction") }),
    remedy.deciders.length === 0
      ? t("refusals.blocked.administrator")
      : t("refusals.blocked.canAdd", { count: remedy.deciders.length, names: list(remedy.deciders, "disjunction") }),
  ].filter((line) => line !== null);
  return (
    <RefusalWords need={action === undefined ? t("refusals.blocked.need", { permission: needText(t, remedy.needs) }) : t("refusals.blocked.needFor", { action, permission: needText(t, remedy.needs) })} who={who.join(" ")}>
      {decision.projectId === null ? null : <AccessPageLink projectId={decision.projectId} />}
      {remedy.canRequest ? <AskForAccess projectId={decision.projectId} needs={remedy.needs} /> : null}
    </RefusalWords>
  );
}

/** A refusal's words as every screen lays them out: what is missing, then who can open it, then
 * the ways on (`children`). Also for a refusal no single permission opens (walk 7 of 18 Nov). */
export function RefusalWords({ need, who, children = null }: { need: string; who: string; children?: ReactNode }) {
  return (
    <div className="space-y-2 text-sm">
      <p className="font-semibold">{need}</p>
      <p className="app-text-muted">{who}</p>
      {children}
    </div>
  );
}

/** The way to the project's Access page; never on that page itself (walk 4 of 17 Nov). */
function AccessPageLink({ projectId }: { projectId: string }) {
  const { t } = useTranslation();
  const { pathname } = useLocation();
  // The refusal's project's Access page, wherever the refusal shows (Q-37).
  return pathname === appPaths.projectSettingsAccess() ? null : <p><Link className="app-link" to={placeAddress(projectId, appPaths.projectSettingsAccess())}>{t("refusals.blocked.accessPage")}</Link></p>;
}
