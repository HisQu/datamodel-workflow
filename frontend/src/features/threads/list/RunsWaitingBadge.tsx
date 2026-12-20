import { useMemo } from "react";
import { useProjects } from "../../../projects/projectContext";
import { ReviewInboxBadge } from "../../reviews";
import { useThreadPlacements } from "../data/useThreadPlacements";
import { inboxPlace } from "./inboxPlacement";

/**
 * The top bar's count of what waits for the person, leaving out what a Run they settled decides (the orchestrator,
 * 1 Dec, PRV-121: settling means "not now"). It reads the same placements as the sidebar, so it moves when they
 * settle or un-settle a Run, and when a new request brings a settled Run back.
 */
export default function RunsWaitingBadge() {
  const projectId = useProjects().selectedProjectId;
  return projectId === null ? <ReviewInboxBadge /> : <ProjectRunsWaitingBadge projectId={projectId} />;
}

function ProjectRunsWaitingBadge({ projectId }: { projectId: string }) {
  const { byThread, now } = useThreadPlacements(projectId);
  const settled = useMemo(
    () =>
      new Set(
        [...byThread.values()]
          .filter((placement) => inboxPlace(placement, now) === "settled")
          .map(({ threadId }) => threadId),
      ),
    [byThread, now],
  );
  return <ReviewInboxBadge setAside={settled} />;
}
