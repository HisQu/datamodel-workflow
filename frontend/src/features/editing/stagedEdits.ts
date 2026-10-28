/**
 * Edits made in place and not yet saved (F96): one per thing edited, named by a key the view
 * chooses, in the order they were first made. Editing the same thing again replaces its edit.
 */
export interface StagedEdit<Edit> {
  readonly key: string;
  readonly edit: Edit;
}

export type StagedEdits<Edit> = readonly StagedEdit<Edit>[];

export function withStaged<Edit>(edits: StagedEdits<Edit>, key: string, edit: Edit): StagedEdits<Edit> {
  return edits.some((staged) => staged.key === key)
    ? edits.map((staged) => (staged.key === key ? { key, edit } : staged))
    : [...edits, { key, edit }];
}

export function withoutStaged<Edit>(edits: StagedEdits<Edit>, key: string): StagedEdits<Edit> {
  return edits.filter((staged) => staged.key !== key);
}

export function stagedEdit<Edit>(edits: StagedEdits<Edit>, key: string): Edit | undefined {
  return edits.find((staged) => staged.key === key)?.edit;
}
