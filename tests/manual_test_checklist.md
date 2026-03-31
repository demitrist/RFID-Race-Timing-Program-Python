# Manual Test Checklist - Participants Import Fix

## 🎯 Test Objectives
Verify that imported participants appear immediately in the Participants table instead of showing empty state.

## 🧪 Test Steps

### 1. Basic Import Test
- [ ] Start the application
- [ ] Navigate to Participants tab
- [ ] Confirm "No participants registered yet" placeholder is visible
- [ ] Click Import button
- [ ] Enter admin password (admin1234)
- [ ] Select test_debug_import.csv
- [ ] Wait for import to complete
- [ ] **EXPECTED**: Table shows 3 participants, empty state hidden
- [ ] **DIAGNOSTIC**: Check logs for diagnostic messages

### 2. Worker Lifecycle Test
- [ ] Complete import successfully
- [ ] Close import progress dialog
- [ ] **EXPECTED**: No "wrapped C/C++ object deleted" errors in logs
- [ ] **DIAGNOSTIC**: Check for "DIAGNOSTIC: import worker cleaned up" message

### 3. Data Store Consistency Test
- [ ] After import, check logs for:
  - `DIAGNOSTIC: import finished - app_state id=<id>`
  - `DIAGNOSTIC: total participants in app_state after import: <count>`
  - `DIAGNOSTIC: app_state id=<id>, current_event='<event>'`
  - `DIAGNOSTIC: participants count=<count>, model rows=<rows>`
  - `DIAGNOSTIC: after set_participants - model rows=<rows>`
- [ ] **EXPECTED**: All app_state IDs match, model rows > 0

### 4. Empty State Toggle Test
- [ ] Import participants successfully
- [ ] **EXPECTED**: Empty state hidden, table visible
- [ ] Navigate to another tab (e.g., Dashboard)
- [ ] Navigate back to Participants
- [ ] **EXPECTED**: Table still shows participants, empty state hidden

### 5. Search/Filter Test
- [ ] With participants visible, type "John" in search box
- [ ] **EXPECTED**: Table filters to show only John Doe
- [ ] Clear search box
- [ ] **EXPECTED**: All 3 participants visible again

### 6. Selection Test
- [ ] Click on first participant row
- [ ] **EXPECTED**: Right panel shows participant details
- [ ] Click on different participant row
- [ ] **EXPECTED**: Right panel updates with new participant details

### 7. Large Import Test (if available)
- [ ] Import larger CSV file (998 participants)
- [ ] **EXPECTED**: UI remains responsive during import
- [ ] **EXPECTED**: Table shows all participants after import
- [ ] **EXPECTED**: No performance issues

## 🔍 Diagnostic Log Analysis

### Success Indicators
```
DIAGNOSTIC: import finished - app_state id=140123456789
DIAGNOSTIC: total participants in app_state after import: 3
DIAGNOSTIC: app_state id=140123456789, current_event='Test Event'
DIAGNOSTIC: participants count=3, model rows=0
DIAGNOSTIC: after set_participants - model rows=3
DIAGNOSTIC: hiding empty state - showing table
DIAGNOSTIC: import worker cleaned up
```

### Failure Indicators
```
DIAGNOSTIC: participants count=3, model rows=0  (Model not updating)
DIAGNOSTIC: showing empty state - no participants for event  (Wrong event filter)
DIAGNOSTIC: no current event - showing all 0 participants  (No data in store)
ERROR: Error cleaning up import: wrapped C/C++ object deleted  (Worker lifecycle issue)
```

## 🐛 Common Issues & Solutions

### Issue: Model shows 0 rows after import
**Cause**: Wrong event filter or app_state mismatch
**Solution**: Check current_event value and app_state ID consistency

### Issue: Empty state never hides
**Cause**: Model rowCount() returns 0 or empty state logic wrong
**Solution**: Verify set_participants() is called and working

### Issue: Worker deletion error
**Cause**: Worker being deleted twice or while still running
**Solution**: Proper signal disconnection and graceful shutdown

## 📊 Test Results Template

```
Test Date: ___________
App Version: ___________

Basic Import: ✅ PASS / ❌ FAIL
Worker Lifecycle: ✅ PASS / ❌ FAIL
Data Store: ✅ PASS / ❌ FAIL
Empty State: ✅ PASS / ❌ FAIL
Search/Filter: ✅ PASS / ❌ FAIL
Selection: ✅ PASS / ❌ FAIL

Issues Found:
1. _________________________
2. _________________________
3. _________________________

Log Analysis:
- App State ID Consistency: ✅ / ❌
- Model Row Count Update: ✅ / ❌
- Empty State Toggle: ✅ / ❌
- Worker Cleanup: ✅ / ❌
```
