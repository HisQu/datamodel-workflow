import type { TurnStart } from "../protocol/messages.js";
import { type FetchedSkill, SkillFetchRefused, type SkillFetcher } from "../workspaces/runBoxes.js";

/**
 * Fetches a turn's skills from its paired server (`GET <mcp url>/skills`, threads.md T-3c)
 * with the agent session's own MCP credential: a deadline, no redirect, at most
 * `maximumBytes`, and the answer's shape checked before a file is written. The credential
 * stays here; nothing in the box holds it.
 */
export function httpSkillFetcher(timeoutMilliseconds: number, maximumBytes: number): SkillFetcher {
  return async (access: NonNullable<TurnStart["mcp"]>, signal: AbortSignal) => {
    const response = await fetch(`${access.url}/skills`, {
      redirect: "error",
      headers: { authorization: `Bearer ${access.token}`, accept: "application/json" },
      signal: AbortSignal.any([signal, AbortSignal.timeout(timeoutMilliseconds)]),
    });
    if (!response.ok || response.body === null) throw new SkillFetchRefused(`The turn's skills could not be fetched (${String(response.status)}).`);
    const chunks: Uint8Array[] = [];
    let bytes = 0;
    const stream = response.body.getReader();
    try {
      for (;;) {
        const reading = await stream.read();
        if (reading.done) break;
        const chunk = reading.value as Uint8Array;
        bytes += chunk.byteLength;
        if (bytes > maximumBytes) throw new SkillFetchRefused("The turn's skills exceed what this PC fetches.");
        chunks.push(chunk);
      }
    } finally {
      await stream.cancel();
      stream.releaseLock();
    }
    return skillsOf(JSON.parse(Buffer.concat(chunks).toString("utf8")) as unknown);
  };
}

function skillsOf(answer: unknown): FetchedSkill[] {
  const skills = (answer as { skills?: unknown } | null)?.skills;
  if (!Array.isArray(skills)) throw new SkillFetchRefused("The server's answer names no skills.");
  return skills.map((entry: unknown): FetchedSkill => {
    const { name, skill, digest, files } = (entry ?? {}) as Record<string, unknown>;
    const fileEntries = files !== null && typeof files === "object" ? Object.entries(files) : null;
    if (typeof name !== "string" || typeof skill !== "string" || typeof digest !== "string" || fileEntries === null || !fileEntries.every(([, text]) => typeof text === "string")) {
      throw new SkillFetchRefused("A skill in the server's answer is not a skill folder.");
    }
    return { name, skill, digest, files: Object.fromEntries(fileEntries) };
  });
}
