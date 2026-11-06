import { useState } from "react";
import { useDetailLevel } from "../../../knowledgeData";

/** Both regest routes share the saved level; the entity overlay starts off as in Daniel's viewer. */
export function useRegestReadability() {
  const [level, onLevel] = useDetailLevel();
  const [entities, onEntities] = useState(false);
  return { level, onLevel, entities, onEntities };
}
