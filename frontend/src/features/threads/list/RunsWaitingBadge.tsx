import { useProjects } from "../../../projects/projectContext";
import { ReviewInboxBadge } from "../../reviews";
import { useInboxFollowsPlacements } from "../data/useThreadPlacements";

/**
 * The top bar's count of what waits for the person (`ReviewInboxBadge`, without what module C says they set aside),
 * kept current as their placements change, wherever they are in the app (`useInboxFollowsPlacements`).
 */
export default function RunsWaitingBadge() {
  const projectId = useProjects().selectedProjectId;
  return projectId === null ? <ReviewInboxBadge /> : <ProjectRunsWaitingBadge projectId={projectId} />;
}

function ProjectRunsWaitingBadge({ projectId }: { projectId: string }) {
  useInboxFollowsPlacements(projectId);
  return <ReviewInboxBadge />;
}
