import type { ReactNode } from "react";
import ItemNameProvider from "../features/items/ItemNameProvider";
import CorpusSelectionProvider from "../features/sources/corpus/CorpusSelectionProvider";
import ProjectOutOfReach from "../projects/ProjectOutOfReach";
import ProjectScopeProvider from "../projects/ProjectScopeProvider";

/**
 * Everything below is in project `projectId` (Q-37): what the user may do there, its item
 * names and its corpora. Each work tab has one, for the project its address names; the top
 * bar has the active tab's. A tab whose project the person can't open says so instead
 * (`saysOutOfReach`); the top bar carries on.
 */
export default function ProjectScope({ projectId, saysOutOfReach, children }: { projectId: string | null; saysOutOfReach: boolean; children: ReactNode }) {
  return (
    <ProjectScopeProvider projectId={projectId} outOfReach={saysOutOfReach ? <ProjectOutOfReach /> : null}>
      <ItemNameProvider>
        <CorpusSelectionProvider>{children}</CorpusSelectionProvider>
      </ItemNameProvider>
    </ProjectScopeProvider>
  );
}
