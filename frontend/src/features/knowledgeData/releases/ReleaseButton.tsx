import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import type { Decision } from "../../../api/access/decisions";
import { useLoad } from "../../../shared/loading/useLoad";
import { useRefreshWhileVisible } from "../../../shared/loading/useRefreshWhileVisible";
import AppButton from "../../../ui/buttons/AppButton";
import { useHerePath, useThreadPreparation } from "../../threads/prepare";
import { loadReleaseBlocker, RELEASE_RECHECK_MILLISECONDS, type ReleaseBlocker } from "./releaseContext";
import { loadReleaseStartDecision } from "./releaseStart";

interface ReleaseState {
  /** The start route's decision on the release "Release…" starts; `null` with none to start, or unread. */
  readonly decision: Decision | null;
  readonly blocker: ReleaseBlocker | null;
}

/** The start's decision first; what the project still lacks for a release only where it allows the start. A
 * decision that couldn't be read blocks nothing: the preparation then asks again and says what went wrong. */
async function loadReleaseState(projectId: string, signal: AbortSignal): Promise<ReleaseState> {
  const decision = await loadReleaseStartDecision(projectId, signal).catch(() => null);
  if (decision !== null && decision.refusal !== null) return { decision, blocker: null };
  return { decision, blocker: await loadReleaseBlocker(projectId, signal) };
}

/** "Release…" (K-12, F2): at the top right of the Data model page, and in a project's
 * settings under Export (F11). It reads the decision the start reads (`start-decision`, the
 * orchestrator's walk on ba58c3c7c): whoever may not start the release, or not release, sees it
 * locked, with what they need on hover and who can add it on a press (GS-8). It opens the Thread
 * view in preparation for the release Workflow beside this page (Johannes, 27 Oct: release is a
 * Thread step). In a project with no data model or no accepted result it is unavailable and says
 * which (the orchestrator, 16 Nov: the preparation offered only Cancel). While unavailable it
 * looks again every few seconds, so a result accepted in another pane makes it available. */
export default function ReleaseButton({ projectId }: { projectId: string }) {
  const { t } = useTranslation();
  const preparation = useThreadPreparation();
  const here = useHerePath();
  const load = useCallback((signal: AbortSignal) => loadReleaseState(projectId, signal), [projectId]);
  const state = useLoad(load);
  const loaded = state.state.status === "loaded" ? state.state.value : null;
  const blocked = loaded?.blocker ?? null;
  useRefreshWhileVisible(state.refresh, blocked === null ? null : RELEASE_RECHECK_MILLISECONDS);
  const reason = blocked === null ? undefined : t(`data.release.blocked.${blocked}`);
  return (
    <AppButton variant="primary" size="sm" requires={loaded?.decision ?? undefined} unavailable={reason} onClick={() => { preparation.prepare({ kind: "release", projectId, returnTo: here }); }}>
      {t("data.release.button")}
    </AppButton>
  );
}
