import { createInstance } from "i18next";
import { expect, it } from "vitest";
import type { ListedConnector } from "../../../api/connectorsApi";
import threads from "../../../i18n/locales/en/threads.json";
import { agentLevelsOf, levelChoices, STANDARD_LEVEL } from "./reasoningLevels";

function pc(...agents: { agentId: string; title: string | null; efforts: string[] }[]): ListedConnector {
  return {
    status: {
      agents: agents.map(({ agentId, title, efforts }) => ({
        agentId,
        title,
        reasoningEfforts: efforts.map((effortId) => ({ effortId, displayName: effortId.toUpperCase() })),
      })),
    },
  } as unknown as ListedConnector;
}

const i18n = createInstance();
await i18n.init({ lng: "en", resources: { en: { translation: { threads } } } });

// Spec: rule discover-provider-facts: the agents and levels are what the person's PCs report.
it("lists each agent with levels once, with every level any of its PCs offers", () => {
  const agents = agentLevelsOf([
    pc({ agentId: "codex", title: "Codex", efforts: ["high"] }, { agentId: "plain", title: null, efforts: [] }),
    pc({ agentId: "codex", title: "Codex", efforts: ["high", "xhigh"] }),
  ]);

  expect(agents).toEqual([
    {
      agentId: "codex",
      title: "Codex",
      efforts: [
        { effortId: "high", displayName: "HIGH" },
        { effortId: "xhigh", displayName: "XHIGH" },
      ],
    },
  ]);
});

// Spec: Johannes, 3 Nov 16:51: Standard is the level beneath, only where the agent offers it.
it("names Standard by the level beneath only where the agent offers it, and keeps a chosen level no PC offers now", () => {
  const [codex] = agentLevelsOf([pc({ agentId: "codex", title: "Codex", efforts: ["high", "xhigh"] })]);
  if (codex === undefined) throw new Error("no agent");

  expect(levelChoices(codex, "xhigh", undefined, i18n.t)).toEqual([
    { value: STANDARD_LEVEL, label: "Default (XHIGH)" },
    { value: "high", label: "HIGH" },
    { value: "xhigh", label: "XHIGH" },
  ]);
  expect(levelChoices(codex, "max", "low", i18n.t).map((choice) => choice.label)).toEqual([
    "Default",
    "HIGH",
    "XHIGH",
    "low",
  ]);
});
