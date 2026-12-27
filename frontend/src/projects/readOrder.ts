/**
 * The window's one count of the reads that say something about a project, in the order they are sent: what orders their
 * answers (`projectBelief`), whichever of them arrives first.
 */
let sent = 0;

/** The number of a read about to be sent. */
export function numberRead(): number {
  sent += 1;
  return sent;
}

/** How many reads the window has sent so far. */
export function readsSent(): number {
  return sent;
}
