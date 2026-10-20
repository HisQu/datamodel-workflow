import { ToolConsentStore, type ToolConsentRequest } from "../../tools/consent/toolConsent.js";
import { createCommandContext, selectServer, UsageError, type CommonFlags } from "../commandContext.js";
import { ask, printLine } from "../terminal.js";

const usage = "Usage: dmw-connector tools list | approve | forget <tool version>";

/**
 * `dmw-connector tools`: the PC owner's consent to each tool version before it first runs
 * here (security review H-1; connector.md "Consent to each tool version"). `run` records a
 * request when a step needs a version that was never answered; `approve` shows each one
 * and keeps the answer per version; `forget` asks again next time.
 */
export async function toolsCommand(action: string | undefined, toolRef: string | undefined, flags: CommonFlags): Promise<number> {
  const context = createCommandContext(flags);
  const server = selectServer(context, flags);
  const store = new ToolConsentStore(server.directory);
  switch (action) {
    case "list":
      return list(store, context.configuration.tool_consent.mode);
    case "approve":
      return await approve(store);
    case "forget":
      if (toolRef === undefined) throw new UsageError(usage);
      printLine(store.forget(toolRef) ? "Forgotten: the next step that uses it asks again." : "No answer for that tool version.");
      return 0;
    default:
      throw new UsageError(usage);
  }
}

function list(store: ToolConsentStore, mode: string): number {
  printLine(`Asking before a tool version first runs: ${mode} ([tool_consent] in connector.toml).`);
  const open = store.openRequests();
  printLine(open.length === 0 ? "No tool waits for your approval." : `${String(open.length)} waiting; answer with \`dmw-connector tools approve\`:`);
  for (const request of open) printLine(`  ${request.tool_name}  ${request.tool_ref}  (project ${request.project_id})`);
  for (const record of store.answers()) printLine(`  ${record.answer.padEnd(8)}  ${record.tool_name}  ${record.tool_ref}  ${record.answered_at}`);
  return 0;
}

async function approve(store: ToolConsentStore): Promise<number> {
  if (!process.stdin.isTTY) throw new UsageError("Approving a tool needs a terminal: the answer is typed, never passed as an argument.");
  const open = store.openRequests();
  if (open.length === 0) {
    printLine("No tool waits for your approval.");
    return 0;
  }
  for (const request of open) {
    printLine();
    for (const line of describeRequest(request)) printLine(line);
    const answer = await ask("Run this tool version on this PC? [y]es, [n]o and do not ask again, Enter to decide later: ");
    if (answer === "y" || answer === "n") {
      store.answer(request.tool_ref, request.tool_name, answer === "y" ? "approved" : "denied", new Date());
      printLine(answer === "y" ? "Approved. Run the step again in the web app." : "Declined. Steps that use it fail on this PC.");
    }
  }
  return 0;
}

/** What the PC owner sees before answering: who wrote and reviewed the version, and what it installs. */
export function describeRequest(request: ToolConsentRequest): string[] {
  const reviewedByAuthorOnly = request.author !== null && request.reviewers.length > 0 && request.reviewers.every((reviewer) => reviewer === request.author);
  const reviewers = !request.provenance_known
    ? "not sent by the server"
    : request.reviewers.length === 0
      ? "nobody approved it (merged without a review, or seeded)"
      : `${request.reviewers.join(", ")}${reviewedByAuthorOnly ? "  (its author only)" : ""}`;
  const runtime = request.runtime === "python" ? `python ${request.requires_python ?? ""}`.trim() : request.runtime;
  const dependencies =
    request.dependencies.length > 0 ? request.dependencies.join(", ") : request.runtime === "node" ? "none (Node's built-in modules only)" : "none";
  return [
    `Tool          ${request.tool_name}`,
    `Version       ${request.tool_ref}`,
    `Author        ${request.author ?? (request.provenance_known ? "not recorded (seeded content)" : "not sent by the server")}`,
    `Reviewed by   ${reviewers}`,
    `Runtime       ${runtime}`,
    `Dependencies  ${dependencies}`,
    `Project       ${request.project_id}`,
    `Asked         ${request.requested_at}, for Thread ${request.thread_id}`,
  ];
}
