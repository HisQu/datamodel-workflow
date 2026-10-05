import type { MouseEvent } from 'react';

/** Optional activation metadata for DMW object links; ordinary callers keep their argument shape. */
export type InternalLinkEvent = Pick<MouseEvent<HTMLElement>, 'ctrlKey' | 'button'>;

export function internalLinkProps<Args extends unknown[]>(open: (...args: [...Args, event?: InternalLinkEvent]) => void, ...args: Args) {
  function activate(event: MouseEvent<HTMLElement>) {
    if (event.type === 'auxclick' && event.button !== 1) return;
    if (event.button === 1) event.preventDefault();
    if (event.ctrlKey || event.button === 1) open(...args, event);
    else Reflect.apply(open, undefined, args);
  }
  return { onClick: activate, onAuxClick: activate };
}
