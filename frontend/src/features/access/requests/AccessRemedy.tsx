import { useTranslation } from "react-i18next";
import { Link, useLocation } from "react-router";
import type { Decision } from "../../../api/access/decisions";
import { appPaths, placeAddress } from "../../../shared/routing/appPaths";
import AskForAccess from "./AskForAccess";

/**
 * Access's ways on from a refusal for a permission one lacks (accounts.md GS-8), which the working
 * app supplies to every BlockedState: the way to the project's Access page, which shows who has it
 * and where those who manage access give it (Johannes, 12 Nov 10:38,
 * `docs/sources/johannes-intent-2026-10-27-frontend.md`), and Ask where one may. A refusal about
 * the installation has no project page to lead to; Ask asks there with no project.
 */
export default function AccessRemedy({ decision }: { decision: Decision }) {
  if (decision.remedy === null) return null;
  return (
    <>
      {decision.projectId === null ? null : <AccessPageLink projectId={decision.projectId} />}
      {decision.remedy.canRequest ? (
        <AskForAccess projectId={decision.projectId} needs={decision.remedy.needs} />
      ) : null}
    </>
  );
}

/** The way to the project's Access page; never on that page itself (walk 4 of 17 Nov). */
function AccessPageLink({ projectId }: { projectId: string }) {
  const { t } = useTranslation();
  const { pathname } = useLocation();
  // The refusal's project's Access page, wherever the refusal shows (Q-37).
  return pathname === appPaths.projectSettingsAccess() ? null : (
    <p>
      <Link className="app-link" to={placeAddress(projectId, appPaths.projectSettingsAccess())}>
        {t("refusals.blocked.accessPage")}
      </Link>
    </p>
  );
}
