import { DEFAULT_ONTOLOGY_BRANCH } from "./OntologyBranchContext";

export function withBranchQuery(path: string, branch: string): string {
  const normalizedBranch = branch || DEFAULT_ONTOLOGY_BRANCH;
  const separator = path.includes("?") ? "&" : "?";
  return `${path}${separator}branch=${encodeURIComponent(normalizedBranch)}`;
}
