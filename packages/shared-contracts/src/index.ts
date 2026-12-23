/**
 * Types shared between the web app and the API.
 *
 * `openapi.ts` is generated from the FastAPI implementation (`npm run generate`);
 * never edit it by hand. CI fails if it is out of date.
 */
import type { components } from "./openapi";

export type { components, paths } from "./openapi";

type Schemas = components["schemas"];

export type ApiErrorBody = Schemas["ErrorBody"];
export type ApiErrorResponse = Schemas["ErrorResponse"];
export type SessionOut = Schemas["SessionOut"];
export type UserOut = Schemas["UserOut"];
export type WorkspaceOut = Schemas["WorkspaceOut"];
export type SignupRequest = Schemas["SignupRequest"];
export type LoginRequest = Schemas["LoginRequest"];
export type LiveOut = Schemas["LiveOut"];
export type ReadyOut = Schemas["ReadyOut"];

/** Password length rules mirrored from the API (validated there too). */
export const PASSWORD_MIN_LENGTH = 12;
export const PASSWORD_MAX_LENGTH = 128;
