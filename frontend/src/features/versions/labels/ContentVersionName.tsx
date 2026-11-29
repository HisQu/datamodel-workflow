import { WorkspaceLink } from "../../../shell/workspace";
import { parseCollectionVersionRef } from "../../../shared/references/contentReferences";
import { appPaths, placeAddress } from "../../../shared/routing/appPaths";
import { useContentVersionName } from "./useContentVersionName";

/** F77: data model versions use their release number, or their commit date before release. The link opens that version's overview in its own project (Q-37, issue #247): what the version holds and what changed. */
export default function ContentVersionName({ projectId, reference: requested }: { projectId: string; reference: string }) {
  const { name, reference } = useContentVersionName(projectId, requested);
  const exact = parseCollectionVersionRef(reference ?? "");
  return exact === null ? <span title={requested}>{name}</span> : <WorkspaceLink route={placeAddress(projectId, appPaths.ontologyVersionOverview(exact.commit))} title={reference ?? requested} className="app-link underline">{name}</WorkspaceLink>;
}
