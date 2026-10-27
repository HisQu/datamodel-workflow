/**
 * Order keys for dragged pins, as T3 Code makes them (its `threadSort`): short lowercase keys
 * that sort as text, a new one taken between its neighbours' keys, and all of them spread
 * evenly again when no key fits between. A key never ends in `a`, so one always fits before
 * it. Pure; module C checks the same form (`is_pin_order_key`).
 */
const LETTERS = "abcdefghijklmnopqrstuvwxyz";

export function isOrderKey(key: string): boolean {
  return /^[a-z]+$/.test(key) && !key.endsWith("a");
}

function midpoint(before: string, after: string): string {
  if (after !== "" && before >= after) throw new Error("Order keys out of order.");
  if (after !== "") {
    let shared = 0;
    while ((before.charAt(shared) || LETTERS[0]) === after.charAt(shared)) shared += 1;
    if (shared > 0) return after.slice(0, shared) + midpoint(before.slice(shared), after.slice(shared));
  }
  const low = before === "" ? 0 : LETTERS.indexOf(before.charAt(0));
  const high = after === "" ? LETTERS.length : LETTERS.indexOf(after.charAt(0));
  if (high - low > 1) return LETTERS.charAt(Math.round((low + high) / 2));
  return after.length > 1 ? after.charAt(0) : LETTERS.charAt(low) + midpoint(before.slice(1), "");
}

/** A key that sorts between `before` and `after` (either may be absent); `null` if none fits. */
export function keyBetween(before: string | null, after: string | null): string | null {
  const low = before ?? "";
  const high = after ?? "";
  if ((low !== "" && !isOrderKey(low)) || (high !== "" && !isOrderKey(high)) || (high !== "" && low >= high)) return null;
  return midpoint(low, high);
}

/** `count` keys spread evenly, short enough for all of them. */
function evenKeys(count: number): string[] {
  let width = 2;
  let room = LETTERS.length ** width;
  while (room <= (count + 1) * 2) {
    width += 1;
    room *= LETTERS.length;
  }
  const step = room / (count + 1);
  return Array.from({ length: count }, (_, index) => {
    let value = Math.round(step * (index + 1));
    if (value % LETTERS.length === 0) value += 1;
    let key = "";
    for (let place = 0; place < width; place += 1) {
      key = LETTERS.charAt(value % LETTERS.length) + key;
      value = Math.floor(value / LETTERS.length);
    }
    return key;
  });
}

export interface OrderKeyAssignment {
  readonly id: string;
  readonly orderKey: string;
}

/**
 * The keys to write after `movedId` was put where it is in `orderedIds`: one new key between
 * its neighbours' when both have keys and one fits, else fresh keys for the whole list (only
 * those that change). Keys held outside the list are left free.
 */
export function orderKeyAssignments(orderedIds: readonly string[], keysById: ReadonlyMap<string, string | null>, movedId: string): readonly OrderKeyAssignment[] {
  const listed = new Set(orderedIds);
  const taken = new Set([...keysById].flatMap(([id, key]) => (!listed.has(id) && key != null ? [key] : [])));
  const position = orderedIds.indexOf(movedId);
  if (position === -1) return [];
  const previous = position > 0 ? orderedIds[position - 1] : undefined;
  const next = position < orderedIds.length - 1 ? orderedIds[position + 1] : undefined;
  const previousKey = previous === undefined ? null : (keysById.get(previous) ?? null);
  const nextKey = next === undefined ? null : (keysById.get(next) ?? null);
  if ((previous === undefined || previousKey !== null) && (next === undefined || nextKey !== null)) {
    let key = keyBetween(previousKey, nextKey);
    while (key !== null && taken.has(key)) key = keyBetween(key, nextKey);
    if (key !== null) return [{ id: movedId, orderKey: key }];
  }
  const fresh = evenKeys(orderedIds.length + taken.size).filter((key) => !taken.has(key)).slice(0, orderedIds.length);
  return orderedIds.flatMap((id, index) => {
    const key = fresh[index];
    return key === undefined || keysById.get(id) === key ? [] : [{ id, orderKey: key }];
  });
}
