/**
 * Central barrel export for FastAPI backend contract types.
 */

export type {
  ApiErrorResponse,
  FastApiValidationErrorItem,
  PaginatedMeta,
  PaginationParams,
} from './common.ts'

export type {
  AuthenticatedUser,
  LoginRequest,
  LoginResponse,
  LogoutResponse,
} from './auth.ts'

export type {
  AccountStatus,
  CreateUserRequest,
  UpdateUserRequest,
  UserListResponse,
  UserPublic,
  UserRole,
  UserRoleDisplay,
} from './user.ts'

export type {
  BatchProcessingError,
  BatchProcessingErrorType,
  UploadFormat,
  UploadResponse,
  UploadStatus,
  UploadValidationError,
  UploadValidationErrorType,
} from './customer.ts'

export type {
  BatchPredictionRequest,
  BatchPredictionResponse,
  BatchPredictionResultItem,
  ContractType,
  Gender,
  InternetDependentService,
  InternetService,
  MultipleLines,
  PaymentMethod,
  PredictedClass,
  PredictedLabel,
  PredictionHistoryItem,
  PredictionHistoryQuery,
  PredictionHistoryResponse,
  PredictionResult,
  RiskCategory,
  RiskThresholdsInfo,
  ShapDirection,
  ShapExplanation,
  ShapFactor,
  SinglePredictionQuery,
  SinglePredictionRequest,
  SinglePredictionResponse,
  YesNo,
} from './prediction.ts'

export type {
  AggregatedChurnFactor,
  ChurnDistributionSummary,
  ChurnTrendPoint,
  DashboardAnalytics,
  DashboardSelectedModel,
  DashboardSummaryResponse,
  GroupedChurnBreakdownItem,
  RecentPredictionSummary,
  RiskDistribution,
  UploadSummary,
} from './dashboard.ts'

export type { ModelMetricItem, ModelMetricsResponse } from './model.ts'

export type {
  AuditAction,
  AuditLog,
  AuditLogQuery,
  AuditLogResponse,
} from './audit.ts'

export type {
  AiBatchSummaryRequest,
  AiExplainPredictionRequest,
  AiExplanationFactorInput,
  AiStatusResponse,
  AiTextResponse,
} from './ai.ts'
