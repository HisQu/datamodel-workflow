import { readPageAddress } from "../../approvalPage/pageAddress.js";
import { ToolConsentStore, type ToolConsentRequest } from "../../tools/consent/consentStore.js";
import { requestRows, toolRows, vouchOf, type DetailRow } from "../../tools/consent/describeTool.js";
import { createCommandContext, selectServer, UsageError, type CommonFlags } from "../commandContext.js";
import { ask, printLine } from "../terminal.js";

const usage = "Usage: dmw-connector tools list | approve | page | forget <tool version | tool helpers digest>";

/**
 * `dmw-connector tools`: the PC owner's consent to each tool version before it first runs
 * here (security review H-1; connector.md "Consent to each tool version" and "Tool
 * approval"). `run` records a request when a step needs a version that was never answered;
 * `approve` shows each one and keeps the answer per version; `page` opens the running
 * connector's approval page, signed in; `forget` asks again next time.
 */
export async function toolsCommand(action: string | undefined, toolRef: string | undefined, flags: CommonFlags): Promise<number> {
  const context = createCommandContext(flags);
  const server = selectServer(context, flags);
  const store = new ToolConsentStore(server.directory);
  switch (action) {
    case "list":
      return list(store, server.origin);
    case "approve":
      return await approve(store);
    case "page":
      return await openPage(server.directory, server.origin);
    case "forget":
      if (toolRef === undefined) throw new UsageError(usage);
      // An SDK version is named by its digest; a tool version by its VersionRef.
      if (toolRef.startsWith("sha256-jcs:")) {
        printLine(store.forgetSdk(toolRef) ? "Forgotten: the next run that brings these tool helpers asks again." : "No answer for those tool helpers.");
        return 0;
      }
      printLine(store.forget(toolRef) ? "Forgotten: the next step that uses it asks again." : "No answer for that tool version.");
      return 0;
    default:
      throw new UsageError(usage);
  }
}

/** The commands these lines name carry the server they are about (F118): another may be paired since. */
function list(store: ToolConsentStore, origin: string): number {
  const open = store.openRequests();
  printLine(open.length === 0 ? "No tool waits for your approval." : `${String(open.length)} waiting; answer on the approval page or with \`dmw-connector tools approve --server ${origin}\`:`);
  for (const request of open) printLine(`  ${request.tool_name}  ${request.tool_ref}  (project ${request.project_id})`);
  for (const offer of store.openLibraryOffers()) printLine(`  library ${offer.name} ${offer.version}: ${String(offer.tools.length)} tool versions, approvable together on the page`);
  for (const record of store.answers()) {
    printLine(`  ${record.answer.padEnd(8)}  ${record.tool_name}  ${record.tool_ref}  ${record.answered_at}  ${record.via ?? "terminal"}${record.note === undefined ? "" : `: ${record.note}`}`);
  }
  for (const record of store.sdkAnswers()) {
    printLine(`  ${record.answer.padEnd(8)}  tool helpers ${record.sdk_version}  ${record.sdk_digest}  ${record.answered_at}  ${record.via}`);
  }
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
    const what = request.sdk === undefined || request.sdk === null ? "this tool version" : request.target.tool_ref === undefined ? "these tool helpers" : "this tool version with these tool helpers";
    const answer = await ask(`Run ${what} on this PC? [y]es, [n]o and do not ask again, Enter to decide later: `);
    if (answer !== "y" && answer !== "n") continue;
    // The first answer wins (TA-6): the page or the web app may have answered while this one waited.
    if (!store.answerWhileWaiting(request.target, answer === "y" ? "approved" : "denied", new Date(), "terminal", request.request_id)) {
      printLine("It was answered meanwhile, on the approval page or in the web app; this answer is not recorded.");
      continue;
    }
    printLine(answer === "y" ? "Approved. The step runs by itself." : "Declined. Steps that use it fail on this PC.");
  }
  return 0;
}

/** Asks the running connector to open its page, signed in; the link never passes through here. */
export async function openPage(serverDirectory: string, origin: string): Promise<number> {
  const address = readPageAddress(serverDirectory);
  const commands = `\`dmw-connector run --server ${origin}\`, or use \`dmw-connector tools approve --server ${origin}\``;
  if (address === null) {
    printLine(`No connector runs an approval page for this server. Start ${commands}.`);
    return 1;
  }
  const response = await fetch(new URL("api/sign-in-link", address.url), { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" }).catch(() => null);
  if (response === null) {
    printLine(`The connector's page at ${address.url} does not answer. Start ${commands}.`);
    return 1;
  }
  if (response.status !== 202) {
    printLine(`The connector did not send a link (HTTP ${String(response.status)}); try again in a few seconds.`);
    return 1;
  }
  // A connector from before `browser_opened` does not say; it may or may not have opened the browser.
  const answer = (await response.json().catch(() => ({}))) as { browser_opened?: unknown };
  printLine(
    answer.browser_opened === true
      ? `The connector opened ${address.url} in your browser, signed in. If no page opened, use the link it printed in its window.`
      : answer.browser_opened === false
        ? "The connector printed a one-time sign-in link in its window (open_browser = \"never\"). Open it in your browser."
        : "The connector printed a one-time sign-in link in its window, and may have opened it in your browser. If no signed-in page opened, open that link.",
  );
  return 0;
}

/** What the PC owner sees before answering, as on the approval page: who vouches for the version, what it installs, uses and reads. */
export function describeRequest(request: ToolConsentRequest): string[] {
  const rows: DetailRow[] = [["Tool", request.tool_name], ["Vouched", vouchOf(request).text], ...toolRows(request), ...requestRows(request)];
  return rows.map(([label, value]) => `${label.padEnd(13)} ${value}`);
}
