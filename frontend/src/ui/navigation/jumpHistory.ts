/** A page's own jumps as steps in its tab's history, each with its way back (#266). */
import { useCallback, useEffect, useRef, useState } from "react";
import { flushSync } from "react-dom";
import { NavigationType, useLocation, useNavigate, useNavigationType } from "react-router";

/** How many jumps deep the reader is on the page, kept in its tab's history entry. */
const depthOf = (state: unknown): number => {
  const jump: unknown = typeof state === "object" && state !== null ? (state as { readonly jump?: unknown }).jump : undefined;
  return typeof jump === "number" ? jump : 0;
};

export interface JumpHistory {
  /** Notes a jump as a step in the tab's history with its way back, then makes it (`move`). */
  readonly jump: (move: () => void, back: () => void) => void;
  /** One step back, where the last step was a jump made here; `null` otherwise. */
  readonly back: (() => void) | null;
}

/**
 * The jumps a reader makes within a page, each a step in its tab's history (#266; Johannes's Q3: A), so "Zurück" leads
 * to where the reader came from. Going back through a step runs its way back. The step is there before the jump
 * moves, since a move may change the address in place, and it must do so on the new step.
 */
export function useJumpHistory(): JumpHistory {
  const navigate = useNavigate();
  const location = useLocation();
  const { pathname, search, hash } = location;
  const state: unknown = location.state;
  const navigation = useNavigationType();
  const depth = depthOf(state);
  const ways = useRef(new Map<number, () => void>());
  const shown = useRef(depth);
  const [made, setMade] = useState<readonly number[]>([]);
  useEffect(() => {
    if (navigation === NavigationType.Pop) {
      for (let step = shown.current; step > depth; step -= 1) {
        ways.current.get(step)?.();
        ways.current.delete(step);
      }
    }
    shown.current = depth;
  }, [depth, navigation]);
  const jump = useCallback((move: () => void, back: () => void) => {
    const step = depth + 1;
    ways.current.set(step, back);
    setMade((steps) => [...steps.filter((each) => each < step), step]);
    const kept: object = typeof state === "object" && state !== null ? state : {};
    void Promise.resolve(navigate({ pathname, search, hash }, { state: { ...kept, jump: step } })).then(() => { flushSync(move); });
  }, [navigate, pathname, search, hash, state, depth]);
  const back = useCallback(() => { void navigate(-1); }, [navigate]);
  return { jump, back: depth > 0 && made.includes(depth) ? back : null };
}
