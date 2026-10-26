import type { ToolAutoApprovalConfiguration } from "../../config/generated/connectorConfiguration.js";
import type { ToolConsentRequest } from "./consentStore.js";
import { independentReviewerCount } from "./describeTool.js";

/** Whether the owner's rule approves a waiting tool version, and why (or why not). */
export type AutoApprovalVerdict =
  | { readonly kind: "approve"; readonly rule: string }
  | { readonly kind: "ask"; readonly reason: string };

/** Says whether the reviews behind a tool version can be checked on this PC, not just read from the server. */
export type ReviewEvidenceCheck = () => boolean;

/** What the owner is told while a rule is configured and the reviews cannot be verified. */
export const waitsForSignedReviews = "Automatic approval waits for signed reviews; approve on this page meanwhile.";

/**
 * Whether the reviewers and the library membership of a tool version are verifiable here.
 * Always false today: both are only what the server says. Johannes, 2026-10-21: automatic
 * approval stays unusable until reviews are signed (security review H-1 fix 4, connector.md
 * TA-3).
 *
 * TODO(H-1 fix 4): when reviewer signatures exist, take the request and check them here
 * against the keys pinned at pairing: each reviewer's signature over the exact version,
 * and the library membership. This is the one place that changes; the rule below does not.
 */
export const reviewEvidenceIsVerifiable: ReviewEvidenceCheck = () => false;

/** The warning for `status` and `run` if a rule is written but cannot apply yet; otherwise null. */
export function autoApprovalWarning(rule: ToolAutoApprovalConfiguration, evidenceIsVerifiable: ReviewEvidenceCheck = reviewEvidenceIsVerifiable): string | null {
  if (rule.libraries.length === 0 || evidenceIsVerifiable()) return null;
  return `[tool_consent.auto_approve] is set, but it is not applied. ${waitsForSignedReviews}`;
}

/**
 * The PC owner's automatic-approval rule (connector.md TA-3), off by default: a tool
 * version is approved without asking only if its review evidence is verifiable, it comes
 * from a library the owner listed, enough people other than its author approved its review,
 * and its runtime and model use are ones the owner allowed. Only facts of the version
 * count, since the answer is kept per version; what one run may read (the workspace) stays
 * the profile's decision at every run. Until reviews are signed nothing is approved: the
 * rule would otherwise trust the server's account of the review. Later it is the one place
 * an OS sandbox (research task R6) will tighten.
 */
export function autoApprovalOf(
  rule: ToolAutoApprovalConfiguration,
  request: ToolConsentRequest,
  evidenceIsVerifiable: ReviewEvidenceCheck = reviewEvidenceIsVerifiable,
): AutoApprovalVerdict {
  const ask = (reason: string): AutoApprovalVerdict => ({ kind: "ask", reason });
  if (rule.libraries.length === 0) return ask("automatic approval is off");
  if (!evidenceIsVerifiable()) return ask(waitsForSignedReviews);
  const { library } = request;
  if (library === null) return ask("it does not come from a library version");
  if (!rule.libraries.includes(library.project_id)) return ask(`the library ${library.name} is not in the rule`);
  if (!request.provenance_known) return ask("the server did not say who reviewed it");
  const reviewers = independentReviewerCount(request);
  if (reviewers < rule.minimum_reviewers) {
    return ask(`${String(reviewers)} reviewer(s) besides the author; the rule needs ${String(rule.minimum_reviewers)}`);
  }
  if (!(rule.runtimes as readonly string[]).includes(request.runtime)) return ask(`the runtime ${request.runtime} is not in the rule`);
  if (!(rule.model_use as readonly string[]).includes(request.model_use)) return ask(`AI model use ${request.model_use} is not in the rule`);
  return {
    kind: "approve",
    rule: `library ${library.name} (${library.project_id}), ${String(reviewers)} reviewer(s) besides the author, ${request.runtime}, AI model use ${request.model_use}`,
  };
}

/** The rule in one sentence, for the approval page. */
export function describeRule(rule: ToolAutoApprovalConfiguration, evidenceIsVerifiable: ReviewEvidenceCheck = reviewEvidenceIsVerifiable): string {
  if (rule.libraries.length === 0) return "Automatic approval is off. You can write a rule in connector.toml under [tool_consent.auto_approve].";
  const written =
    `Your rule: tool versions of the libraries ${rule.libraries.join(", ")} are approved without asking when at least ` +
    `${String(rule.minimum_reviewers)} people besides the author reviewed them, they run in ${rule.runtimes.join(" or ")} ` +
    `and their model use is ${rule.model_use.join(" or ")}. Whether a run may read the workspace stays your permission ` +
    "profile's decision.";
  if (!evidenceIsVerifiable()) return `${waitsForSignedReviews} ${written} It is not applied yet: nothing is approved automatically.`;
  return `${written} This trusts the review and the server's account of it; a sandbox for tools (research task R6) is what will make it safe.`;
}
