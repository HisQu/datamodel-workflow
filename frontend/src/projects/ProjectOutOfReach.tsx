import { useEffect } from "react";
import { useTranslation } from "react-i18next";
import { AskForAccess } from "../features/access";
import { useWorkspace, WorkspaceLink } from "../shell/workspace";
import { appPaths } from "../shared/routing/appPaths";
import { RefusalWords } from "../ui/feedback/BlockedState";
import { needText } from "../ui/feedback/refusalWords";
import StatusMessage from "../ui/feedback/StatusMessage";
import type { OutOfReachAnswer } from "./ProjectScopeProvider";

/** Where the caller holds no refusal of the project's read (a place whose thing's project is out of reach). */
const NO_REFUSAL: OutOfReachAnswer = { reading: false, refusal: null };

/**
 * A tab whose project the person can't open (Q-37). The tab stays and says so in place, and
 * what they can do (P-B); the projects list opens another. Refused for lacking View, they ask
 * to join it here (FR-ACCESS-5, accounts.md GS-8; Johannes, 15 Dec 15:57: "verification can
 * come from people asking access to a proejct"), and its managers answer on Project › Access.
 * Nothing names the project or its people: the person may not read them (GS-8). The tab drops the
 * title a page gave it before and shows only its kind of page, which names nothing and still fits
 * once the project opens, after a grant or a reload (walk of 22 Dec).
 */
export default function ProjectOutOfReach({ why = NO_REFUSAL }: { why?: OutOfReachAnswer }) {
  const { t } = useTranslation();
  const { setTitle } = useWorkspace();
  useEffect(() => {
    setTitle(null);
  }, [setTitle]);
  return (
    <div className="max-w-lg p-4">
      <StatusMessage tone="warning" title={t("projects.outOfReach.title")}>
        <OutOfReachBody why={why} />
        <WorkspaceLink route={appPaths.projects()} className="app-link underline">
          {t("projects.outOfReach.action")}
        </WorkspaceLink>
      </StatusMessage>
    </div>
  );
}

function OutOfReachBody({ why }: { why: OutOfReachAnswer }) {
  const { t } = useTranslation();
  if (why.reading) return null;
  const refusal = why.refusal;
  const remedy = refusal?.remedy ?? null;
  // Gone, the DMW core, or a refusal that isn't about a missing permission: nothing to ask for here.
  if (refusal === null || remedy === null || refusal.projectId === null) return <p>{t("projects.outOfReach.text")}</p>;
  // What is missing, as every refusal says it (FR-ACCESS-5), and who can open it, unnamed (GS-8).
  const need = t("refusals.blocked.need", { permission: needText(t, remedy.needs) });
  if (!remedy.canRequest) return <RefusalWords need={need} who={t("projects.outOfReach.cannotAsk")} />;
  return (
    <RefusalWords need={need} who={t("projects.outOfReach.notMember")}>
      <AskForAccess projectId={refusal.projectId} needs={remedy.needs} />
    </RefusalWords>
  );
}
