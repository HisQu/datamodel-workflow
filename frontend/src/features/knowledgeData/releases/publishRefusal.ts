import type { ApiSchema } from "../../../api/apiSchema";
import type { DatasetVersionSummary } from "../../../api/knowledgeData/knowledgeDataDecoders";
import type { ResearchSpaceProject } from "../../../api/knowledgeData/releaseDecoders";

/**
 * The codes the server refuses a version's publication with before it starts (`export_release`), each of which the
 * release page says before anyone asks: no ResearchSpace in the installation, the project's rule off, the checks not
 * passed.
 */
export type PublishRefusal = Extract<
  ApiSchema<"Problem">["code"],
  "researchspace_not_configured" | "researchspace_not_enabled" | "dataset_version_unchecked"
>;

/** The line each refusal shows in its place. */
export const REFUSAL_TEXT: Readonly<Record<PublishRefusal, string>> = {
  researchspace_not_configured: "errors.problem.researchspace_not_configured.message",
  researchspace_not_enabled: "errors.problem.researchspace_not_enabled.message",
  dataset_version_unchecked: "data.researchSpace.unchecked",
};

/** Why the server would refuse to publish this version, from what it serves, in its order; `null` if it would not. */
export function publishRefusal(
  researchSpace: ResearchSpaceProject,
  version: DatasetVersionSummary,
): PublishRefusal | null {
  if (!researchSpace.available) return "researchspace_not_configured";
  if (!researchSpace.publishes) return "researchspace_not_enabled";
  return version.checksStatus === "pass" ? null : "dataset_version_unchecked";
}
