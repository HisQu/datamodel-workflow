export interface OntologyVersionIdentity {
  branch: string;
  version: string;
}

export const ontologyVersionIdentity = (
  branch: string,
  version: string
): OntologyVersionIdentity => ({ branch, version });
