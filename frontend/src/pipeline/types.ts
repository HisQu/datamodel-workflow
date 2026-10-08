import type { components } from "../threads/api.generated";

export type Schema = components["schemas"];
export type Recipe = Schema["Recipe"];
export type RecipeGraph = Schema["RecipeGraph"];
export type RunNodes = Schema["RunNodes"];
export type Reference = Schema["ArtifactRef"] | Schema["DocumentRef"];

export function sourceKey(source: Schema["PromptSource"], id: string): string {
  return JSON.stringify([id, source.scope, source.owner_id, source.repository, source.path, source.commit_sha]);
}

export function sourceQuery(source: Schema["PromptSource"]) {
  return { repository: source.repository,
    personal_commit: source.scope === "personal" ? source.commit_sha : undefined,
    commit_sha: source.scope === "default" ? source.commit_sha : undefined };
}

export { sameArtifactRef as sameReference } from "../types/artifactRef";
