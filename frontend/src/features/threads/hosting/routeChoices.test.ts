import { describe, expect, it } from "vitest";
import type { RouteOption } from "../../../api/threads/routeOptions";
import type { ThreadSettings } from "../../../api/threads/liveMessages";
import type { ListedConnector } from "../../../api/connectorsApi";
import { MAXIMUM_FALLBACK_ROUTES, movedFallback, routeChoicesOf, routeFitOf, settingsWithChoice, withFallback, type TurnRoute } from "./routeChoices";

const KNOWN: RouteOption = {
  route: { kind: "agent", agent_id: "fake", model_id: "fake-model-a" },
  available: true,
  unavailableReason: null,
  routeIdentity: "fake-agent",
  capabilities: [],
  fits: [
    { stepKey: null, requirements: [], gaps: [] },
    { stepKey: "annotate", requirements: [], gaps: [] },
  ],
  runsEveryTurn: true, dropsDefaultReplyTools: false,
};

const UNLISTED: RouteOption = {
  route: { kind: "agent", agent_id: "unlisted", model_id: null },
  available: true,
  unavailableReason: null,
  routeIdentity: "unlisted-agent",
  capabilities: [],
  fits: [
    { stepKey: null, requirements: [], gaps: [{ capability: "text", known: "unknown" }] },
    {
      stepKey: "annotate",
      requirements: [],
      gaps: [
        { capability: "tools", known: "unknown" },
        { capability: "reasoning", known: "no" },
      ],
    },
  ],
  runsEveryTurn: false, dropsDefaultReplyTools: false,
};

describe("how a route fits the Thread's turns (Q-63)", () => {
  it("is unchecked until the server answered, or for a route it did not list", () => {
    expect(routeFitOf(null, KNOWN.route)).toEqual({ kind: "unchecked" });
    expect(routeFitOf([KNOWN], { kind: "api_key", route_id: "elsewhere", model_id: "m" })).toEqual({ kind: "unchecked" });
    expect(routeFitOf([KNOWN], null)).toEqual({ kind: "unchecked" });
  });

  it("fits when the server found every turn's capabilities", () => {
    expect(routeFitOf([KNOWN, UNLISTED], { kind: "agent", agent_id: "fake", model_id: "fake-model-a" })).toEqual({ kind: "fits" });
  });

  it("names each turn's gaps, and keeps unknown apart from lacking", () => {
    expect(routeFitOf([KNOWN, UNLISTED], { kind: "agent", agent_id: "unlisted", model_id: null })).toEqual({
      kind: "lacks",
      gaps: [
        { stepKey: null, capability: "text", known: "unknown", hint: null },
        { stepKey: "annotate", capability: "tools", known: "unknown", hint: null },
        { stepKey: "annotate", capability: "reasoning", known: "no", hint: null },
      ],
    });
  });

  it("warns without blocking when what is missing is only unknown (D17)", () => {
    // The agent's estimate travels with the gap, to be shown, never matched (R2-1).
    const estimated = { capability: "context_tokens", equals: null, atLeast: 32000, outcome: "unknown", matchedKey: null, source: null, evidence: null, hint: 200000 } as const;
    const unknownOnly: RouteOption = {
      ...UNLISTED,
      fits: [{ stepKey: "annotate", requirements: [estimated], gaps: [{ capability: "context_tokens", known: "unknown" }] }],
      runsEveryTurn: true, dropsDefaultReplyTools: false,
    };
    expect(routeFitOf([unknownOnly], unknownOnly.route)).toEqual({
      kind: "uncertain",
      gaps: [{ stepKey: "annotate", capability: "context_tokens", known: "unknown", hint: 200000 }],
    });
    expect(routeFitOf([{ ...unknownOnly, available: false, runsEveryTurn: false }], unknownOnly.route)).toMatchObject({ kind: "lacks" });
  });
});

describe("the fallback routes Go live… keeps (Q-93, Q-96)", () => {
  const claude: TurnRoute = { kind: "agent", agent_id: "claude-code", model_id: null };
  const codex: TurnRoute = { kind: "agent", agent_id: "codex", model_id: null };
  const kisski: TurnRoute = { kind: "api_key", route_id: "kisski", model_id: "fictional-model" };

  it("adds a route at the end, never the Thread's own, twice, or beyond the server's limit", () => {
    expect(withFallback([], claude, codex)).toEqual([codex]);
    expect(withFallback([codex], claude, kisski)).toEqual([codex, kisski]);
    expect(withFallback([codex], claude, claude)).toEqual([codex]);
    expect(withFallback([codex], claude, { ...codex })).toEqual([codex]);
    const full = Array.from({ length: MAXIMUM_FALLBACK_ROUTES }, (_, index): TurnRoute => ({ kind: "api_key", route_id: "kisski", model_id: `m${String(index)}` }));
    expect(withFallback(full, claude, codex)).toBe(full);
  });

  it("moves a route up or down, and leaves the ends alone", () => {
    expect(movedFallback([codex, kisski], 1, -1)).toEqual([kisski, codex]);
    expect(movedFallback([codex, kisski], 0, 1)).toEqual([kisski, codex]);
    const routes = [codex, kisski];
    expect(movedFallback(routes, 0, -1)).toBe(routes);
    expect(movedFallback(routes, 1, 1)).toBe(routes);
  });

  it("changes the settings only when the route, profile or fallbacks differ", () => {
    const settings = { route: claude, permission_profile: "dmw_tools_only", fallback_routes: [] } as unknown as ThreadSettings;
    expect(settingsWithChoice(settings, { connectorId: "c", route: claude, permissionProfile: "dmw_tools_only", fallbackRoutes: [], dropsDefaultReplyTools: false })).toBeNull();
    expect(settingsWithChoice(settings, { connectorId: "c", route: claude, permissionProfile: "dmw_tools_only", fallbackRoutes: [codex, kisski], dropsDefaultReplyTools: false })).toMatchObject({
      route: claude,
      fallback_routes: [codex, kisski],
    });
  });

  // Spec: agent-profiles.md AP-6: the host can choose DMW only for the Thread; AP-1: the default is the host's own setup + DMW.
  it("changes the settings when the host chooses DMW only, and only then", () => {
    const settings = { route: claude, permission_profile: "dmw_tools_only", fallback_routes: [], agent_setup: "extend" } as unknown as ThreadSettings;
    const own = { connectorId: "c", route: claude, permissionProfile: "dmw_tools_only", fallbackRoutes: [], dropsDefaultReplyTools: false, agentSetup: "extend" } as const;
    expect(settingsWithChoice(settings, own)).toBeNull();
    expect(settingsWithChoice(settings, { ...own, agentSetup: "dmw_only" })).toMatchObject({ route: claude, agent_setup: "dmw_only" });
  });
});

// Spec: CP-11: whether a route can run now is the server's answer, the one dispatch uses; the browser words it and decides nothing.
describe("an API route Go live… cannot use", () => {
  it("takes why from the server, whatever the report's own fields say", () => {
    const route = { routeId: "kisski", status: "ready", baseUrlHost: "chat-ai.academiccloud.de", keyPresent: true, models: [], api: "openai_compatible", providerState: null, problem: null, unavailableBecause: "no_key" } as const;
    const connector = { status: { agents: [], apiRoutes: [route, { ...route, routeId: "openai", unavailableBecause: null }] } } as unknown as ListedConnector;
    expect(routeChoicesOf(connector).map((choice) => choice.unavailableBecause)).toEqual(["no_key", null]);
  });
});

// Spec: Sol round 3 R3: whether the default memory tools come off a route is the server's answer
// (route options, `dropsDefaultReplyTools`); the browser keeps no copy of the rule.
describe("the memory tools a new Thread's replies start with", () => {
  const textOnly: RouteOption = {
    ...KNOWN,
    route: { kind: "api_key", route_id: "kisski", model_id: "text-only" },
    fits: [{ stepKey: null, requirements: [], gaps: [] }],
    runsEveryTurn: true,
    dropsDefaultReplyTools: true,
  };
  const claude: TurnRoute = { kind: "agent", agent_id: "claude-code", model_id: null };
  const settings = (dmw: string[]) => ({ route: null, permission_profile: "dmw_tools_only", fallback_routes: [], reply_tools: { dmw, skill_servers: [], agent_skills: [] } }) as unknown as ThreadSettings;
  const choice = { connectorId: "c", route: textOnly.route, permissionProfile: "dmw_tools_only", fallbackRoutes: [], dropsDefaultReplyTools: true } as const;

  it("takes the server's fits as they are: where the defaults come off, the replies fit without them", () => {
    expect(routeFitOf([textOnly], textOnly.route)).toEqual({ kind: "fits" });
  });

  it("removes the defaults from the reply tools exactly where the server says they come off", () => {
    expect(settingsWithChoice(settings(["search_memories", "read_memories"]), choice)).toMatchObject({ route: textOnly.route, reply_tools: { dmw: [] } });
    const keeps = { ...choice, route: claude, dropsDefaultReplyTools: false };
    expect(settingsWithChoice(settings(["search_memories", "read_memories"]), keeps)).toMatchObject({ reply_tools: { dmw: ["search_memories", "read_memories"] } });
  });

  // Spec: Sol R3 S6: going live with no route (no agent step left) keeps the Thread's own route as its setting, as automatic hosting does.
  it("keeps the Thread's own route when the choice carries none", () => {
    const withRoute = { ...settings([]), route: claude } as ThreadSettings;
    expect(settingsWithChoice(withRoute, { ...choice, route: null, dropsDefaultReplyTools: false })).toBeNull();
    expect(settingsWithChoice(withRoute, { ...choice, route: null, dropsDefaultReplyTools: false, permissionProfile: "reviewed" })).toMatchObject({ route: claude, permission_profile: "reviewed" });
  });
});
