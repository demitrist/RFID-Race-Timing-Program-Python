# Edit Participant Test Checklist

## 🎯 Test Objectives
Verify that Edit Participant functionality works end-to-end without crashes and properly saves/updates participant data.

## 🧪 Test Steps

### 1. Basic Edit Dialog Opening
- [ ] Start application
- [ ] Navigate to Participants tab
- [ ] Import test_debug_import.csv (3 participants)
- [ ] **EXPECTED**: Table shows 3 participants, empty state hidden
- [ ] Click on first participant row
- [ ] **EXPECTED**: Right panel shows participant details, Edit/Remove buttons enabled
- [ ] Click top "Edit" button
- [ ] **EXPECTED**: Edit dialog opens without crashes, all fields populated
- [ ] Click "Cancel" to close dialog
- [ ] **EXPECTED**: Dialog closes, no changes made

### 2. Edit from Right Panel
- [ ] Select a participant row
- [ ] Click "Edit Participant" button in right panel
- [ ] **EXPECTED**: Edit dialog opens with correct participant data
- [ ] Click "Cancel" to close dialog
- [ ] **EXPECTED**: Dialog closes, no changes made

### 3. Edit Multiple Participants Sequentially
- [ ] Select first participant, click Edit, then Cancel
- [ ] Select second participant, click Edit, then Cancel
- [ ] Select third participant, click Edit, then Cancel
- [ ] **EXPECTED**: All dialogs open correctly without crashes
- [ ] **EXPECTED**: Each dialog shows correct participant data

### 4. Save Changes - Basic Fields
- [ ] Select a participant
- [ ] Click Edit
- [ ] Change Name field to "Test Edited Name"
- [ ] Change Surname field to "Test Edited Surname"
- [ ] Click "Save Changes"
- [ ] **EXPECTED**: Dialog closes, table shows updated name
- [ ] **EXPECTED**: Right panel shows updated details
- [ ] **EXPECTED**: Success message shown

### 5. Save Changes - All Field Types
- [ ] Select a participant
- [ ] Click Edit
- [ ] Change multiple fields:
  - [ ] Race#: 999
  - [ ] Title: Dr
  - [ ] Name: John
  - [ ] Surname: Smith
  - [ ] Gender: M
  - [ ] Age: 35
  - [ ] Mobile: 1234567890
  - [ ] Email: john.smith@test.com
  - [ ] Town: Test Town
  - [ ] City: Test City
  - [ ] Country: Test Country
  - [ ] Club: Test Club
  - [ ] ASA Lic: ASA123
  - [ ] Wave: 2
  - [ ] Race: Test Race
  - [ ] Category: Test Category
  - [ ] Chip#: CHIP123
  - [ ] Tag#: TAG123
- [ ] Click "Save Changes"
- [ ] **EXPECTED**: All changes saved and visible in table
- [ ] **EXPECTED**: Right panel shows all updated fields

### 6. Validation Testing
- [ ] Open edit dialog for a participant
- [ ] Clear the Name field
- [ ] Click "Save Changes"
- [ ] **EXPECTED**: Validation error message "Name is required"
- [ ] Clear the Surname field
- [ ] Click "Save Changes"
- [ ] **EXPECTED**: Validation error message "Surname is required"
- [ ] Enter invalid age "abc"
- [ ] Click "Save Changes"
- [ ] **EXPECTED**: Validation error "Age must be a valid number"
- [ ] Enter invalid email "test@"
- [ ] Click "Save Changes"
- [ ] **EXPECTED**: Validation warning about email format
- [ ] Click "Cancel" to close dialog
- [ ] **EXPECTED**: Dialog closes, no changes made

### 7. No Selection Error Handling
- [ ] Ensure no participant is selected
- [ ] Click top "Edit" button
- [ ] **EXPECTED**: Warning message "Please select a participant first"
- [ ] **EXPECTED**: No dialog opens, no crash
- [ ] Ensure no participant is selected
- [ ] Click "Edit Participant" in right panel
- [ ] **EXPECTED**: Same warning message, no crash

### 8. Data Persistence Testing
- [ ] Edit a participant and save changes
- [ ] Navigate to another tab (Dashboard, Race Setup, etc.)
- [ ] Navigate back to Participants tab
- [ ] **EXPECTED**: Changes still visible in table
- [ ] Select the edited participant
- [ ] **EXPECTED**: Right panel shows updated data
- [ ] Click Edit again
- [ ] **EXPECTED**: Dialog shows updated values

### 9. Large Dataset Testing
- [ ] Import large file (998 participants)
- [ ] Wait for import to complete
- [ ] Select a participant in the middle of the list
- [ ] Click Edit
- [ ] **EXPECTED**: Edit dialog opens quickly, no performance issues
- [ ] Make a small change and save
- [ ] **EXPECTED**: Update applies correctly, table remains responsive

### 10. Error Recovery Testing
- [ ] Select a participant
- [ ] Click Edit
- [ ] Make changes and save
- [ ] Select another participant and edit
- [ ] **EXPECTED**: Sequential editing works without errors
- [ ] Try editing the same participant multiple times
- [ ] **EXPECTED**: Consistent behavior, no memory leaks

## 🔍 Expected Success Indicators

### **Dialog Opening**
```
DEBUG: Participant selected: proxy_row=X, source_row=Y
INFO: Participant details populated successfully
```

### **Edit Dialog Working**
```
INFO: Saving participant {id} with updated data
INFO: Successfully updated participant {id}
INFO: Participant updated successfully!
```

### **Validation Working**
```
WARNING: No participant selected for editing
INFO: Participant updated successfully!
```

### **No Crashes**
```
No "type object 'QFormLayout' has no attribute 'AllNonFixedFieldsGrow'" errors
No "name 'QWidget' is not defined" errors
No QModelIndex mapping errors
```

## 🐛 Common Issues & Solutions

### **Issue**: Dialog doesn't open
**Cause**: Selection handler not working or enum error
**Solution**: Check participant selection and QFormLayout enum usage

### **Issue**: Changes don't persist
**Cause**: Update not reaching app_state or not emitting signals
**Solution**: Verify app_state.update_participant() and signal connections

### **Issue**: Validation not working
**Cause**: Missing validation in dialog or incorrect error messages
**Solution**: Check dialog validation methods

### **Issue**: Performance issues with large datasets
**Cause**: Inefficient model updates or blocking operations
**Solution**: Optimize update methods and ensure UI thread operations

## 📊 Test Results Template

```
Test Date: ___________
App Version: ___________

Dialog Opening: ✅ PASS / ❌ FAIL
Edit from Top Button: ✅ PASS / ❌ FAIL
Edit from Right Panel: ✅ PASS / ❌ FAIL
Sequential Editing: ✅ PASS / ❌ FAIL
Save Basic Changes: ✅ PASS / ❌ FAIL
Save All Fields: ✅ PASS / ❌ FAIL
Validation: ✅ PASS / ❌ FAIL
No Selection Handling: ✅ PASS / ❌ FAIL
Data Persistence: ✅ PASS / ❌ FAIL
Large Dataset: ✅ PASS / ❌ FAIL
Error Recovery: ✅ PASS / ❌ FAIL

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
- [ ] Edit dialog opens without crashes
- [ ] Both edit buttons work (top and right panel)
- [ ] Validation prevents invalid data
- [ ] Changes save and persist globally
- [ ] No selection shows warning message
- [ ] Large dataset performance acceptable
- [ ] No "QFormLayout" enum errors
- [ ] No "QWidget" import errors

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
