/** A status change that the state machine's table does not allow; always a defect. */
export class IllegalStateTransitionError extends Error {
  constructor(
    readonly machine: string,
    readonly from: string,
    readonly to: string,
  ) {
    super(`${machine}: no transition from ${from} to ${to}`);
  }
}

/**
 * An explicit state machine (AGENTS.md: status changes are explicit state machines). The
 * table lists, for every state, the states it may change to; anything else throws.
 */
export class StateMachine<State extends string> {
  constructor(
    readonly name: string,
    private readonly transitions: Readonly<Record<State, readonly State[]>>,
  ) {}

  canTransition(from: State, to: State): boolean {
    return this.transitions[from].includes(to);
  }

  assertTransition(from: State, to: State): State {
    if (!this.canTransition(from, to)) throw new IllegalStateTransitionError(this.name, from, to);
    return to;
  }

  isTerminal(state: State): boolean {
    return this.transitions[state].length === 0;
  }

  /** Whether a value read back, from a file say, is one of this machine's states. */
  isState(value: unknown): value is State {
    return typeof value === "string" && Object.hasOwn(this.transitions, value);
  }
}
