import { useEffect } from "react";
import { createPath, useLocation } from "react-router";
import { useWorkspace } from "../shell/workspace";
import { placeAddress } from "../shared/routing/appPaths";
import { useProjects } from "./projectContext";

/**
 * A page whose thing knows its own project (a Run, a batch, a review) shows it in that project
 * (Q-37): opened under another project's address, as a link written in another project can
 * be, the tab moves to the thing's own address, in place of this one. `null` while the page's
 * project is unknown.
 */
export function useOwnProjectAddress(ownProjectId: string | null): void {
  const { selectedProjectId } = useProjects();
  const { open } = useWorkspace();
  const location = useLocation();
  const place = createPath(location);
  useEffect(() => {
    if (ownProjectId !== null && selectedProjectId !== null && ownProjectId !== selectedProjectId) {
      open(placeAddress(ownProjectId, place), { placement: "active", replace: true });
    }
  }, [ownProjectId, selectedProjectId, open, place]);
}
