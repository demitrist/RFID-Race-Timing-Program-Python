# Google Sheets Results Upload - User Guide

## Overview
The Google Sheets Results Upload feature allows you to automatically upload race results from ChipTimer to your Google Sheets spreadsheet, keeping your timing data synchronized and accessible.

## Setup Instructions

### 1. Configure Google Sheets Connection

1. **Sign in to Google**
   - Go to **Settings → Google Sheets**
   - Click "Sign in with Google"
   - Complete the OAuth flow in your browser
   - Verify you see "Signed in" status

2. **Connect Your Spreadsheet**
   - Paste your Google Sheets URL in the "Spreadsheet URL" field
   - The system will automatically extract the Spreadsheet ID
   - Click "Test Connection" to verify access

### 2. Configure Results Upload

1. **Results Sheet Settings**
   - **Results Sheet Name**: Name of the sheet/tab for results (default: "Results")
   - **Upload Mode**: 
     - "Append only": Adds new results as rows (recommended for audit trail)
     - "Upsert by key": Updates existing participant rows (keeps one row per participant)

2. **Automatic Sync**
   - **Enable Auto-upload**: Turn on automatic synchronization
   - **Interval**: Set sync frequency (30-300 seconds)
   - Recommended: 60-120 seconds for balance

3. **Sheet Management**
   - **Create/Verify Results Sheet**: Creates the Results sheet if missing
   - Validates required headers automatically
   - Offers to fix missing headers with one click

## Usage Instructions

### Manual Upload

1. **Record Race Results**
   - Use the Timing page to record manual finishes or RFID finishes
   - Results appear in the leaderboard immediately

2. **Upload to Google Sheets**
   - Go to **Settings → Google Sheets Results Sync**
   - Click "Upload Now"
   - Monitor progress in the status indicator

3. **Verify Upload**
   - Open your Google Sheets spreadsheet
   - Check the "Results" sheet/tab
   - Results should appear with all participant data + timing information

### Automatic Upload

1. **Enable Auto-sync**
   - Check "Enable Auto-upload" in Settings
   - Set your preferred sync interval
   - The system will upload new results automatically

2. **Monitor Status**
   - Status indicator shows:
     - **Synced**: All results uploaded successfully
     - **Pending**: New results waiting to upload
     - **Error**: Upload failed, will retry automatically

3. **Continue Timing**
   - Auto-sync runs in background, doesn't interfere with timing
   - Continue recording finishes normally

## Data Format

### Results Sheet Columns

The Results sheet includes these columns:

#### Participant Information (same as import)
- **Race#**: Participant's race/bib number
- **Title**: Participant title (Mr/Mrs/etc.)
- **Name**: First name
- **Surname**: Last name
- **Gen**: Gender (M/F/U)
- **Age**: Age
- **Mobile**: Mobile phone number
- **Email**: Email address
- **Town**: Town
- **City**: City
- **Country**: Country
- **Club**: Club/organization
- **ASA Lic**: Athletics license number
- **Wave**: Wave number
- **Race**: Race name
- **Cat**: Category
- **Chip#**: Chip number
- **Tag#**: Tag number

#### Race Results Information
- **Placement**: Finish position (1st, 2nd, etc.)
- **Time**: Finish time in HH:MM:SS.mmm format
- **FinishTimestamp**: ISO datetime when finish was recorded
- **Status**: Finish status (Finished/DNF/DSQ)
- **Source**: How finish was recorded (Manual/RFID)
- **LapCount**: Number of laps (0 for now)
- **LapTimes**: Lap times in JSON format (empty for now)
- **LastUpdated**: When this result was last synced
- **RaceId**: Internal race identifier

## Troubleshooting

### Common Issues

#### "Permission Denied" Error
- **Cause**: Spreadsheet not shared with edit access
- **Solution**: 
  1. Open your Google Sheets document
  2. Click "Share" button
  3. Add your Google account with "Editor" access
  4. Try upload again

#### "Sheet Not Found" Error
- **Cause**: Incorrect spreadsheet ID or sheet name
- **Solution**:
  1. Verify the spreadsheet URL is correct
  2. Check the Results sheet name matches exactly
  3. Use "Create/Verify Results Sheet" button

#### "Rate Limit Exceeded" Error
- **Cause**: Too many API requests in short time
- **Solution**: 
  1. Wait a few minutes and try again
  2. Auto-sync will automatically retry with backoff
  3. Consider increasing sync interval

#### Upload Stuck at "Uploading..."
- **Cause**: Network issue or authentication problem
- **Solution**:
  1. Check internet connection
  2. Verify Google sign-in status
  3. Restart ChipTimer and try again

### Performance Tips

#### For Large Events (1000+ Participants)
- **Use "Upsert by key" mode**: More efficient than append
- **Set longer sync intervals**: 120-300 seconds to avoid rate limits
- **Monitor network**: Ensure stable connection during events

#### For Reliable Operation
- **Test connection first**: Use "Test Connection" before events
- **Enable auto-sync**: Ensures results are backed up continuously
- **Monitor status**: Check status indicator regularly
- **Keep browser open**: For quick OAuth if needed

## Best Practices

### Before Events
1. Test Google Sheets connection
2. Create/verify Results sheet
3. Configure upload settings
4. Test manual upload with sample data

### During Events
1. Enable auto-sync for continuous backup
2. Monitor status indicator for sync health
3. Continue timing normally - sync runs in background
4. Don't manually refresh during active sync

### After Events
1. Verify all results appear in Google Sheets
2. Check for any error statuses in the Results sheet
3. Export or share Results sheet as needed

## Integration Notes

### With Existing Participants Import
- Results upload works with participants imported from Google Sheets
- Uses same spreadsheet for both import and results
- Maintains data consistency across import/export

### With Local Participants Import
- Results upload works with locally imported participants
- Requires spreadsheet configuration in Settings
- One-time setup for continuous use

### Multi-Race Events
- Each race's results are tagged with RaceId
- Results can be filtered by race in Google Sheets
- Upload mode affects how multiple races are handled

## Support

For technical support or questions:
1. Check the status indicators in Settings
2. Review error messages for specific guidance
3. Ensure Google Sheets sharing is maintained
4. Test with small datasets before large events

The Google Sheets Results Upload feature provides reliable, automatic synchronization of your race timing data with minimal configuration and maximum flexibility.
