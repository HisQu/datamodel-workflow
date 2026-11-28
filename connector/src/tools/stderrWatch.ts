import type { FailureMarkers } from "./toolRuntime.js";

/** What a tool's stderr says about how it failed. */
export interface StderrFindings {
  /** The runtime ended at its memory limit. */
  readonly memoryExhausted: boolean;
  /** The runtime refused the tool a file or a capability it was not granted. */
  readonly accessDenied: boolean;
  /** The tool's refusal in its own words, bounded to one line, when its runtime has such a way and the exit is one (E13). */
  readonly refusal: string | null;
}

/** The longest refusal shown: a sentence or two, never a dump. */
export const maximumRefusalCharacters = 400;

/** A C0 or C1 control character, such as a terminal's escape. */
function isControl(character: string): boolean {
  const code = character.codePointAt(0) ?? 0;
  return code < 0x20 || (code >= 0x7f && code <= 0x9f);
}

/** Enough of the previous chunk to find a marker split across two chunks. */
const carriedCharacters = 64;

/**
 * Reads a tool's stderr as it streams: keeps only its last `tailBytes` for the local log
 * (P-6: capped, never sent), and looks for the runtime's failure markers anywhere in it.
 * A runtime's out-of-memory message can come before kilobytes of stack trace, so the tail
 * alone would miss it.
 */
export class StderrWatch {
  private tail = Buffer.alloc(0);
  private carried = "";
  private memoryExhausted = false;
  private accessDenied = false;
  private refusalExcluded = false;

  constructor(
    private readonly markers: FailureMarkers,
    private readonly tailBytes: number,
  ) {}

  add(chunk: Buffer): void {
    const text = this.carried + chunk.toString("utf8");
    this.memoryExhausted ||= this.markers.memoryExhausted.some((marker) => text.includes(marker));
    this.accessDenied ||= this.markers.accessDenied.some((marker) => text.includes(marker));
    this.refusalExcluded ||= this.markers.refusal?.unlessSeen.some((marker) => text.includes(marker)) === true;
    this.carried = text.slice(-carriedCharacters);
    const combined = Buffer.concat([this.tail, chunk]);
    this.tail = combined.length > this.tailBytes ? combined.subarray(combined.length - this.tailBytes) : combined;
  }

  /** What stderr says of a process that exited with `exitCode`. */
  findingsAt(exitCode: number | null): StderrFindings {
    return { memoryExhausted: this.memoryExhausted, accessDenied: this.accessDenied, refusal: this.refusalAt(exitCode) };
  }

  private refusalAt(exitCode: number | null): string | null {
    const refusal = this.markers.refusal;
    if (refusal === null || exitCode !== refusal.exitCode || this.refusalExcluded) return null;
    const lastLine = this.tailText.split(/\r?\n/).map((line) => line.trim()).filter((line) => line !== "").at(-1);
    if (lastLine === undefined) return null;
    // Control characters are rendered inert; a longer line is cut, not dropped.
    const inert = lastLine.replace(/./gsu, (character) => (isControl(character) ? " " : character));
    return inert.length > maximumRefusalCharacters ? `${inert.slice(0, maximumRefusalCharacters - 1)}…` : inert;
  }

  /** The kept end of stderr, for the local log only. */
  get tailText(): string {
    return this.tail.toString("utf8");
  }
}
