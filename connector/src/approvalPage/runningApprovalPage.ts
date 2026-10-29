import type { ToolConsentConfiguration } from "../config/generated/connectorConfiguration.js";
import type { Logger } from "../logging/logger.js";
import type { PageOpening, PageSection } from "../protocol/messages.js";
import type { ToolConsentStore } from "../tools/consent/consentStore.js";
import type { AgentControl } from "./agentControl.js";
import type { ApiKeyControl } from "./apiKeyControl.js";
import { ApprovalPageServer } from "./approvalPageServer.js";
import { Throttle } from "./pageAccess.js";
import { openInBrowser, removePageAddress, writePageAddress } from "./pageAddress.js";
import type { ToolRuntimeControl } from "./toolRuntimeControl.js";

/** Opening the browser unasked happens at most this often. */
const unpromptedOpenIntervalMilliseconds = 10 * 60 * 1000;

/** The approval page as `run` holds it: its address, and what to do when a tool waits. */
export interface RunningApprovalPage {
  /** `null` when the page is turned off or could not listen. */
  readonly url: string | null;
  /** A tool version waits: print a fresh sign-in link, and open it if the owner allowed that. */
  toolWaits(): void;
  /**
   * The person asked for the page from the tray's menu or from the web app through the server
   * (`page.open`, F85): open it at `section` with a fresh
   * one-time sign-in link, which only the connector can make. It opens at most every few
   * seconds; when no browser can open, the link is printed instead.
   */
  openSignedIn(section: PageSection): Promise<PageOpening>;
  stop(): Promise<void>;
}

const noPage: RunningApprovalPage = { url: null, toolWaits: () => undefined, openSignedIn: () => Promise.resolve("no_page"), stop: () => Promise.resolve() };

const requestedOpenIntervalMilliseconds = 5 * 1000;

/**
 * Starts the page for `run` (connector.md TA-1). Sign-in links go to the owner's terminal
 * (`say`) and browser only, never to the log or the server.
 */
export async function startApprovalPage(
  settings: ToolConsentConfiguration,
  store: ToolConsentStore,
  serverDirectory: string,
  webAppOrigin: string,
  logger: Logger,
  say: (line: string) => void,
  open: (url: string) => Promise<boolean> = openInBrowser,
  agents?: AgentControl,
  toolRuntimes?: ToolRuntimeControl,
  apiKeys?: ApiKeyControl,
): Promise<RunningApprovalPage> {
  if (!settings.page.enabled) return noPage;
  let page: ApprovalPageServer;
  try {
    page = await ApprovalPageServer.start(settings.page.port, {
      store,
      settings,
      webAppOrigin,
      logger: logger.child({ component: "approval_page" }),
      ...(agents === undefined ? {} : { agents }),
      ...(toolRuntimes === undefined ? {} : { toolRuntimes }),
      ...(apiKeys === undefined ? {} : { apiKeys }),
      onSignInLinkRequested: (link) => {
        say(`Sign-in link for the tool approval page (one use, 10 minutes): ${link}`);
        // `never` means the link is only printed: no browser opens, asked or not.
        if (settings.page.open_browser === "never") return Promise.resolve(false);
        return open(link);
      },
    });
  } catch (error) {
    logger.log("warn", "approval_page_unavailable", { problem: error instanceof Error ? error.message : "unknown" });
    // Commands it advertises name its server: another may have been paired since it started (F118).
    say(`The tool approval page could not start; approve tools with \`dmw-connector tools approve --server ${webAppOrigin}\`.`);
    return noPage;
  }
  writePageAddress(serverDirectory, page.url);
  logger.log("info", "approval_page_listening", { url: page.url });
  say(`Tool approvals and agents on this PC: ${page.url} (sign in with the link printed when a tool waits, or \`dmw-connector tools page --server ${webAppOrigin}\`).`);
  const unprompted = new Throttle(unpromptedOpenIntervalMilliseconds);
  const requested = new Throttle(requestedOpenIntervalMilliseconds);
  return {
    url: page.url,
    toolWaits() {
      const link = page.signInLink();
      say(`Approve it on this PC: ${link}`);
      if (settings.page.open_browser === "on_request" && unprompted.tryNow()) void open(link);
    },
    async openSignedIn(section) {
      const printLink = () => {
        const link = `${page.signInLink()}&section=${section}`;
        say(`Sign-in link for this PC's agents and approvals (one use, 10 minutes): ${link}`);
        return link;
      };
      // `never` means no browser opens, asked or not; with nothing to open, nothing waits.
      if (settings.page.open_browser === "never") {
        printLink();
        return "browser_never";
      }
      if (!requested.tryNow()) return "too_soon";
      // Printed first, so a browser that fails to start leaves the link in the window.
      return (await open(printLink())) ? "opened" : "no_browser";
    },
    async stop() {
      removePageAddress(serverDirectory);
      await page.stop();
    },
  };
}
