import { describe, expect, it } from "vitest";
import type { RouteOption } from "../../../api/threads/routeOptions";
import type { ThreadSettings } from "../../../api/threads/liveMessages";
import type { ListedConnector } from "../../../api/connectorsApi";
import { hasOnlyDefaultReplyTools, MAXIMUM_FALLBACK_ROUTES, movedFallback, replyLacksTools, routeChoicesOf, routeFitOf, settingsWithChoice, suggestedProfile, withFallback, type TurnRoute } from "./routeChoices";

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
  runsEveryTurn: true,
  hostPaysAllowed: false,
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
  runsEveryTurn: false,
  hostPaysAllowed: false,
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
      runsEveryTurn: true,
    };
    expect(routeFitOf([unknownOnly], unknownOnly.route)).toEqual({
      kind: "uncertain",
      gaps: [{ stepKey: "annotate", capability: "context_tokens", known: "unknown", hint: 200000 }],
    });
    expect(routeFitOf([{ ...unknownOnly, available: false }], unknownOnly.route)).toMatchObject({ kind: "lacks" });
  });
});

describe("the permission profile Go live… suggests (Q-81)", () => {
  const profiles = [
    { name: "dmw_tools_only", itemToolsWorkspace: "none" },
    { name: "my-corpus", itemToolsWorkspace: "read" },
  ] as const;

  it("keeps the Thread's own profile when no step reads a workspace file", () => {
    expect(suggestedProfile(profiles, "dmw_tools_only", [])).toBe("dmw_tools_only");
  });

  it("switches to a profile that opens the workspace to tools when a step needs it", () => {
    expect(suggestedProfile(profiles, "dmw_tools_only", ["choose_document"])).toBe("my-corpus");
  });

  it("keeps the Thread's own profile when it opens the workspace already, or when none does", () => {
    expect(suggestedProfile([...profiles, { name: "notes", itemToolsWorkspace: "read_write" }], "notes", ["choose_document"])).toBe("notes");
    expect(suggestedProfile([profiles[0]], "dmw_tools_only", ["choose_document"])).toBe("dmw_tools_only");
  });

  it("falls back to the first offered profile when the Thread's is not on this connector", () => {
    expect(suggestedProfile(profiles, "gone", [])).toBe("dmw_tools_only");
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
    expect(settingsWithChoice(settings, { connectorId: "c", route: claude, permissionProfile: "dmw_tools_only", fallbackRoutes: [], dropsDefaultReplyTools: false, hostPaysServerKeys: false })).toBeNull();
    expect(settingsWithChoice(settings, { connectorId: "c", route: claude, permissionProfile: "dmw_tools_only", fallbackRoutes: [codex, kisski], dropsDefaultReplyTools: false, hostPaysServerKeys: false })).toMatchObject({
      route: claude,
      fallback_routes: [codex, kisski],
    });
  });
});

describe("an API route Go live… cannot use", () => {
  it("says the key is missing, though the connector reports such a route as failed", () => {
    const route = { routeId: "kisski", status: "failed", baseUrlHost: "chat-ai.academiccloud.de", keyPresent: false, models: [], api: "openai_compatible", providerState: null, problem: "no key" } as const;
    const connector = { status: { agents: [], apiRoutes: [route, { ...route, routeId: "openai", keyPresent: true }] } } as unknown as ListedConnector;
    expect(routeChoicesOf(connector).map((choice) => choice.unavailableBecause)).toEqual(["no_key", "failed"]);
  });
});

describe("the memory tools a new Thread's replies start with", () => {
  const textOnly: RouteOption = {
    ...KNOWN,
    route: { kind: "api_key", route_id: "kisski", model_id: "text-only" },
    fits: [{ stepKey: null, requirements: [], gaps: [{ capability: "tools", known: "no" }] }],
    runsEveryTurn: false,
  };
  const stepGap: RouteOption = { ...textOnly, fits: [{ stepKey: "annotate", requirements: [], gaps: [{ capability: "tools", known: "no" }] }] };
  const claude: TurnRoute = { kind: "agent", agent_id: "claude-code", model_id: null };
  const settings = (dmw: string[]) => ({ route: null, permission_profile: "dmw_tools_only", fallback_routes: [], reply_tools: { dmw, skill_servers: [], agent_skills: [] } }) as unknown as ThreadSettings;
  const choice = { connectorId: "c", route: textOnly.route, permissionProfile: "dmw_tools_only", fallbackRoutes: [], dropsDefaultReplyTools: true, hostPaysServerKeys: false } as const;

  it("recognises only the defaults, never an empty or a widened list", () => {
    expect(hasOnlyDefaultReplyTools(["search_memories", "read_memories"])).toBe(true);
    expect(hasOnlyDefaultReplyTools(["read_memories"])).toBe(true);
    expect(hasOnlyDefaultReplyTools([])).toBe(false);
    expect(hasOnlyDefaultReplyTools(["read_memories", "save_memory"])).toBe(false);
  });

  it("lets a route without tools fit once the defaults come off, but only for reply turns", () => {
    expect(routeFitOf([textOnly], textOnly.route)).toMatchObject({ kind: "lacks" });
    expect(routeFitOf([textOnly], textOnly.route, true)).toEqual({ kind: "fits" });
    expect(routeFitOf([stepGap], stepGap.route, true)).toMatchObject({ kind: "lacks", gaps: [{ stepKey: "annotate", capability: "tools" }] });
    expect(replyLacksTools(textOnly)).toBe(true);
    expect(replyLacksTools(stepGap)).toBe(false);
    expect(replyLacksTools(KNOWN)).toBe(false);
  });

  it("removes the defaults from the reply tools when the host picks a route without tools", () => {
    expect(settingsWithChoice(settings(["search_memories", "read_memories"]), choice)).toMatchObject({ route: textOnly.route, reply_tools: { dmw: [] } });
  });

  it("keeps the defaults for a route with tools, and never touches tools the host chose", () => {
    const keeps = { ...choice, route: claude, dropsDefaultReplyTools: false };
    expect(settingsWithChoice(settings(["search_memories", "read_memories"]), keeps)).toMatchObject({ reply_tools: { dmw: ["search_memories", "read_memories"] } });
    expect(settingsWithChoice(settings(["read_memories", "save_memory"]), choice)).toMatchObject({ reply_tools: { dmw: ["read_memories", "save_memory"] } });
  });
});

describe("the host-pays switch of a server route (ADR-0023)", () => {
  const kisski: TurnRoute = { kind: "api_key", route_id: "kisski", model_id: "fictional-model" };
  const settings = (hostPays: boolean) => ({ route: kisski, permission_profile: "server_dmw_tools", fallback_routes: [], host_pays_server_keys: hostPays, reply_tools: { dmw: [], skill_servers: [], agent_skills: [] } }) as unknown as ThreadSettings;
  const choice = { connectorId: "c", route: kisski, permissionProfile: "server_dmw_tools", fallbackRoutes: [], dropsDefaultReplyTools: false } as const;

  it("changes the settings when the host turns it on or off, and only then", () => {
    expect(settingsWithChoice(settings(false), { ...choice, hostPaysServerKeys: false })).toBeNull();
    expect(settingsWithChoice(settings(false), { ...choice, hostPaysServerKeys: true })).toMatchObject({ host_pays_server_keys: true });
    expect(settingsWithChoice(settings(true), { ...choice, hostPaysServerKeys: false })).toMatchObject({ host_pays_server_keys: false });
  });

  it("treats a Thread whose settings never named it as off", () => {
    const older = { ...settings(false), host_pays_server_keys: undefined } as unknown as ThreadSettings;
    expect(settingsWithChoice(older, { ...choice, hostPaysServerKeys: false })).toBeNull();
  });
});
