import type { ThreadOverview } from "../../../api/threads/threadDecoders";

/** The host role's texts that say where the Run would run, by what they are for. */
type HostRoleText = "offerTitle" | "offerExplanation" | "accept" | "takeOver" | "askTitle" | "askExplanation" | "requestFrom" | "handOffTitle" | "handOffDescription" | "nonePaired";

/** On a Run a DMW Connector runs, the role is running it on one's PC, with one's subscription. */
const ON_A_PC: Readonly<Record<HostRoleText, string>> = {
  offerTitle: "threads.hostOffer.title",
  offerExplanation: "threads.hostOffer.explanation",
  accept: "threads.hostOffer.accept",
  takeOver: "threads.header.takeOver",
  askTitle: "threads.takeOver.title",
  askExplanation: "threads.takeOver.explanation",
  requestFrom: "threads.header.requestFrom",
  handOffTitle: "threads.handOff.kinds.hostRole.title",
  handOffDescription: "threads.handOff.kinds.hostRole.description",
  nonePaired: "threads.hosting.nonePairedBody",
};

/** On a Run that needs no connector nothing runs on a PC: the role is running its steps; taking it needs one online. */
const THE_ROLE: Readonly<Record<HostRoleText, string>> = {
  offerTitle: "threads.hostRole.offerTitle",
  offerExplanation: "threads.hostRole.offerExplanation",
  accept: "threads.hostRole.accept",
  takeOver: "threads.hostRole.takeOver",
  askTitle: "threads.hostRole.askTitle",
  askExplanation: "threads.hostRole.askExplanation",
  requestFrom: "threads.hostRole.requestFrom",
  handOffTitle: "threads.hostRole.handOffTitle",
  handOffDescription: "threads.hostRole.handOffDescription",
  nonePaired: "threads.hostRole.nonePaired",
};

/**
 * The key of a host-role text for this Run: its PC words only where a step runs on a DMW Connector (module C's `needs`),
 * so the offer, the ask, a request, the hand-off and taking it over without a connector never claim a Run or an agent
 * runs on someone's PC where none does (Sol on 09cfe156d, P2 1; walk 6 on a4086e0a7).
 */
export function hostRoleText(overview: Pick<ThreadOverview, "needs">, text: HostRoleText): string {
  return (overview.needs.connector ? ON_A_PC : THE_ROLE)[text];
}
