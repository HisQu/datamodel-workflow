/**
 * What a person at this PC must act on during an account operation (C1-I1: "Can't i read the
 * link of the button somehow"). It lives in memory for as long as the operation waits for it:
 * never logged, journalled or sent to the server.
 *
 * - `confirm`: signing out, or changing, an `extend` login also signs out every other tool that
 *   shares the person's own agent profile, so the person confirms that here first.
 * - `provider_page`: the agent's sign-in page. `address` is an `https` address the agent gave
 *   (never one with credentials in it); `code` a one-time code to enter there; `instructions`
 *   the agent's own words, bounded plain text; `codeEntry` whether the provider's page shows a
 *   code that the person types back here (`RunningAccountOperation.enterCode`).
 */
export type AccountChallenge =
  | { readonly kind: "confirm"; readonly effect: "signs_out_shared_login" }
  | {
      readonly kind: "provider_page";
      readonly address: string | null;
      readonly code: string | null;
      readonly instructions: string | null;
      readonly codeEntry: boolean;
    };

/**
 * Where an operation shows its challenge: the PC's own page (P3) or the terminal of
 * `agents login`. `null` replaces it with none. An operation started without a presentation
 * only uses logins the agent completes in a browser it opens itself, and refuses what needs a
 * confirmation.
 */
export interface AccountPresentation {
  show(challenge: AccountChallenge | null): void;
}

/**
 * `agents login` and `agents logout` in a terminal: the agent's own login shares the terminal, so
 * its challenge goes to the person directly, and the command asked the person itself before a
 * shared login changes (`confirmedSharedSignOut`), since nothing else can show a confirmation there.
 */
export interface TerminalPresentation {
  readonly kind: "terminal";
  readonly confirmedSharedSignOut: boolean;
}
