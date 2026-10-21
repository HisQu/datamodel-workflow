import type { ToolAutoApprovalConfiguration } from "../../config/generated/connectorConfiguration.js";
import type { ToolConsentRequest } from "./consentStore.js";
import { independentReviewerCount } from "./describeTool.js";

/** Whether the owner's rule approves a waiting tool version, and why (or why not). */
export type AutoApprovalVerdict =
  | { readonly kind: "approve"; readonly rule: string }
  | { readonly kind: "ask"; readonly reason: string };

/**
 * The PC owner's automatic-approval rule (connector.md TA-3), off by default: a tool
 * version is approved without asking only if it comes from a library the owner listed,
 * enough people other than its author approved its review, and its runtime and model use
 * are ones the owner allowed. Only facts of the version count, since the answer is kept
 * per version; what one run may read (the workspace) stays the profile's decision at every
 * run. It trusts the review and the server's account of it; the one place an OS sandbox
 * (research task R6) will tighten.
 */
export function autoApprovalOf(rule: ToolAutoApprovalConfiguration, request: ToolConsentRequest): AutoApprovalVerdict {
  const ask = (reason: string): AutoApprovalVerdict => ({ kind: "ask", reason });
  if (rule.libraries.length === 0) return ask("automatic approval is off");
  const { library } = request;
  if (library === null) return ask("it does not come from a library version");
  if (!rule.libraries.includes(library.project_id)) return ask(`the library ${library.name} is not in the rule`);
  if (!request.provenance_known) return ask("the server did not say who reviewed it");
  const reviewers = independentReviewerCount(request);
  if (reviewers < rule.minimum_reviewers) {
    return ask(`${String(reviewers)} reviewer(s) besides the author; the rule needs ${String(rule.minimum_reviewers)}`);
  }
  if (!(rule.runtimes as readonly string[]).includes(request.runtime)) return ask(`the runtime ${request.runtime} is not in the rule`);
  if (!(rule.model_use as readonly string[]).includes(request.model_use)) return ask(`model use ${request.model_use} is not in the rule`);
  return {
    kind: "approve",
    rule: `library ${library.name} (${library.project_id}), ${String(reviewers)} reviewer(s) besides the author, ${request.runtime}, model use ${request.model_use}`,
  };
}

/** The rule in one sentence, for the approval page. */
export function describeRule(rule: ToolAutoApprovalConfiguration): string {
  if (rule.libraries.length === 0) return "Automatic approval is off. You can write a rule in connector.toml under [tool_consent.auto_approve].";
  return (
    `Tool versions of the libraries ${rule.libraries.join(", ")} are approved without asking when at least ` +
    `${String(rule.minimum_reviewers)} people besides the author reviewed them, they run in ${rule.runtimes.join(" or ")} ` +
    `and their model use is ${rule.model_use.join(" or ")}. Whether a run may read the workspace stays your permission ` +
    "profile's decision. This trusts the review and the server's account of it; a sandbox for tools (research task R6) " +
    "is what will make it safe."
  );
}
