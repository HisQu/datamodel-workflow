/** Whether an agent was found signed in, and when, on the observation clock, the request that found it was sent. */
export interface AuthenticationObservation {
  readonly signedIn: boolean;
  readonly startedAt: number;
}

/**
 * What the agents' own answers last showed of their logins (IM-CONNECTORS): a session that
 * opened shows the agent signed in, one refused for a login shows it signed out. `initialize`
 * alone shows neither, so it never counts here. Each observation carries the clock reading
 * taken before its request was sent, so an answer that arrives late never stands for a later
 * moment, and per agent only a later request's answer replaces an earlier one's.
 */
export class AuthenticationObservations {
  private clock = 0;
  private readonly latest = new Map<string, AuthenticationObservation>();
  private readonly listeners: ((agentId: string) => void)[] = [];

  /** A new reading of the clock, later than every one before; taken before the request an observation answers. */
  mark(): number {
    this.clock += 1;
    return this.clock;
  }

  of(agentId: string): AuthenticationObservation | null {
    return this.latest.get(agentId) ?? null;
  }

  /** Keeps what the answer to the request sent at `startedAt` showed, unless a later request's answer is kept already. */
  record(agentId: string, signedIn: boolean, startedAt: number): void {
    if (startedAt <= (this.latest.get(agentId)?.startedAt ?? 0)) return;
    this.latest.set(agentId, { signedIn, startedAt });
    for (const listener of this.listeners) listener(agentId);
  }

  onRecorded(listener: (agentId: string) => void): void {
    this.listeners.push(listener);
  }
}
