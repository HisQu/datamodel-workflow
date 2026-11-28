/**
 * Runs `check` every `intervalMilliseconds`, never two at once: a check still running when the
 * next is due lets that one pass. A failed check goes to `failed` and never ends the process.
 * Returns the function that stops it.
 */
export function repeatWithoutOverlap(intervalMilliseconds: number, check: () => Promise<void>, failed: () => void): () => void {
  let checking = false;
  const timer = setInterval(() => {
    if (checking) return;
    checking = true;
    void check()
      .catch(failed)
      .finally(() => { checking = false; });
  }, intervalMilliseconds);
  return () => { clearInterval(timer); };
}
