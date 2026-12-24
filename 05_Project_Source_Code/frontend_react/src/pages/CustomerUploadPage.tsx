import {
  useRef,
  useState,
  type ChangeEvent,
  type DragEvent,
} from 'react'
import { useAuth } from '../hooks/useAuth.ts'
import { usePredictionWorkspace } from '../hooks/usePredictionWorkspace.ts'
import { isApiError, uploadCustomers } from '../services/index.ts'
import type { UploadResponse } from '../types/index.ts'
import { formatDateTime, formatInteger } from '../utils/formatters.ts'
import './ManagerPages.css'
import './CustomerUploadPage.css'

const MAX_UPLOAD_SIZE_BYTES = 10 * 1024 * 1024
const MAX_UPLOAD_RECORDS = 10_000
const ALLOWED_EXTENSIONS = ['.csv', '.xlsx'] as const
const MAX_DISPLAYED_ERRORS = 100
const MAX_DISPLAYED_DUPLICATES = 100

type UploadViewState =
  | { status: 'idle' }
  | { status: 'selected' }
  | { status: 'uploading' }
  | { status: 'success'; result: UploadResponse }
  | { status: 'validation_failed'; result: UploadResponse }
  | { status: 'error'; message: string }

function formatFileSize(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes < 0) {
    return '—'
  }
  if (bytes < 1024) {
    return `${bytes} B`
  }
  if (bytes < 1024 * 1024) {
    return `${(bytes / 1024).toFixed(1)} KB`
  }
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`
}

function getFileExtension(fileName: string): string {
  const dotIndex = fileName.lastIndexOf('.')
  if (dotIndex < 0) {
    return ''
  }
  return fileName.slice(dotIndex).toLowerCase()
}

function validateFileClientSide(file: File): string | null {
  const extension = getFileExtension(file.name)
  if (
    !ALLOWED_EXTENSIONS.includes(
      extension as (typeof ALLOWED_EXTENSIONS)[number],
    )
  ) {
    return 'Unsupported file format. Only CSV (.csv) and Excel (.xlsx) files are allowed.'
  }
  if (file.size === 0) {
    return 'The selected file is empty. Please choose a file containing customer records.'
  }
  if (file.size > MAX_UPLOAD_SIZE_BYTES) {
    return 'The selected file exceeds the maximum allowed size of 10 MB.'
  }
  return null
}

function getSafeUploadError(error: unknown): string {
  if (isApiError(error)) {
    if (error.isTimeout) {
      return 'File upload and validation timed out. Please retry with a valid file.'
    }
    if (error.isNetworkError) {
      return 'Unable to reach the backend API service. Ensure FastAPI is running and retry.'
    }
    if (error.status === 401) {
      return 'Your session has expired. Please sign in again.'
    }
    if (error.status === 403) {
      return 'You do not have permission to upload customer datasets.'
    }
    if (error.status !== null && error.status >= 500) {
      return 'The server encountered an error while validating or saving upload metadata.'
    }
    return error.message
  }
  return 'An unexpected error occurred while uploading the file.'
}

export function CustomerUploadPage() {
  const { user } = useAuth()
  const { setLastUploadId } = usePredictionWorkspace()
  const fileInputRef = useRef<HTMLInputElement>(null)
  const isSubmittingRef = useRef<boolean>(false)

  const [selectedFile, setSelectedFile] = useState<File | null>(null)
  const [isDragging, setIsDragging] = useState<boolean>(false)
  const [viewState, setViewState] = useState<UploadViewState>({ status: 'idle' })

  const isUploading = viewState.status === 'uploading'

  const resetFileInput = () => {
    if (fileInputRef.current) {
      fileInputRef.current.value = ''
    }
  }

  const handleSelectFile = (file: File | null) => {
    if (isUploading) {
      return
    }
    if (!file) {
      setSelectedFile(null)
      setViewState({ status: 'idle' })
      return
    }

    const validationMessage = validateFileClientSide(file)
    if (validationMessage) {
      setSelectedFile(null)
      resetFileInput()
      setViewState({ status: 'error', message: validationMessage })
      return
    }

    setSelectedFile(file)
    setViewState({ status: 'selected' })
  }

  const handleInputChange = (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0] ?? null
    handleSelectFile(file)
  }

  const handleDragEnter = (event: DragEvent<HTMLLabelElement>) => {
    event.preventDefault()
    event.stopPropagation()
    if (!isUploading) {
      setIsDragging(true)
    }
  }

  const handleDragOver = (event: DragEvent<HTMLLabelElement>) => {
    event.preventDefault()
    event.stopPropagation()
    if (!isUploading && !isDragging) {
      setIsDragging(true)
    }
  }

  const handleDragLeave = (event: DragEvent<HTMLLabelElement>) => {
    event.preventDefault()
    event.stopPropagation()
    setIsDragging(false)
  }

  const handleDrop = (event: DragEvent<HTMLLabelElement>) => {
    event.preventDefault()
    event.stopPropagation()
    setIsDragging(false)
    if (isUploading) {
      return
    }
    const droppedFile = event.dataTransfer.files?.[0] ?? null
    handleSelectFile(droppedFile)
  }

  const handleClearSelection = () => {
    if (isUploading) {
      return
    }
    setSelectedFile(null)
    resetFileInput()
    setViewState({ status: 'idle' })
  }

  const handleUpload = async () => {
    if (!selectedFile || isUploading || isSubmittingRef.current) {
      return
    }

    const clientCheck = validateFileClientSide(selectedFile)
    if (clientCheck) {
      setViewState({ status: 'error', message: clientCheck })
      return
    }

    isSubmittingRef.current = true
    setViewState({ status: 'uploading' })

    try {
      const response = await uploadCustomers(selectedFile)
      if (response.upload_status === 'VALIDATED') {
        setLastUploadId(response.upload_id)
        setViewState({ status: 'success', result: response })
      } else {
        setViewState({ status: 'validation_failed', result: response })
      }
    } catch (error: unknown) {
      setViewState({
        status: 'error',
        message: getSafeUploadError(error),
      })
    } finally {
      isSubmittingRef.current = false
    }
  }

  const handleUploadAnother = () => {
    setSelectedFile(null)
    resetFileInput()
    setViewState({ status: 'idle' })
  }

  return (
    <div className="upload-page">
      <div className="mgr-toolbar">
        <div className="mgr-toolbar-copy">
          <p className="mgr-page-subtitle">
            Upload a customer dataset for backend validation and temporary
            staging. Predictions are not triggered automatically from this page.
          </p>
        </div>
        <div className="upload-limits-row" aria-label="Upload limits">
          <span className="upload-limit-pill">Formats: CSV, XLSX</span>
          <span className="upload-limit-pill">Max Size: 10 MB</span>
          <span className="upload-limit-pill">
            Max Rows: {formatInteger(MAX_UPLOAD_RECORDS)}
          </span>
        </div>
      </div>

      {/* Upload picker panel */}
      <section className="mgr-panel" aria-labelledby="upload-panel-heading">
        <div className="mgr-panel-header">
          <div>
            <h2 id="upload-panel-heading" className="mgr-panel-title">
              Select Customer Dataset
            </h2>
            <p className="mgr-panel-note">
              Uploaded files are validated against the required customer schema
              by FastAPI{user ? ` (signed in as ${user.full_name})` : ''}. Raw
              files are staged temporarily and not permanently retained.
            </p>
          </div>
        </div>

        <label
          htmlFor="customer-upload-input"
          className={`upload-dropzone${
            isDragging ? ' upload-dropzone--dragging' : ''
          }${isUploading ? ' upload-dropzone--disabled' : ''}`}
          onDragEnter={handleDragEnter}
          onDragOver={handleDragOver}
          onDragLeave={handleDragLeave}
          onDrop={handleDrop}
        >
          <input
            ref={fileInputRef}
            id="customer-upload-input"
            type="file"
            accept=".csv,.xlsx,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            className="upload-file-input"
            onChange={handleInputChange}
            disabled={isUploading}
            aria-label="Choose CSV or XLSX customer file"
          />
          <span className="upload-dropzone-icon" aria-hidden="true">
            <svg viewBox="0 0 24 24" width="24" height="24" fill="none">
              <path
                d="M12 16V4"
                stroke="currentColor"
                strokeWidth="2"
                strokeLinecap="round"
              />
              <path
                d="M7.5 8.5L12 4L16.5 8.5"
                stroke="currentColor"
                strokeWidth="2"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
              <path
                d="M4 15V18C4 19.1 4.9 20 6 20H18C19.1 20 20 19.1 20 18V15"
                stroke="currentColor"
                strokeWidth="2"
                strokeLinecap="round"
              />
            </svg>
          </span>
          <p className="upload-dropzone-title">
            {isDragging
              ? 'Drop your CSV or XLSX file here'
              : 'Drag and drop a CSV or XLSX file, or click to browse'}
          </p>
          <p className="upload-dropzone-hint">
            Maximum file size 10 MB · Up to 10,000 customer rows · Backend
            validation is authoritative
          </p>
        </label>

        {selectedFile && (
          <div
            className="upload-selected-file"
            aria-live="polite"
            role="status"
          >
            <div className="upload-file-meta">
              <span className="upload-file-name">{selectedFile.name}</span>
              <span className="upload-file-details">
                {getFileExtension(selectedFile.name).toUpperCase().replace('.', '')}{' '}
                · {formatFileSize(selectedFile.size)} (
                {formatInteger(selectedFile.size)} bytes)
              </span>
            </div>

            <div className="upload-actions-row">
              <button
                type="button"
                className="mgr-btn"
                onClick={handleClearSelection}
                disabled={isUploading}
              >
                Remove
              </button>
              <button
                type="button"
                className="mgr-btn mgr-btn--primary"
                onClick={() => void handleUpload()}
                disabled={
                  isUploading ||
                  viewState.status === 'success' ||
                  viewState.status === 'validation_failed'
                }
              >
                {isUploading ? (
                  <>
                    <span className="upload-btn-spinner" aria-hidden="true" />
                    <span>Uploading &amp; Validating...</span>
                  </>
                ) : (
                  <span>Upload &amp; Validate</span>
                )}
              </button>
            </div>
          </div>
        )}
      </section>

      {/* Error State (client validation or API error) */}
      {viewState.status === 'error' && (
        <div
          className="mgr-state-card mgr-state-card--error"
          role="alert"
          aria-live="assertive"
        >
          <p className="mgr-state-title">Upload could not be completed</p>
          <p className="mgr-state-message">{viewState.message}</p>
          <div className="upload-actions-row">
            {selectedFile && (
              <button
                type="button"
                className="mgr-btn mgr-btn--primary"
                onClick={() => void handleUpload()}
              >
                Retry Upload
              </button>
            )}
            <button
              type="button"
              className="mgr-btn"
              onClick={handleUploadAnother}
            >
              Select Another File
            </button>
          </div>
        </div>
      )}

      {/* Upload Response Results (VALIDATED or VALIDATION_FAILED) */}
      {(viewState.status === 'success' ||
        viewState.status === 'validation_failed') && (
        <UploadResultPanel
          result={viewState.result}
          onUploadAnother={handleUploadAnother}
        />
      )}
    </div>
  )
}

interface UploadResultPanelProps {
  result: UploadResponse
  onUploadAnother: () => void
}

function UploadResultPanel({
  result,
  onUploadAnother,
}: UploadResultPanelProps) {
  const isValidated = result.upload_status === 'VALIDATED'
  const displayedErrors = result.validation_errors.slice(0, MAX_DISPLAYED_ERRORS)
  const remainingErrors =
    result.validation_errors.length - displayedErrors.length
  const displayedDuplicates = result.duplicate_references.slice(
    0,
    MAX_DISPLAYED_DUPLICATES,
  )
  const remainingDuplicates =
    result.duplicate_references.length - displayedDuplicates.length

  return (
    <section
      className="mgr-panel"
      aria-labelledby="upload-result-heading"
      aria-live="polite"
    >
      <div className="mgr-panel-header">
        <div>
          <h2 id="upload-result-heading" className="mgr-panel-title">
            Upload Validation Summary
          </h2>
          <p className="mgr-panel-note">
            {result.file_name} ({result.file_format}) ·{' '}
            {formatFileSize(result.file_size_bytes)} (
            {formatInteger(result.file_size_bytes)} bytes) · Uploaded{' '}
            {formatDateTime(result.uploaded_at)}
          </p>
        </div>
        <div className="upload-actions-row">
          <span
            className={`mgr-pill ${
              isValidated
                ? 'upload-status-pill--validated'
                : 'upload-status-pill--failed'
            }`}
          >
            {result.upload_status}
          </span>
          <button
            type="button"
            className="mgr-btn"
            onClick={onUploadAnother}
          >
            Upload Another File
          </button>
        </div>
      </div>

      {/* Prominent Upload ID callout */}
      <div
        className={`upload-id-callout${
          isValidated ? '' : ' upload-id-callout--failed'
        }`}
      >
        <div>
          <span className="upload-id-label">Upload ID</span>
          <span className="upload-id-value">{result.upload_id}</span>
        </div>
        <p className="upload-id-note">
          {isValidated
            ? 'Validation succeeded with eligible records staged temporarily. Save this Upload ID for the Batch Prediction step. No predictions have been run yet.'
            : 'No valid records were available to stage for batch prediction. Review the validation errors below and upload a corrected file.'}
        </p>
      </div>

      {/* Row count summary strip */}
      <div className="mgr-summary-strip" style={{ marginTop: '18px' }}>
        <div className="mgr-mini-stat">
          <span className="mgr-mini-stat-label">Total Rows</span>
          <span className="mgr-mini-stat-value">
            {formatInteger(result.total_records)}
          </span>
        </div>
        <div className="mgr-mini-stat">
          <span className="mgr-mini-stat-label">Valid Rows</span>
          <span className="mgr-mini-stat-value">
            {formatInteger(result.valid_records)}
          </span>
        </div>
        <div className="mgr-mini-stat">
          <span className="mgr-mini-stat-label">Invalid Rows</span>
          <span className="mgr-mini-stat-value">
            {formatInteger(result.invalid_records)}
          </span>
        </div>
        <div className="mgr-mini-stat">
          <span className="mgr-mini-stat-label">Duplicate Rows</span>
          <span className="mgr-mini-stat-value">
            {formatInteger(result.duplicate_count)}
          </span>
        </div>
      </div>

      {/* Duplicate rule status & references */}
      <div className="mgr-notice-banner" style={{ marginTop: '16px' }}>
        <span>
          <strong>Duplicate Reference Rule:</strong>{' '}
          {result.duplicate_rule_status}
        </span>
        {result.duplicate_count > 0 && (
          <span className="mgr-pill mgr-pill--pending">
            {formatInteger(result.duplicate_count)} duplicate
            {result.duplicate_count === 1 ? '' : 's'} excluded
          </span>
        )}
      </div>

      {displayedDuplicates.length > 0 && (
        <div style={{ marginTop: '14px' }}>
          <p
            className="mgr-panel-note"
            style={{ marginBottom: '6px', fontWeight: 600 }}
          >
            Duplicate customer references (first occurrence retained):
          </p>
          <div className="upload-dup-box">
            {displayedDuplicates.join(', ')}
            {remainingDuplicates > 0
              ? `, … (${formatInteger(remainingDuplicates)} more)`
              : ''}
          </div>
        </div>
      )}

      {/* Validation errors table */}
      <div style={{ marginTop: '20px' }}>
        <h3 className="mgr-panel-title" style={{ marginBottom: '10px' }}>
          Validation Errors ({formatInteger(result.validation_errors.length)})
        </h3>

        {result.validation_errors.length === 0 ? (
          <p className="mgr-panel-note">
            No row-level validation errors were reported.
          </p>
        ) : (
          <>
            <div className="mgr-table-scroll">
              <table className="mgr-table">
                <thead>
                  <tr>
                    <th>Row</th>
                    <th>Customer Ref</th>
                    <th>Error Type</th>
                    <th>Details</th>
                  </tr>
                </thead>
                <tbody>
                  {displayedErrors.map((err, index) => (
                    <tr key={`${err.row_number}-${err.error_type}-${index}`}>
                      <td className="mgr-code">{err.row_number}</td>
                      <td>
                        {err.customer_reference ? (
                          <span className="mgr-code">
                            {err.customer_reference}
                          </span>
                        ) : (
                          <span className="mgr-panel-note">—</span>
                        )}
                      </td>
                      <td>
                        <span className="mgr-pill mgr-pill--risk-high">
                          {err.error_type}
                        </span>
                      </td>
                      <td>
                        <ul className="upload-err-list">
                          {err.errors.map((message, msgIndex) => (
                            <li key={msgIndex}>{message}</li>
                          ))}
                        </ul>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {remainingErrors > 0 && (
              <p className="mgr-panel-note" style={{ marginTop: '10px' }}>
                Showing the first {formatInteger(MAX_DISPLAYED_ERRORS)}{' '}
                validation errors ({formatInteger(remainingErrors)} additional
                error{remainingErrors === 1 ? '' : 's'} not displayed).
              </p>
            )}
          </>
        )}
      </div>
    </section>
  )
}

export default CustomerUploadPage
