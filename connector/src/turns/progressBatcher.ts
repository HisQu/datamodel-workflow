import type { ProgressEvent } from "../protocol/messages.js";

export interface ProgressBatch {
  readonly progressSequence: number;
  readonly events: readonly ProgressEvent[];
}

/**
 * Coalesces one turn's progress events and hands them out at most once per interval
 * (connector-protocol.md: `turn.progress` is lossy and rate-limited). Consecutive text of
 * the same message is joined; tool calls, the plan and a tool's count of its work keep only
 * their latest state.
 */
export class ProgressBatcher {
  private pending: ProgressEvent[] = [];
  private sequence = 0;
  private timer: NodeJS.Timeout | null = null;
  private closed = false;

  constructor(
    private readonly flushIntervalMilliseconds: number,
    private readonly deliver: (batch: ProgressBatch) => void,
  ) {}

  add(event: ProgressEvent): void {
    if (this.closed) return;
    this.pending = coalesce(this.pending, event);
    this.timer ??= setTimeout(() => { this.flush(); }, this.flushIntervalMilliseconds);
  }

  flush(): void {
    if (this.timer !== null) clearTimeout(this.timer);
    this.timer = null;
    if (this.closed || this.pending.length === 0) return;
    this.sequence += 1;
    const events = this.pending;
    this.pending = [];
    this.deliver({ progressSequence: this.sequence, events });
  }

  /** Nothing is sent after the turn finished. */
  close(): void {
    if (this.timer !== null) clearTimeout(this.timer);
    this.timer = null;
    this.pending = [];
    this.closed = true;
  }
}

function coalesce(pending: ProgressEvent[], event: ProgressEvent): ProgressEvent[] {
  const last = pending.at(-1);
  if (event.kind === "message_delta" && last?.kind === "message_delta" && last.message_index === event.message_index) {
    return [...pending.slice(0, -1), { ...last, text: last.text + event.text }];
  }
  if (event.kind === "tool_call") {
    return [...pending.filter((earlier) => !(earlier.kind === "tool_call" && earlier.tool_call_id === event.tool_call_id)), event];
  }
  if (event.kind === "plan" || event.kind === "work_progress" || event.kind === "model_download") {
    return [...pending.filter((earlier) => earlier.kind !== event.kind), event];
  }
  return [...pending, event];
}
