/**
 * `promise`, or a rejection with `timeoutError()` after `milliseconds`, whichever comes
 * first. The timer never keeps the process alive and is cleared once either settles.
 */
export function withTimeout<T>(promise: Promise<T>, milliseconds: number, timeoutError: () => Error): Promise<T> {
  let timer: NodeJS.Timeout | undefined;
  const expired = new Promise<never>((_resolve, reject) => {
    timer = setTimeout(() => { reject(timeoutError()); }, milliseconds);
    timer.unref();
  });
  return Promise.race([promise, expired]).finally(() => { clearTimeout(timer); });
}
