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

// Tokenization (Phase 1)
export type ModelsOut = Schemas["ModelsOut"];
export type ModelOut = Schemas["ModelOut"];
export type TokenizerOut = Schemas["TokenizerOut"];
export type AnalyzeRequest = Schemas["AnalyzeRequest"];
export type AnalyzeOut = Schemas["AnalyzeOut"];
export type ModelResult = Schemas["ModelResult"];
export type TokenOut = Schemas["TokenOut"];
export type WordOut = Schemas["WordOut"];
export type InsightsOut = Schemas["InsightsOut"];
export type ExpensiveWordOut = Schemas["ExpensiveWordOut"];
export type RepeatedPhraseOut = Schemas["RepeatedPhraseOut"];
export type TextStatsOut = Schemas["TextStatsOut"];
export type CountKind = Schemas["ModelOut"]["count_kind"];

// Optimization and verification (Phase 2)
export type OptimizeRequest = Schemas["OptimizeRequest"];
export type OptimizeOut = Schemas["OptimizeOut"];
export type CandidateOut = Schemas["CandidateOut"];
export type EditOut = Schemas["EditOut"];
export type VerificationOut = Schemas["VerificationOut"];
export type CategoryCheckOut = Schemas["CategoryCheckOut"];
export type ReviewOut = Schemas["ReviewOut"];
export type LLMStatusOut = Schemas["LLMStatusOut"];
export type CapabilitiesOut = Schemas["CapabilitiesOut"];
export type VerifyRequest = Schemas["VerifyRequest"];
export type VerifyOut = Schemas["VerifyOut"];
export type OptimizationLevel = Schemas["OptimizeRequest"]["level"];
