import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import type { Decision } from "../../../api/access/decisions";
import { useLoad } from "../../../shared/loading/useLoad";
import { useRefreshWhileVisible } from "../../../shared/loading/useRefreshWhileVisible";
import AppButton from "../../../ui/buttons/AppButton";
import { useHerePath, useThreadPreparation } from "../../threads/prepare";
import { loadReleaseBlocker, RELEASE_RECHECK_MILLISECONDS } from "./releaseContext";

/** "Release…" (K-12, F2): at the top right of the Data model page, and in a project's
 * settings under Export (F11), as the decision on releasing says (`releaseDecision`, F17, GS-8):
 * whoever lacks Releases sees it locked, with who can add them. It opens the Thread view in
 * preparation for the release Workflow beside this page (Johannes, 27 Oct: release is a Thread
 * step). In a project with no data model or no accepted result it is unavailable and says
 * which (the orchestrator, 16 Nov: the preparation offered only Cancel). While unavailable it
 * looks again every few seconds, so a result accepted in another pane makes it available. */
export default function ReleaseButton({ projectId, decision }: { projectId: string; decision: Decision }) {
  const { t } = useTranslation();
  const preparation = useThreadPreparation();
  const here = useHerePath();
  const may = decision.refusal === null;
  const load = useCallback((signal: AbortSignal) => (may ? loadReleaseBlocker(projectId, signal) : Promise.resolve(null)), [may, projectId]);
  const blocker = useLoad(load);
  const blocked = blocker.state.status === "loaded" ? blocker.state.value : null;
  useRefreshWhileVisible(blocker.refresh, blocked === null ? null : RELEASE_RECHECK_MILLISECONDS);
  const reason = blocked === null ? undefined : t(`data.release.blocked.${blocked}`);
  return (
    <AppButton variant="primary" size="sm" requires={decision} unavailable={reason} onClick={() => { preparation.prepare({ kind: "release", projectId, returnTo: here }); }}>
      {t("data.release.button")}
    </AppButton>
  );
}
