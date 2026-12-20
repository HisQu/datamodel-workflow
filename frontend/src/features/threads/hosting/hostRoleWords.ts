import type { ThreadOverview } from "../../../api/threads/threadDecoders";

/** The host role's texts that say where the Run would run, by what they are for. */
type HostRoleText =
  | "offerTitle"
  | "offerExplanation"
  | "accept"
  | "takeOver"
  | "askTitle"
  | "askExplanation"
  | "requestFrom"
  | "handOffTitle"
  | "handOffDescription"
  | "nonePaired";

/** On a Run whose agent runs on a DMW Connector, the role is running it on one's PC, with one's subscription. */
const AGENT_ON_A_PC: Readonly<Record<HostRoleText, string>> = {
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

/** On a Run whose tools run on a DMW Connector but that uses no LLM, the role runs those tools on one's PC: no agent, account or subscription. */
const TOOLS_ON_A_PC: Readonly<Record<HostRoleText, string>> = {
  ...AGENT_ON_A_PC,
  offerExplanation: "threads.pcTools.offerExplanation",
  askExplanation: "threads.pcTools.askExplanation",
  handOffDescription: "threads.pcTools.handOffDescription",
  nonePaired: "threads.pcTools.nonePaired",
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
 * The key of a host-role text for this Run, by module C's `needs`: PC words only where a step runs on a DMW Connector,
 * and agent and subscription words only where it also uses an LLM, so the offer, the ask, a request, the hand-off and
 * taking it over never claim a PC, an agent or a subscription a Run doesn't use (Sol on 09cfe156d, P2 1; walk 6 on
 * a4086e0a7; Sol on a7efba949, P2 2).
 */
export function hostRoleText(overview: Pick<ThreadOverview, "needs">, text: HostRoleText): string {
  const { connector, llm } = overview.needs;
  return (!connector ? THE_ROLE : llm ? AGENT_ON_A_PC : TOOLS_ON_A_PC)[text];
}
