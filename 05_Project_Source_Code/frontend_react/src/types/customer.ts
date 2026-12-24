/**
 * Customer dataset upload and validation contracts (POST /customers/upload).
 * Verified against: backend/routes/customers.py, backend/services/upload_service.py,
 * database/models.py
 */

export type UploadFormat = 'CSV' | 'XLSX'

export type UploadStatus =
  | 'UPLOADED'
  | 'VALIDATED'
  | 'VALIDATION_FAILED'
  | 'COMPLETED'
  | 'PARTIAL_SUCCESS'
  | 'FAILED'

export type UploadValidationErrorType =
  | 'duplicate_customer_reference'
  | 'validation_error'

export type BatchProcessingErrorType = 'prediction_error' | 'storage_error'

export interface UploadValidationError {
  row_number: number
  customer_reference: string | null
  error_type: UploadValidationErrorType
  errors: string[]
}

export interface BatchProcessingError {
  row_number: number
  customer_reference: string
  error_type: BatchProcessingErrorType
  errors: string[]
}

export interface UploadResponse {
  upload_id: number
  file_name: string
  file_format: UploadFormat
  file_size_bytes: number
  total_records: number
  valid_records: number
  invalid_records: number
  duplicate_count: number
  duplicate_references: string[]
  duplicate_rule_status: string
  validation_errors: UploadValidationError[]
  upload_status: Extract<UploadStatus, 'VALIDATED' | 'VALIDATION_FAILED'>
  uploaded_at: string
}
