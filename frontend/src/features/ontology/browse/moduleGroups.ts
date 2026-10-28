import type { OntologyModule } from "../../../api/content/ontologyApi";

/** The modules a library a project pins brings, at the version it pins. */
export interface InheritedModules {
  readonly libraryProjectId: string;
  /** `<collection id>@<commit>`. */
  readonly libraryVersion: string;
  /** Whether it is the DMW basis: the library that holds the DMW process ontology itself. */
  readonly isDmwBasis: boolean;
  readonly modules: readonly OntologyModule[];
}

/** The project's own modules, then what each pinned library brings, in the server's order. */
export function moduleGroups(modules: readonly OntologyModule[]): {
  readonly own: readonly OntologyModule[];
  readonly inherited: readonly InheritedModules[];
} {
  const inherited = new Map<string, { libraryVersion: string; modules: OntologyModule[] }>();
  for (const module of modules) {
    if (module.library === null) continue;
    const group = inherited.get(module.library.projectId) ?? { libraryVersion: module.library.version, modules: [] };
    group.modules.push(module);
    inherited.set(module.library.projectId, group);
  }
  return {
    own: modules.filter((module) => module.library === null),
    inherited: [...inherited].map(([libraryProjectId, group]) => ({
      libraryProjectId,
      libraryVersion: group.libraryVersion,
      isDmwBasis: group.modules.some((module) => module.graph === "process"),
      modules: group.modules,
    })),
  };
}
