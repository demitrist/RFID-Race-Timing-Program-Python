# Google Sheets Lap Data Fix Summary

## Problem
Lap Count, Lap Times, and Fastest Lap data were not being uploaded to Google Sheets despite being visible in the Timing screen. The columns in Google Sheets showed empty values (`0` for LapCount and `[]` for LapTimes).

## Root Cause
The `ResultsExportService.create_result_rows()` method in `results_sync_service.py` was not populating the lap-related fields (`lap_count`, `lap_times`) with actual data from the lap service. The fields were defined in the `ResultRow` class but remained at their default values.

## Solution
Modified `app/core/services/results_sync_service.py` to:

1. **Import lap service**: Added lap service access from app context
2. **Populate lap data**: Added logic to get lap count and lap times from the lap service for each participant
3. **Format lap times**: Calculate lap splits and format them as readable times
4. **Error handling**: Graceful fallback when lap service is unavailable
5. **Add missing field**: Populate `last_updated` timestamp field

## Code Changes

### 1. Lap Service Integration
```python
# In ResultsExportService.__init__()
self.lap_service = getattr(app_context, 'lap_service', None)
```

### 2. Lap Data Population
```python
# In create_result_rows() method
if self.lap_service and participant:
    try:
        # Get lap count for this participant
        result_row.lap_count = self.lap_service.get_participant_lap_count(participant.id, finish.race_id)
        
        # Get lap events and calculate lap times
        laps = self.lap_service.get_participant_laps(participant.id, finish.race_id)
        if laps:
            # Calculate lap splits for formatted display
            lap_splits = self.lap_service.calculate_lap_splits(laps)
            from core.domain.time_formatter import TimeFormatter
            formatter = TimeFormatter()
            lap_times_formatted = [formatter.format_time(split_ms) for split_ms in lap_splits]
            result_row.lap_times = str(lap_times_formatted)
        else:
            result_row.lap_times = "[]"
            
        logger.debug(f"Populated lap data for bib {finish.bib_nr}: count={result_row.lap_count}, times={result_row.lap_times}")
    except Exception as e:
        logger.warning(f"Failed to populate lap data for bib {finish.bib_nr}: {e}")
        result_row.lap_count = 0
        result_row.lap_times = "[]"
else:
    # No lap service available, use defaults
    result_row.lap_count = 0
    result_row.lap_times = "[]"
```

### 3. Last Updated Field
```python
result_row.last_updated = datetime.now().isoformat()
```

## Column Mapping
The fix ensures data is placed in the correct Google Sheets columns:

| Column Position | Column Name | Data Source |
|---------------|-------------|-------------|
| 22 | LapCount | `lap_service.get_participant_lap_count()` |
| 23 | LapTimes | `lap_service.calculate_lap_splits()` formatted as times |
| 24 | LastUpdated | Current timestamp |

## Testing
Created comprehensive test suite (`test_google_sheets_lap_fix.py`) that verifies:
- ✅ Lap count is populated from lap service
- ✅ Lap times are calculated and formatted correctly  
- ✅ Data appears in correct positions in Google Sheets row values
- ✅ Error handling works when lap service is unavailable
- ✅ Integration doesn't break existing functionality

## Benefits
1. **Complete Data**: Google Sheets now shows complete lap information
2. **Real-time Updates**: Lap data updates automatically when participants complete laps
3. **Backward Compatibility**: No breaking changes to existing functionality
4. **Error Resilience**: Graceful handling when lap service is unavailable
5. **Debugging**: Enhanced logging for troubleshooting

## Files Modified
- `app/core/services/results_sync_service.py` - Main fix implementation

## Files Created (Testing)
- `test_google_sheets_lap_fix.py` - Comprehensive test suite
- `test_lap_data_integration.py` - Integration test

## Verification
Run the test suite to verify the fix:
```bash
python test_google_sheets_lap_fix.py
```

The fix ensures that when participants complete laps in a race, their lap count and individual lap times will be properly uploaded to Google Sheets in the correct columns, resolving the issue where these fields showed empty values.
