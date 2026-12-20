import type { Connector, SwitchedOffTool } from "../../../api/connectorsApi";

/**
 * The PC's switched-off tools with `tool` switched on (`on`) or off, the others kept in their
 * order (Johannes, 14 Dec 13:20: people "opt in and out of tools under their preferences"). The
 * PC card and a tool's page both change the list through this one rule.
 */
export function withTool(
  connector: Pick<Connector, "switchedOffTools">,
  tool: SwitchedOffTool,
  on: boolean,
): SwitchedOffTool[] {
  const others = connector.switchedOffTools.filter((switchedOff) => switchedOff.itemId !== tool.itemId);
  return on ? others : [...others, tool];
}

/** Whether `itemId` is switched off on the PC. */
export function isSwitchedOff(connector: Pick<Connector, "switchedOffTools">, itemId: string): boolean {
  return connector.switchedOffTools.some((tool) => tool.itemId === itemId);
}
