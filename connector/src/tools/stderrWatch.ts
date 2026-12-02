import type { FailureMarkers } from "./toolRuntime.js";

/** What a tool's stderr says about how it failed. */
export interface StderrFindings {
  /** The runtime ended at its memory limit. */
  readonly memoryExhausted: boolean;
  /** The runtime refused the tool a file or a capability it was not granted. */
  readonly accessDenied: boolean;
  /** The tool's refusal in its own words, as its launcher marked it, bounded to one line (E13). */
  readonly refusal: string | null;
}

/** The longest refusal shown: a sentence or two, never a dump. */
export const maximumRefusalCharacters = 400;

/** Enough of the previous chunk to find a marker split across two chunks. */
const carriedCharacters = 64;

/**
 * Reads a tool's stderr as it streams: keeps only its last `tailBytes` for the local log
 * (P-6: capped, never sent), and looks for the runtime's failure markers anywhere in it.
 * A runtime's out-of-memory message can come before kilobytes of stack trace, so the tail
 * alone would miss it. The one line it hands on is the launcher's marked refusal, read line
 * by line as it streams, whatever the tail keeps; any other text stays in the log.
 */
export class StderrWatch {
  private tail = Buffer.alloc(0);
  private carried = "";
  private memoryExhausted = false;
  private accessDenied = false;
  /** The line being read, kept only while it may still be a marked refusal. */
  private line: string | null = "";
  private refusal: string | null = null;

  constructor(
    private readonly markers: FailureMarkers,
    private readonly tailBytes: number,
  ) {}

  add(chunk: Buffer): void {
    const text = this.carried + chunk.toString("utf8");
    this.memoryExhausted ||= this.markers.memoryExhausted.some((marker) => text.includes(marker));
    this.accessDenied ||= this.markers.accessDenied.some((marker) => text.includes(marker));
    this.carried = text.slice(-carriedCharacters);
    if (this.markers.refusalLine !== null) this.readLines(chunk.toString("utf8"), this.markers.refusalLine);
    const combined = Buffer.concat([this.tail, chunk]);
    this.tail = combined.length > this.tailBytes ? combined.subarray(combined.length - this.tailBytes) : combined;
  }

  get findings(): StderrFindings {
    const unfinished = this.markers.refusalLine === null || this.line === null ? null : refusalOf(this.line, this.markers.refusalLine);
    return { memoryExhausted: this.memoryExhausted, accessDenied: this.accessDenied, refusal: unfinished ?? this.refusal };
  }

  /** The kept end of stderr, for the local log only. */
  get tailText(): string {
    return this.tail.toString("utf8");
  }

  /** Each finished line that starts with `marker` is the refusal; a line too long to be one is skipped to its end. */
  private readLines(text: string, marker: string): void {
    const longest = marker.length + maximumRefusalCharacters * 4;
    const parts = text.split("\n");
    parts.forEach((part, index) => {
      if (this.line !== null) this.line = this.line.length + part.length > longest ? null : this.line + part;
      if (index === parts.length - 1) return;
      if (this.line !== null) this.refusal = refusalOf(this.line, marker) ?? this.refusal;
      this.line = "";
    });
  }
}

/** The refusal a line carries, one line with control characters made inert and cut at the limit; `null` for any other line. */
function refusalOf(line: string, marker: string): string | null {
  if (!line.startsWith(marker)) return null;
  const inert = line.slice(marker.length).replace(/./gsu, (character) => (isControl(character) ? " " : character)).trim();
  if (inert === "") return null;
  return inert.length > maximumRefusalCharacters ? `${inert.slice(0, maximumRefusalCharacters - 1)}…` : inert;
}

/** A C0 or C1 control character, such as a terminal's escape. */
function isControl(character: string): boolean {
  const code = character.codePointAt(0) ?? 0;
  return code < 0x20 || (code >= 0x7f && code <= 0x9f);
}
