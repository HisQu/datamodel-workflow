import { listConnectors, type ListedConnector } from "../../../api/connectorsApi";
import { readNullableString, readObject, readString } from "../../../api/http/jsonDecoding";
import { decodeRoute, listRouteOptions } from "../../../api/threads/routeOptions";
import type { HostOffer, ThreadOverview } from "../../../api/threads/threadDecoders";
import { acceptHostOffer, attachConnector, requestHostRole } from "../../../api/threads/threadHostingApi";
import { readThread } from "../../../api/threads/threadsApi";
import { readStoredString, writeStoredString } from "../../../shared/storage/storedString";
import { changeThreadSettings } from "../data/settingsChanges";
import { hostOfferDecided } from "./incomingHostOffers";
import {
  hasOnlyDefaultReplyTools,
  onlineConnectors,
  optionOf,
  replyLacksTools,
  routeChoicesOf,
  routeFitOf,
  routeOf,
  sameRoute,
  settingsWithChoice,
  suggestedProfile,
  type HostingChoice,
  type TurnRoute,
} from "./routeChoices";

/**
 * Where a Thread runs without asking (F55, decided 27 Oct after lunch). Your own Thread runs
 * on the connector and agent you used last, or on the only ready one; with several ready
 * and none used before, or a route that lacks what the Thread's turns need, you choose. Why
 * someone else's Thread still asks: its agent would run on your PC, subscription and files
 * for everyone in it (T-8, T-9), so taking it over is your explicit step: the host's offer
 * accepted, or your request approved by the host.
 */

/** The connector, route and profile the person last ran a Thread with, in this browser. */
export interface LastHost {
  readonly connectorId: string;
  readonly route: TurnRoute;
  readonly permissionProfile: string | null;
}

const LAST_HOST_STORAGE_KEY = "dmw.lastHost";

export function readLastHost(): LastHost | null {
  const stored = readStoredString(LAST_HOST_STORAGE_KEY);
  if (stored === null) return null;
  try {
    const value = readObject(JSON.parse(stored) as unknown, "last host");
    return { connectorId: readString(value, "connectorId"), route: decodeRoute(readObject(value["route"], "route")), permissionProfile: readNullableString(value, "permissionProfile") };
  } catch {
    return null;
  }
}

function rememberHost(choice: HostingChoice): void {
  const last: LastHost = { connectorId: choice.connectorId, route: choice.route, permissionProfile: choice.permissionProfile };
  writeStoredString(LAST_HOST_STORAGE_KEY, JSON.stringify(last));
}

/** Where a Thread runs without asking, or `null` to leave the choice to the person. */
export function chooseAutomaticHost(connectors: readonly ListedConnector[], last: LastHost | null): LastHost | null {
  const online = onlineConnectors(connectors);
  const lastConnector = last === null ? undefined : online.find((connector) => connector.connectorId === last.connectorId);
  if (last !== null && lastConnector !== undefined && offers(lastConnector, last.route)) {
    return last;
  }
  const ready = online.flatMap((connector) =>
    routeChoicesOf(connector)
      .filter((choice) => choice.unavailableBecause === null)
      // An agent runs its own default model; an API route only when it offers one model.
      .flatMap((choice) => {
        const route = routeOf(choice, choice.kind === "agent" || choice.models.length !== 1 ? null : (choice.models[0]?.modelId ?? null));
        return route === null ? [] : [{ connectorId: connector.connectorId, route, permissionProfile: null }];
      }),
  );
  return ready.length === 1 ? (ready[0] ?? null) : null;
}

/** The connector still offers the route: its agent or API is ready, with the model if one is named. */
function offers(connector: ListedConnector, route: TurnRoute): boolean {
  return routeChoicesOf(connector).some((choice) => {
    if (choice.unavailableBecause !== null) return false;
    const model = route.model_id;
    const routeHere = routeOf(choice, model === null || choice.models.some((candidate) => candidate.modelId === model) ? model : null);
    return sameRoute(routeHere, route);
  });
}

/**
 * The full choice for `host` on this Thread, as the hosting form would make it, or `null`
 * when the route lacks what the Thread's turns need: then the person chooses.
 */
async function automaticChoice(thread: ThreadOverview, connectors: readonly ListedConnector[], host: LastHost): Promise<HostingChoice | null> {
  const connector = connectors.find((candidate) => candidate.connectorId === host.connectorId);
  if (connector === undefined) return null;
  const listing = await listRouteOptions(thread.threadId, host.connectorId);
  const onlyDefaultTools = hasOnlyDefaultReplyTools(thread.settings.reply_tools.dmw);
  if (routeFitOf(listing.options, host.route, onlyDefaultTools).kind === "lacks") return null;
  return {
    connectorId: host.connectorId,
    route: host.route,
    permissionProfile: suggestedProfile(connector.status.permissionProfiles, host.permissionProfile ?? thread.settings.permission_profile, listing.workspaceFileSteps),
    fallbackRoutes: (thread.settings.fallback_routes ?? []).filter((fallback) => !sameRoute(fallback, host.route)),
    dropsDefaultReplyTools: onlyDefaultTools && replyLacksTools(optionOf(listing.options, host.route)),
    hostPaysServerKeys: thread.settings.host_pays_server_keys ?? false,
  };
}

/**
 * The host's choice applied (T-8): a changed route or profile is a logged settings change,
 * then the Thread goes live on the connector. Remembered as the last used, for the next
 * Thread.
 */
export async function applyHostingChoice(thread: ThreadOverview, choice: HostingChoice): Promise<void> {
  const changed = settingsWithChoice(thread.settings, choice);
  if (changed !== null) {
    await changeThreadSettings(thread.threadId, thread.lastEntryNumber, changed, thread.bindings);
  }
  if (thread.attachedConnector !== choice.connectorId || thread.state !== "live") {
    await attachConnector(thread.threadId, choice.connectorId);
  }
  rememberHost(choice);
}

/**
 * Your own saved Thread runs on your connector, where `chooseAutomaticHost` says. `false`
 * when it can't without your choice; the Thread then stays saved.
 */
export async function runOnOwnConnector(threadId: string): Promise<boolean> {
  const [thread, connectors] = await Promise.all([readThread(threadId), listConnectors()]);
  const host = thread.state === "saved" ? chooseAutomaticHost(connectors, readLastHost()) : null;
  const choice = host === null ? null : await automaticChoice(thread, connectors, host);
  if (choice === null) return false;
  await applyHostingChoice(thread, choice);
  return true;
}

/**
 * Take over someone else's Thread (T-9): accept the host's offer with `choice`, then set the
 * route and profile it runs with. The acceptance is conditional on the entry the person saw.
 */
export async function takeOver(offerId: string, choice: HostingChoice, lastEntryNumber: number): Promise<void> {
  const taken = await acceptHostOffer(offerId, choice.connectorId, lastEntryNumber);
  hostOfferDecided(offerId);
  const changed = settingsWithChoice(taken.settings, choice);
  if (changed !== null) {
    await changeThreadSettings(taken.threadId, taken.lastEntryNumber, changed, taken.bindings);
  }
  rememberHost(choice);
}

/** Take over on your last-used or only ready connector; `false` when that needs your choice. */
export async function takeOverAutomatically(offerId: string, thread: ThreadOverview, lastEntryNumber: number): Promise<boolean> {
  const connectors = await listConnectors();
  const host = chooseAutomaticHost(connectors, readLastHost());
  const choice = host === null ? null : await automaticChoice(thread, connectors, host);
  if (choice === null) return false;
  await takeOver(offerId, choice, lastEntryNumber);
  return true;
}

/** What you asked to run with, by Thread, until the host approves: then you set it as the new host. */
const askedWith = new Map<string, HostingChoice>();

/**
 * Take over without an offer (F55): ask the host for their role, to run on `choice`. The
 * host approves with one click (T-9); unanswered, the request expires and you may fork.
 */
export async function askToTakeOver(threadId: string, choice: HostingChoice): Promise<HostOffer> {
  const request = await requestHostRole(threadId, choice.connectorId);
  askedWith.set(threadId, choice);
  return request;
}

/** Ask on your last-used or only ready connector; `null` when that needs your choice. */
export async function askToTakeOverAutomatically(thread: ThreadOverview): Promise<HostOffer | null> {
  const connectors = await listConnectors();
  const host = chooseAutomaticHost(connectors, readLastHost());
  const choice = host === null ? null : await automaticChoice(thread, connectors, host);
  return choice === null ? null : askToTakeOver(thread.threadId, choice);
}

/**
 * Once the host approved your request, you host the Thread: set the route and profile you
 * asked with, as the hosting form would. Nothing when you asked from another page load.
 */
export async function settleTakenOver(thread: ThreadOverview): Promise<void> {
  const choice = askedWith.get(thread.threadId);
  if (choice === undefined || thread.state !== "live") return;
  askedWith.delete(thread.threadId);
  await applyHostingChoice(thread, choice);
}
