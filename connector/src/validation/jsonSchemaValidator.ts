// The one place that knows Ajv (NFR-12). Configuration and protocol messages are both
// checked against JSON Schema 2020-12 through this port.
import { Ajv2020, type ErrorObject, type ValidateFunction } from "ajv/dist/2020.js";
import addFormatsModule from "ajv-formats";

export interface SchemaViolation {
  readonly path: string;
  readonly message: string;
}

export type SchemaCheck<T> =
  | { readonly valid: true; readonly value: T }
  | { readonly valid: false; readonly violations: readonly SchemaViolation[] };

export interface JsonSchemaValidator<T> {
  check(value: unknown): SchemaCheck<T>;
}

export interface ValidatorOptions {
  /** Fill `default` values into the checked value (configuration only). */
  readonly applyDefaults: boolean;
  /** Further schemas that the main schema references by `$id`. */
  readonly referencedSchemas?: readonly object[];
}

// ajv-formats is CommonJS with a default export; under NodeNext it arrives wrapped.
const addFormats = addFormatsModule as unknown as (ajv: Ajv2020) => Ajv2020;

export function createJsonSchemaValidator<T>(schema: object, options: ValidatorOptions): JsonSchemaValidator<T> {
  const ajv = new Ajv2020({
    allErrors: true,
    strict: false,
    useDefaults: options.applyDefaults,
    validateFormats: true,
  });
  addFormats(ajv);
  for (const referenced of options.referencedSchemas ?? []) ajv.addSchema(referenced);
  const validate: ValidateFunction = ajv.compile(schema);
  return {
    check(value: unknown): SchemaCheck<T> {
      if (validate(value)) return { valid: true, value: value as T };
      return { valid: false, violations: (validate.errors ?? []).map(toViolation) };
    },
  };
}

function toViolation(error: ErrorObject): SchemaViolation {
  return { path: error.instancePath === "" ? "/" : error.instancePath, message: error.message ?? error.keyword };
}
