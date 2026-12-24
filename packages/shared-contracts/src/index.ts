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

// Comparison, pricing and history (Phase 3)
export type PricingOut = Schemas["PricingOut"];
export type ModelPriceOut = Schemas["ModelPriceOut"];
export type PriceOut = Schemas["PriceOut"];
export type CompareRequest = Schemas["CompareRequest"];
export type CompareOut = Schemas["CompareOut"];
export type CompareRow = Schemas["CompareRow"];
export type SaveRunRequest = Schemas["SaveRunRequest"];
export type RunOut = Schemas["RunOut"];
export type RunSummaryOut = Schemas["RunSummaryOut"];
export type RunListOut = Schemas["RunListOut"];
export type HistorySummaryOut = Schemas["HistorySummaryOut"];
export type ModelTotalsOut = Schemas["ModelTotalsOut"];

// Documents, projects, privacy and sign-in methods (Phase 4)
export type DocumentOut = Schemas["DocumentOut"];
export type ProjectOut = Schemas["ProjectOut"];
export type ProjectListOut = Schemas["ProjectListOut"];
export type ProjectIn = Schemas["ProjectIn"];
export type ProjectUpdate = Schemas["ProjectUpdate"];
export type AssignProjectRequest = Schemas["AssignProjectRequest"];
export type PrivacySettingsOut = Schemas["PrivacySettingsOut"];
export type CredentialOut = Schemas["CredentialOut"];
export type CredentialsOut = Schemas["CredentialsOut"];
export type SignupModeOut = Schemas["SignupModeOut"];
export type CreateInviteRequest = Schemas["CreateInviteRequest"];
export type InviteOut = Schemas["InviteOut"];
export type InviteCreatedOut = Schemas["InviteCreatedOut"];
export type InviteListOut = Schemas["InviteListOut"];
export type FeedbackRequest = Schemas["FeedbackRequest"];
export type FeedbackOut = Schemas["FeedbackOut"];
export type AdminFeedbackOut = Schemas["AdminFeedbackOut"];
export type AdminFeedbackListOut = Schemas["AdminFeedbackListOut"];
export type FeedbackUpdate = Schemas["FeedbackUpdate"];
export type SavingsOut = Schemas["SavingsOut"];
export type SavingsGroupOut = Schemas["SavingsGroupOut"];
export type AccuracyOut = Schemas["AccuracyOut"];
export type MeaningEvalOut = Schemas["MeaningEvalOut"];
export type OnboardingOut = Schemas["OnboardingOut"];
export type OnboardingStepOut = Schemas["OnboardingStepOut"];
export type PublicPlansOut = Schemas["PublicPlansOut"];
export type SupportOut = Schemas["SupportOut"];
export type ErrorsOut = Schemas["ErrorsOut"];
export type ErrorGroupOut = Schemas["ErrorGroupOut"];
export type HealthOut = Schemas["HealthOut"];
export type RouteStatsOut = Schemas["RouteStatsOut"];
export type CheckOut = Schemas["CheckOut"];
export type ClientErrorRequest = Schemas["ClientErrorRequest"];
export type PrivacySettingsIn = Schemas["PrivacySettingsIn"];
export type DeleteAccountRequest = Schemas["DeleteAccountRequest"];
export type OAuthProvidersOut = Schemas["OAuthProvidersOut"];
export type OAuthProviderOut = Schemas["OAuthProviderOut"];
export type SignInMethodsOut = Schemas["SignInMethodsOut"];

// Developer platform (Phase 5)
export type ApiKeyOut = Schemas["ApiKeyOut"];
export type CreatedKeyOut = Schemas["CreatedKeyOut"];
export type ApiKeyListOut = Schemas["ApiKeyListOut"];
export type CreateKeyRequest = Schemas["CreateKeyRequest"];
export type UsageOut = Schemas["UsageOut"];

// Plans, metering and administration (Phase 6)
export type PlanUsageOut = Schemas["PlanUsageOut"];
export type PlanOut = Schemas["PlanOut"];
export type MeterOut = Schemas["MeterOut"];
export type AdminOverviewOut = Schemas["AdminOverviewOut"];
export type AdminUserOut = Schemas["AdminUserOut"];
export type AdminUserListOut = Schemas["AdminUserListOut"];
export type AdminUserUpdate = Schemas["AdminUserUpdate"];
export type AuditListOut = Schemas["AuditListOut"];
