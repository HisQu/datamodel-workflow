/**
 * Exponential back-off with jitter (CN-12, and GTA's restarts): the ceiling doubles from
 * the initial delay to the maximum; the wait is between half the ceiling and the ceiling.
 */
export function backoffDelayMilliseconds(
  failedAttempts: number,
  initialDelayMilliseconds: number,
  maximumDelayMilliseconds: number,
  random: () => number = Math.random,
): number {
  const ceiling = Math.min(maximumDelayMilliseconds, initialDelayMilliseconds * 2 ** Math.max(0, failedAttempts));
  return Math.round(ceiling / 2 + random() * (ceiling / 2));
}
