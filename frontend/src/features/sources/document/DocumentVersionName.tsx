import { WorkspaceLink } from "../../../shell/workspace";
import { appPaths } from "../../../shared/routing/appPaths";
import { usePartName } from "./usePartName";

/**
 * A document version as people read it (`useDocumentName`), linking to that exact version.
 * A reference to one part of it (`<id>@<version>#<segment path>`) adds the part's name,
 * "10700441, Head", and links to that part. Until the name is read, or if it cannot be,
 * "Document" stands in. The raw reference shows nowhere, not even on hover (F77, F78, F94, F163).
 */
export default function DocumentVersionName({ reference }: { reference: string }) {
  const { name, version, segmentPath } = usePartName(reference);
  if (version === null) {
    return <span>{name}</span>;
  }
  return (
    <WorkspaceLink route={appPaths.sourceDocument(version, segmentPath)} className="app-link underline">
      {name}
    </WorkspaceLink>
  );
}
