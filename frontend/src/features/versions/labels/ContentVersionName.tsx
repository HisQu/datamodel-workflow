import type { ReactNode } from "react";
import { WorkspaceLink } from "../../../shell/workspace";
import { parseCollectionVersionRef } from "../../../shared/references/contentReferences";
import { appPaths, placeAddress } from "../../../shared/routing/appPaths";
import { useContentVersionName } from "./useContentVersionName";

/** F77: data model versions use their release number, or their commit date before release. The link opens that version's overview in its own project (Q-37, issue #247): what the version holds and what changed. `unlisted`: shown instead where the project does not list the version, such as another project's. */
export default function ContentVersionName({
  projectId,
  reference: requested,
  unlisted,
}: {
  projectId: string;
  reference: string;
  unlisted?: ReactNode;
}) {
  const { name, reference, listed } = useContentVersionName(projectId, requested);
  if (!listed && unlisted !== undefined) return unlisted;
  const exact = parseCollectionVersionRef(reference ?? "");
  return exact === null ? (
    <span title={requested}>{name}</span>
  ) : (
    <WorkspaceLink
      route={placeAddress(projectId, appPaths.ontologyVersionOverview(exact.commit))}
      title={reference ?? requested}
      className="app-link underline"
    >
      {name}
    </WorkspaceLink>
  );
}
