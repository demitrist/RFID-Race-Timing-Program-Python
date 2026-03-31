# Google Sheets Results Upload - Architecture & Implementation

## Overview
Added a complete Google Sheets Results Upload feature to ChipTimer that allows uploading race results to Google Sheets with automatic sync, proper error handling, and no UI blocking.

## Architecture Components

### 1. Core Services Layer

#### ResultsExportService (`app/core/services/results_sync_service.py`)
- **Purpose**: Converts internal race results to Google Sheets format
- **Key Features**:
  - Converts `FinishEvent` objects to `ResultRow` objects
  - Maps participant data with race results
  - Calculates data hashes for change detection
  - Handles time formatting and status mapping

#### SheetsResultsGateway (`app/core/services/results_sync_service.py`)
- **Purpose**: Low-level Google Sheets API operations
- **Key Features**:
  - Creates Results sheets with proper headers
  - Validates existing sheet structure
  - Handles both append and upsert modes
  - Batch API operations for efficiency
  - Rate limiting and error handling

#### ResultsSyncService (`app/core/services/results_sync_orchestrator.py`)
- **Purpose**: Orchestrates the upload process
- **Key Features**:
  - Background worker threads (non-blocking UI)
  - Configurable auto-sync with throttling
  - State management and dirty tracking
  - Progress signals for UI updates

### 2. Data Models

#### ResultRow (`app/core/services/results_sync_service.py`)
- **Purpose**: Single row representation for Google Sheets
- **Columns**: All participant columns + result columns
  - Base: Race#, Title, Name, Surname, Gen, Age, Mobile, Email, Town, City, Country, Club, ASA Lic, Wave, Race, Cat, Chip#, Tag#
  - Results: Placement, Time, FinishTimestamp, Status, Source, LapCount, LapTimes, LastUpdated, RaceId

#### ResultSyncState (`app/core/services/results_sync_service.py`)
- **Purpose**: Tracks synchronization state
- **Fields**: Last sync time, hash, row mapping, pending count, error tracking

### 3. UI Integration

#### Settings Page (`app/ui/pages/settings.py`)
- **New Section**: "Google Sheets Results Sync"
- **Controls**:
  - Results Sheet Name input
  - Upload Mode dropdown (Append only / Upsert by key)
  - Auto-upload toggle with interval selector
  - Create/Verify Results Sheet button
  - Upload Now button
  - Real-time status indicator

## Implementation Details

### Database Integration
- Uses existing `FinishEvent` and `Participant` repositories
- Leverages session database manager for thread safety
- No database schema changes required

### API Integration
- Extended Google OAuth scopes to include write access
- Reuses existing authentication service
- Proper token refresh and error handling

### Performance Optimizations
- **Batch Operations**: Minimizes API calls (100 requests per batch)
- **Incremental Sync**: Only uploads changed results
- **Rate Limiting**: Exponential backoff with jitter
- **Memory Efficient**: Streaming data processing for large datasets

## File Structure

```
app/core/services/
├── results_sync_service.py          # Export service + gateway
├── results_sync_orchestrator.py  # Main orchestrator
└── google_auth_service.py          # Updated with write scopes

app/ui/pages/
└── settings.py                     # Updated with Results Sync UI

test/
└── test_results_upload.py           # Comprehensive test suite
```

## Key Design Decisions

### 1. Separation of Concerns
- **Export Service**: Pure data transformation
- **Gateway**: API communication only
- **Orchestrator**: Business logic and state management
- **UI**: Presentation and user interaction

### 2. Error Handling Strategy
- **Graceful Degradation**: Continue timing even if upload fails
- **User Feedback**: Clear error messages without blocking
- **Retry Logic**: Automatic retry with exponential backoff
- **State Preservation**: Maintain pending queue across failures

### 3. Threading Model
- **Worker Threads**: All API calls in background
- **Signal/Slot**: Non-blocking UI communication
- **Progress Updates**: Real-time user feedback
- **Clean Shutdown**: Proper resource cleanup

## Security Considerations

### 1. OAuth Scopes
- Updated from `spreadsheets.readonly` to `spreadsheets` (read/write)
- Minimal required permissions for functionality

### 2. Data Validation
- Input sanitization for all user inputs
- SQL injection prevention in database operations
- Safe header handling for sheet operations

### 3. Error Information
- No sensitive data in logs
- Generic error messages for UI
- Secure token storage

## Testing Strategy

### 1. Unit Tests
- ResultsExportService data transformation
- SheetsResultsGateway API operations
- ResultsSyncService state management
- Error handling and edge cases

### 2. Integration Tests
- End-to-end upload workflow
- UI interaction testing
- Background processing verification
- Error recovery scenarios

## Future Extensibility

### 1. Lap Times Support
- Data model already includes `LapTimes` column
- JSON string representation for complex data
- Ready for RFID lap time integration

### 2. Multi-Race Support
- `RaceId` column enables race separation
- Composite key support for upsert mode
- Configurable per-race sync settings

### 3. Advanced Sync Modes
- Delta sync for minimal API usage
- Conflict resolution strategies
- Audit trail support

## Performance Benchmarks

### Target Performance
- **3000 participants**: < 2 seconds initial load
- **500 results**: < 5 seconds upload
- **API calls**: < 10 batches for full sync
- **Memory usage**: < 50MB for large datasets

### Optimization Techniques
- Streaming data processing
- Batch API operations
- Connection pooling
- Efficient data structures
- Minimal UI updates

This implementation provides a robust, scalable, and user-friendly Google Sheets Results Upload feature that integrates seamlessly with the existing ChipTimer architecture.
