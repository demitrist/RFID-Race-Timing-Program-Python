# Manual Test Checklist - Participants Edit Functionality

## 🎯 Test Objectives
Verify that participants can be selected, edited, and removed without crashes, with all changes persisting globally.

## 🧪 Test Steps

### 1. Basic Selection Test
- [ ] Start application
- [ ] Navigate to Participants tab
- [ ] Import test_debug_import.csv (3 participants)
- [ ] **EXPECTED**: Table shows 3 participants, empty state hidden
- [ ] Click on first participant row
- [ ] **EXPECTED**: Right panel shows participant details, Edit/Remove buttons enabled
- [ ] Click on second participant row
- [ ] **EXPECTED**: Right panel updates with new participant details
- [ ] Click on empty area of table to deselect
- [ ] **EXPECTED**: Right panel shows empty state, Edit/Remove buttons disabled

### 2. Edit Dialog Test
- [ ] Select a participant row
- [ ] Click top "Edit" button
- [ ] **EXPECTED**: Edit dialog opens with participant data pre-filled
- [ ] Verify all fields are populated correctly:
  - [ ] Race#, Title, Name, Surname
  - [ ] Gender, Age, Mobile, Email
  - [ ] Town, City, Country, Club
  - [ ] ASA Lic, Wave, Race, Category
  - [ ] Chip#, Tag#
- [ ] Change Name field to "Test Edited Name"
- [ ] Click "Save Changes"
- [ ] **EXPECTED**: Dialog closes, table shows updated name, right panel updates
- [ ] Navigate to another tab and back
- [ ] **EXPECTED**: Changes still present

### 3. Edit Validation Test
- [ ] Open edit dialog for a participant
- [ ] Clear the Name field
- [ ] Click "Save Changes"
- [ ] **EXPECTED**: Validation error message "Name is required"
- [ ] Enter invalid age "abc"
- [ ] Click "Save Changes"
- [ ] **EXPECTED**: Validation error "Age must be a valid number"
- [ ] Enter invalid email "test@"
- [ ] Click "Save Changes"
- [ ] **EXPECTED**: Validation warning about email format
- [ ] Click "Cancel" to close dialog
- [ ] **EXPECTED**: Dialog closes, no changes made

### 4. Remove Participant Test
- [ ] Select a participant row
- [ ] Click top "Remove" button
- [ ] **EXPECTED**: Confirmation dialog appears with participant name
- [ ] Click "No" on confirmation
- [ ] **EXPECTED**: Dialog closes, participant still in table
- [ ] Click "Remove" button again
- [ ] Click "Yes" on confirmation
- [ ] **EXPECTED**: Participant removed from table, right panel shows empty state
- [ ] Navigate to another tab and back
- [ ] **EXPECTED**: Participant still removed

### 5. Search/Filter with Edit Test
- [ ] Import multiple participants (or have existing data)
- [ ] Type search term that filters results
- [ ] Select a filtered participant
- [ ] Click "Edit"
- [ ] **EXPECTED**: Edit dialog opens with correct participant
- [ ] Make a change and save
- [ ] **EXPECTED**: Update applies to correct participant
- [ ] Clear search filter
- [ ] **EXPECTED**: All participants shown, edited participant still updated

### 6. Large Dataset Test
- [ ] Import large file (998 participants)
- [ ] Wait for import to complete
- [ ] Select a participant in the middle of the list
- [ ] Click "Edit"
- [ ] **EXPECTED**: Edit dialog opens quickly, no performance issues
- [ ] Make a small change and save
- [ ] **EXPECTED**: Update applies correctly, table remains responsive

### 7. Edge Cases Test
- [ ] Select participant with minimal data (only required fields)
- [ ] Click "Edit"
- [ ] **EXPECTED**: Dialog opens, optional fields are empty
- [ ] Fill optional fields and save
- [ ] **EXPECTED**: New data persists correctly
- [ ] Select participant with all fields filled
- [ ] Click "Edit"
- [ ] **EXPECTED**: All fields show correct data
- [ ] Clear all optional fields and save
- [ ] **EXPECTED**: Optional fields become empty, required fields preserved

### 8. Error Handling Test
- [ ] Try to edit without selecting any participant
- [ ] **EXPECTED**: No dialog opens, warning in logs
- [ ] Try to remove without selecting any participant
- [ ] **EXPECTED**: No dialog opens, warning in logs
- [ ] Edit participant, then disconnect/reconnect app state (simulate error)
- [ ] **EXPECTED**: Graceful error handling, no crash

## 🔍 Expected Success Indicators

### **Selection Working**
```
DEBUG: Participant selected: proxy_row=X, source_row=Y
INFO: Participant details populated successfully
```

### **Edit Working**
```
INFO: Saving participant {id} with updated data
INFO: Successfully updated participant {id}
INFO: Participant updated successfully!
```

### **Remove Working**
```
INFO: Successfully removed participant {id}
INFO: Participant removed successfully!
```

### **No Crashes**
```
No "wrapped C/C++ object deleted" errors
No QModelIndex mapping errors
No AttributeError on participant access
```

## 🐛 Common Issues & Solutions

### **Issue**: Edit dialog doesn't open
**Cause**: Selection handler not working properly
**Solution**: Check proxy model mapping and selected_participant_id() method

### **Issue**: Changes don't persist
**Cause**: Update not reaching app_state or not emitting signals
**Solution**: Verify app_state.update_participant() and signal connections

### **Issue**: Crash on edit
**Cause**: Invalid participant object or missing fields
**Solution**: Add null checks and validation in dialog

### **Issue**: Wrong participant edited
**Cause**: Proxy model index mapping incorrect
**Solution**: Ensure mapToSource() is used correctly

## 📊 Test Results Template

```
Test Date: ___________
App Version: ___________

Basic Selection: ✅ PASS / ❌ FAIL
Edit Dialog: ✅ PASS / ❌ FAIL
Edit Validation: ✅ PASS / ❌ FAIL
Remove Participant: ✅ PASS / ❌ FAIL
Search/Filter Edit: ✅ PASS / ❌ FAIL
Large Dataset: ✅ PASS / ❌ FAIL
Edge Cases: ✅ PASS / ❌ FAIL
Error Handling: ✅ PASS / ❌ FAIL

Issues Found:
1. _________________________
2. _________________________
3. _________________________

Crashes Encountered:
- None / _________________________

Performance Issues:
- None / _________________________

Data Persistence:
- All changes persist / Some issues / Major issues
```

## 🎯 Acceptance Criteria

### **Must Pass**
- [ ] Selection works without crashes
- [ ] Edit dialog opens with correct data
- [ ] Validation prevents invalid data
- [ ] Changes save and persist globally
- [ ] Remove works with confirmation
- [ ] Search/filter doesn't break editing
- [ ] No "wrapped C/C++ object deleted" errors
- [ ] Large dataset performance acceptable

### **Should Pass**
- [ ] Dialog styling consistent with app theme
- [ ] User-friendly error messages
- [ ] Efficient updates (no full table refresh when possible)
- [ ] Proper button state management

## 🚀 Production Readiness

**Status**: ✅ READY FOR TESTING / ❌ NEEDS FIXES

**Critical Issues**: None / _________________________

**Blocking Issues**: None / _________________________

**Ready for Production**: Yes / No
