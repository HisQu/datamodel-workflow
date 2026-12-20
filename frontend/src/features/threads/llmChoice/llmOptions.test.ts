import { describe, expect, it } from "vitest";
import type { ListedConnector } from "../../../api/connectorsApi";
import type { RouteUnavailability } from "../../../api/connectorStatus";
import type { ThreadSettings } from "../../../api/threads/liveMessages";
import type { RouteOption, RouteOptionListing } from "../../../api/threads/routeOptions";
import {
  isStarred,
  llmOptionsOf,
  matchesSearch,
  offeredOn,
  permissionModeRoute,
  withEffort,
  withoutEffort,
} from "./llmOptions";
import { settingsWithStepRoute, stepsWithOwnRoute } from "./stepRoutes";

function pc(connectorId: string, label: string): ListedConnector {
  return {
    connectorId,
    state: "active",
    name: label,
    givenName: null,
    device: { label },
    status: {
      online: true,
      agents: [
        {
          agentId: "codex",
          status: "ready",
          unavailableBecause: null,
          title: "Codex",
          models: [
            { modelId: "fictional-large", displayName: "Fictional Large" },
            { modelId: "fictional-small", displayName: "Fictional Small" },
          ],
          modelsObservedAt: null,
          defaultModelId: "fictional-large",
          reasoningEfforts: [{ effortId: "high", displayName: "High" }],
        },
      ],
      apiRoutes: [
        {
          routeId: "office-key",
          status: "ready",
          baseUrlHost: "api.example.invalid",
          keyPresent: true,
          models: [{ modelId: "fictional-api", displayName: "Fictional API" }],
          unavailableBecause: "blocked",
        },
      ],
    },
  } as unknown as ListedConnector;
}

function listing(options: readonly RouteOption[] = []): RouteOptionListing {
  return {
    reportReceivedAt: null,
    overridesUsed: [],
    options,
    workspaceFileSteps: [],
    suggestedPermissionProfile: "standard",
    needsRoute: true,
  };
}

const SMALL_SHORT: RouteOption = {
  route: { kind: "agent", agent_id: "codex", model_id: "fictional-small" },
  available: true,
  unavailableReason: null,
  routeIdentity: "codex",
  capabilities: [],
  fits: [{ stepKey: "tag", requirements: [], gaps: [{ capability: "context_tokens", known: "no" }] }],
  runsEveryTurn: false,
  dropsDefaultReplyTools: false,
};

describe("what the LLM picker offers (F106, Design C)", () => {
  // Spec: discover-provider-facts; T3 Code's picker groups by provider instance.
  it("lists every discovered LLM under its PC and route, the agent's default named first", () => {
    const options = llmOptionsOf([{ connector: pc("pc-a", "Anna's PC"), listing: listing() }]);

    expect(
      options.map((option) => [option.group, option.modelName ?? `default:${String(option.defaultModelName)}`]),
    ).toEqual([
      ["Anna's PC › Codex (codex)", "default:Fictional Large"],
      ["Anna's PC › Codex (codex)", "Fictional Large"],
      ["Anna's PC › Codex (codex)", "Fictional Small"],
      ["Anna's PC › office-key (api.example.invalid)", "Fictional API"],
    ]);
  });

  // Spec: requirements pattern B (F102): the server's verdict, never the browser's.
  it("takes whether an LLM falls short from the server's step options, and the server's blocked key", () => {
    const options = llmOptionsOf([{ connector: pc("pc-a", "Anna's PC"), listing: listing([SMALL_SHORT]) }]);
    const small = options.find((option) => option.route.model_id === "fictional-small");
    const api = options.find((option) => option.route.kind === "api_key");

    expect(small?.fit).toMatchObject({ kind: "lacks", gaps: [{ capability: "context_tokens", known: "no" }] });
    expect(api?.unavailableBecause).toBe("blocked");
  });

  // Spec: Johannes, 3 Nov 16:51: "Standard" is the preferred level, as module C answers it per route.
  it("names the level Standard runs with from the server's answer for that route only", () => {
    const standard: RouteOption = {
      ...SMALL_SHORT,
      route: { kind: "agent", agent_id: "codex", model_id: null },
      fits: [],
      runsEveryTurn: true,
      standardReasoningEffort: "high",
    };
    const options = llmOptionsOf([{ connector: pc("pc-a", "Anna's PC"), listing: listing([standard, SMALL_SHORT]) }]);

    expect(options.find((option) => option.route.model_id === null)?.standardEffort).toEqual({
      effortId: "high",
      displayName: "High",
    });
    expect(options.find((option) => option.route.model_id === "fictional-small")?.standardEffort).toBeNull();
  });

  // Spec: F106 question 4: a star follows the LLM on its route (agent or provider), not the PC.
  it("stars an LLM on its route, so the same agent's LLM is starred on every PC", () => {
    const [onA, onB] = [pc("pc-a", "Anna's PC"), pc("pc-b", "Office PC")].map((connector) =>
      llmOptionsOf([{ connector, listing: listing() }]).find((option) => option.route.model_id === "fictional-large"),
    );
    const stars = onA?.star === null || onA === undefined ? [] : [onA.star];

    expect(onA?.star).toEqual({ routeKind: "agent", route: "codex", modelId: "fictional-large" });
    expect(isStarred(stars, onB?.star ?? null)).toBe(true);
    const api = llmOptionsOf([{ connector: pc("pc-a", "Anna's PC"), listing: listing() }]).find(
      (option) => option.route.kind === "api_key",
    );
    expect(api?.star).toEqual({ routeKind: "api_key", route: "api.example.invalid", modelId: "fictional-api" });
  });

  it("finds an LLM by any word of its name, route or PC", () => {
    const [large] = llmOptionsOf([{ connector: pc("pc-a", "Anna's PC"), listing: listing() }]).filter(
      (option) => option.modelName === "Fictional Large",
    );

    expect(large !== undefined && matchesSearch(large, "anna large")).toBe(true);
    expect(large !== undefined && matchesSearch(large, "small")).toBe(false);
  });

  // Spec: F106 question 3 with CP-11 (SOT-06a): an LLM the PC doesn't run stops the step, as the server's route options answer for the chosen one; never the report's model list.
  it("knows whether the PC runs a chosen LLM from the server's answer", () => {
    // The agent lists no models: the server runs any one named (`route_unavailability`), so the browser mustn't refuse it.
    const listsNone = {
      connectorId: "pc-a",
      state: "active",
      name: "Anna's PC",
      device: { label: "Anna's PC" },
      status: {
        online: true,
        agents: [
          {
            agentId: "codex",
            status: "ready",
            unavailableBecause: null,
            title: "Codex",
            models: [],
            reasoningEfforts: [],
          },
        ],
        apiRoutes: [],
      },
    } as unknown as ListedConnector;
    const explicit = { kind: "agent", agent_id: "codex", model_id: "fictional-explicit" } as const;
    const served = (unavailableReason: RouteUnavailability | null) => ({
      connector: listsNone,
      listing: listing([{ ...SMALL_SHORT, route: explicit, available: unavailableReason === null, unavailableReason }]),
    });

    expect(offeredOn(explicit, served(null))).toBe(true);
    expect(offeredOn(withEffort(explicit, "high"), served(null))).toBe(true);
    expect(offeredOn(explicit, served("model_unavailable"))).toBe(false);
    expect(offeredOn(explicit, { connector: listsNone, listing: listing() })).toBe(false);
    expect(offeredOn(explicit, undefined)).toBe(false);
  });

  it("carries a reasoning effort on an agent route only, and matches the server's options without it", () => {
    const route = withEffort({ kind: "agent", agent_id: "codex", model_id: null }, "high");

    expect(route).toEqual({ kind: "agent", agent_id: "codex", model_id: null, reasoning_effort: "high" });
    expect(withoutEffort(route)).toEqual({ kind: "agent", agent_id: "codex", model_id: null });
    expect(withEffort({ kind: "api_key", route_id: "office-key", model_id: "m" }, "high")).toEqual({
      kind: "api_key",
      route_id: "office-key",
      model_id: "m",
    });
  });
});

describe("a step's own LLM in the Thread's settings (F106, Design C)", () => {
  const settings = {
    route: { kind: "agent", agent_id: "codex", model_id: null },
    step_routes: {},
  } as unknown as ThreadSettings;

  // Spec: the Thread's settings are the one owner; the default fills every step without its own.
  it("sets a step's own route and takes it off again, leaving the Thread's default", () => {
    const own = settingsWithStepRoute(settings, "tag", { kind: "api_key", route_id: "office-key", model_id: "m" });
    const back = settingsWithStepRoute(own, "tag", null);

    expect(own.step_routes).toEqual({ tag: { kind: "api_key", route_id: "office-key", model_id: "m" } });
    expect(stepsWithOwnRoute(own)).toBe(1);
    expect(back.step_routes).toEqual({});
    expect(back.route).toEqual(settings.route);
  });
});

describe("the route the Run's permission mode is shown for (TA-3)", () => {
  // Spec: Sol round 1, F6: one mode for the Run, shown while any of its routes runs on an agent; an API-key default with
  // an agent step still shows it, judged by that step's agent.
  it("is the default's agent route, else the first step's own agent route, else none", () => {
    const agent = { kind: "agent", agent_id: "codex", model_id: null } as const;
    const apiKey = { kind: "api_key", route_id: "fictional-key", model_id: "fictional-large" } as const;
    expect(permissionModeRoute(agent, {})).toBe(agent);
    expect(permissionModeRoute(apiKey, { extract: agent })).toBe(agent);
    expect(permissionModeRoute(apiKey, { extract: apiKey })).toBeNull();
    expect(permissionModeRoute(null, {})).toBeNull();
  });
});
