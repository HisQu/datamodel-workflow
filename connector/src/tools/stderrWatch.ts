import type { FailureMarkers } from "./toolRuntime.js";

/** What a tool's stderr says about how it failed. */
export interface StderrFindings {
  /** The runtime ended at its memory limit. */
  readonly memoryExhausted: boolean;
  /** The runtime refused the tool a file or a capability it was not granted. */
  readonly accessDenied: boolean;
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

  constructor(
    private readonly markers: FailureMarkers,
    private readonly tailBytes: number,
  ) {}

  add(chunk: Buffer): void {
    const text = this.carried + chunk.toString("utf8");
    this.memoryExhausted ||= this.markers.memoryExhausted.some((marker) => text.includes(marker));
    this.accessDenied ||= this.markers.accessDenied.some((marker) => text.includes(marker));
    this.carried = text.slice(-carriedCharacters);
    const combined = Buffer.concat([this.tail, chunk]);
    this.tail = combined.length > this.tailBytes ? combined.subarray(combined.length - this.tailBytes) : combined;
  }

  get findings(): StderrFindings {
    return { memoryExhausted: this.memoryExhausted, accessDenied: this.accessDenied };
  }

  /** The kept end of stderr, for the local log only. */
  get tailText(): string {
    return this.tail.toString("utf8");
  }
}
