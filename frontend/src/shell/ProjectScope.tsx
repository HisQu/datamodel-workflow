import type { ReactNode } from "react";
import { ItemNameProvider } from "../features/items";
import { CorpusSelectionProvider } from "../features/sources";
import ProjectOutOfReach from "../projects/ProjectOutOfReach";
import ProjectScopeProvider from "../projects/ProjectScopeProvider";

/**
 * A work tab's pages are in project `projectId` (Q-37): what the user may do there, its item
 * names and its corpora. A tab whose project the person can't open says so instead. The top
 * bar is in the active tab's project with `ProjectScopeProvider` alone: it shows no item
 * names or corpora.
 */
export default function ProjectScope({ projectId, children }: { projectId: string | null; children: ReactNode }) {
  return (
    <ProjectScopeProvider projectId={projectId} outOfReach={(why) => <ProjectOutOfReach why={why} />}>
      <ItemNameProvider>
        <CorpusSelectionProvider>{children}</CorpusSelectionProvider>
      </ItemNameProvider>
    </ProjectScopeProvider>
  );
}
