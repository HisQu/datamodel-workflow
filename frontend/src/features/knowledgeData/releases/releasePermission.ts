import type { PermittedAction } from "../../../api/permittedActions";

/**
 * The project action that lets someone make and publish releases (F17, built provisionally,
 * awaiting acceptance): the roles the project's rule `release_roles` names. Every place that
 * offers Release… or publishing asks for this one action.
 */
export const RELEASE_ACTION: PermittedAction = "make_release";
