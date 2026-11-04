/** Brings an element of this page into view (today's jump: a smooth scroll only). */
export function jumpTo(target: HTMLElement, block: ScrollLogicalPosition): void {
  target.scrollIntoView({ block, behavior: "smooth" });
}
