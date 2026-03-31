# ChipTimer - RFID Race Timing Application

**Phase 1: UI Foundation Complete**

A professional Windows desktop application for RFID race timing, built with PyQt6. This Phase 1 release provides the complete UI foundation with modern design and responsive layout.

## 🚀 Features (Phase 1)

### UI Foundation
- **Modern Dark Theme**: VS Code-inspired aesthetic with clean, professional design
- **Responsive Layout**: Adapts to different screen sizes and DPI settings
- **Complete Navigation**: Sidebar navigation with all pages implemented
- **Reusable Components**: Modular UI components for scalability

### Application Pages
1. **Dashboard** - Race overview with summary cards and activity feed
2. **Race Setup** - Race configuration and timing preferences
3. **Participants** - Participant management with table and filters
4. **Timing (Live)** - Live timing controls and reader status
5. **Leaderboard / Results** - Results display with filtering options
6. **Exports** - Export options for various formats
7. **Devices / Readers** - RFID reader management
8. **Settings** - Application preferences and theming
9. **Help / About** - Application information and documentation

### Technical Features
- **Clean Architecture**: Separation of concerns with modular structure
- **Type Hints**: Full type annotation support
- **Logging**: Comprehensive logging system
- **Error Handling**: Graceful error handling and user feedback
- **Keyboard Navigation**: Arrow key navigation in sidebar
- **Placeholder Actions**: All buttons show "Coming soon" messages

## 📋 System Requirements

- **Windows 10/11** (Primary target)
- **Python 3.9+**
- **Minimum Resolution**: 1200x800
- **Recommended Resolution**: 1400x900 or higher

## 🛠️ Installation

### 1. Clone or Download
```bash
# Clone the repository
git clone <repository-url>
cd "Chip UI"

# Or download and extract the ZIP file
```

### 2. Install Dependencies
```bash
# Install required packages
pip install -r requirements.txt
```

### 3. Run the Application
```bash
Race#	Title	Name	Surname	Gen	Age	Mobile	Email	Town	City	Country	Club	ASA Lic	Wave	Race	Cat	Chip#	Tag#	Placement	Time	FinishTimestamp	Status	Source	LapCount	LapTimes	Fastest Lap	LastUpdated	RaceId
1		Mary	Johnson	F	24		mary.johnson@example.com	Kennethstad	East Jacobside	South Africa	Weber-Park	72073	None	42km	F40-49	CHIP-327675147eec4f67		2	00:00:30.08	2026-03-26 12:29:41	Finished	manual	6	['00:15:16', '00:00:30', '00:00:32', '00:00:30', '00:00:30', '00:01:40']	00:00:30	2026-03-26 12:30:02	e1715032-0c0b-489e-b979-b6aef5b50cb6
2		Jennifer	Wilson	F	33		jennifer.wilson@example.com	Stewartberg	Garyhaven	South Africa	Kelly, Hull and Palmer	44173	None	5km	F20-29	CHIP-cb1cdb20a2a6a2e5		0		2026-03-26 12:30:02	Running	Manual	0	[]		2026-03-26 12:30:02	
3		Tracy	Sanchez	F	50		tracy.sanchez@example.com	Port Joseph	Lake Kristenshire	South Africa	Barrera Group	22067	None	42km	F30-39	CHIP-e3af5994f7af27b7		0		2026-03-26 12:30:02	Running	Manual	0	[]		2026-03-26 12:30:02	
4		Kelly	Buck	F	21		kelly.buck@example.com	Barbaraville	West Diana	South Africa	Oliver LLC		None	42km	F30-39	CHIP-ff474bdfccef0150		4	00:00:30.12	2026-03-26 12:29:41	Finished	manual	6	['00:15:16', '00:00:30', '00:00:32', '00:00:30', '00:00:30', '00:01:41']	00:00:30	2026-03-26 12:30:02	e1715032-0c0b-489e-b979-b6aef5b50cb6
5		Adam	Munoz	M	59		adam.munoz@example.com	Jasontown	East Megan	South Africa	Lee Inc	66671	None	10km	M40-49	CHIP-dedcd8d6bd708dd8		6	00:00:30.19	2026-03-26 12:29:41	Finished	manual	1	['00:03:35']	00:03:35	2026-03-26 12:30:02	feda68ca-0980-404d-ab78-e1c2cf074ab2
6		Pamela	Martinez	F	59		pamela.martinez@example.com		Fischerchester	South Africa	Miller, Mack and Webster	14833	None	42km	F40-49	CHIP-82eb2345fcd484cd		1	00:00:30.01	2026-03-26 12:29:41	Finished	manual	6	['00:15:16', '00:00:30', '00:00:32', '00:00:30', '00:00:30', '00:01:40']	00:00:30	2026-03-26 12:30:02	e1715032-0c0b-489e-b979-b6aef5b50cb6
7		Taylor	Reed	M	64		taylor.reed@example.com	Rebeccashire	New Kenneth	South Africa	Krause-Nelson	28991	None	42km	M30-39	CHIP-4ecf793ee19b6d93		0		2026-03-26 12:30:02	Running	Manual	0	[]		2026-03-26 12:30:02	
8		Janice	Williams	F	60		janice.williams@example.com	Michaelport	Jamesstad	South Africa	Kramer and Sons	33072	None	10km	F30-39	CHIP-6e81e4b6bc74ce4a		1	00:00:29.99	2026-03-26 12:29:41	Finished	manual	1	['00:03:35']	00:03:35	2026-03-26 12:30:02	feda68ca-0980-404d-ab78-e1c2cf074ab2
9		Unknown_9	Wilson	F	18		kristen.wilson@example.com	Hernandezmouth	North Sandraville	South Africa	Wood-Richardson	40274	None	21km	F40-49	CHIP-125bc4e5e6e683fc		1	00:04:25.26	2026-03-26 12:29:41	Finished	manual	7	['00:00:12', '00:00:30', '00:00:30', '00:00:31', '00:00:30', '00:00:30', '00:01:40']	00:00:12	2026-03-26 12:30:02	2636a86c-3df9-40ca-a8fe-c5bedb212265
10		James	Rodriguez	M	64		james.rodriguez@example.com	Fryeborough	North Johnville	South Africa	Rollins Ltd		None	10km	M40-49	CHIP-8b51959153546e82		3	00:00:30.02	2026-03-26 12:29:41	Finished	manual	1	['00:03:35']	00:03:35	2026-03-26 12:30:02	feda68ca-0980-404d-ab78-e1c2cf074ab2
11		Victoria	Olson	F	41		victoria.olson@example.com	East Katherine	North Samanthafurt	South Africa	Archer Inc	88423	None	10km	F30-39	CHIP-da4f5e7f706f3b7a		7	00:00:30.36	2026-03-26 12:29:41	Finished	manual	1	['00:03:36']	00:03:36	2026-03-26 12:30:02	feda68ca-0980-404d-ab78-e1c2cf074ab2
12		Christina	Jackson	F	40		christina.jackson@example.com	Kimberlyborough	Port Miguelhaven	South Africa	Preston Ltd	79518	None	5km	F40-49	CHIP-5f182e1cb0815cad		2	00:00:30.35	2026-03-26 12:29:41	Finished	manual	1	['00:05:57']	00:05:57	2026-03-26 12:30:02	f0046d6e-9075-4217-ac7f-3df1c503712e
13		Jeffery	Woods	M	50		jeffery.woods@example.com	South Stephen	Mccormickside	South Africa	Holder LLC	95021	None	5km	M30-39	CHIP-7a69861bbb9fee81		1	00:00:30.17	2026-03-26 12:29:42	Finished	manual	1	['00:05:58']	00:05:58	2026-03-26 12:30:02	f0046d6e-9075-4217-ac7f-3df1c503712e
14		Andrew	Copeland	M	64		andrew.copeland@example.com	Benjaminport		South Africa	Sanford-Rodriguez	61102	None	21km	M40-49	CHIP-735d061dedd74346		2	00:04:25.37	2026-03-26 12:29:41	Finished	manual	7	['00:00:12', '00:00:30', '00:00:30', '00:00:31', '00:00:30', '00:00:30', '00:01:40']	00:00:12	2026-03-26 12:30:02	2636a86c-3df9-40ca-a8fe-c5bedb212265
15		Michael	Abbott	M	40		michael.abbott@example.com	Lake Lindafurt	Mooretown	South Africa	Berg LLC	44969	None	42km	M20-29	CHIP-8f10719a95910897		6	00:00:30.36	2026-03-26 12:29:41	Finished	manual	6	['00:15:16', '00:00:30', '00:00:32', '00:00:30', '00:00:30', '00:01:40']	00:00:30	2026-03-26 12:30:02	e1715032-0c0b-489e-b979-b6aef5b50cb6
16		Kirsten	Perez	F	59		kirsten.perez@example.com	South Ryanville	Jamesfort	South Africa	Smith-Bradley	79080	None	21km	F30-39	CHIP-d14e0dc007d5df35		4	00:04:25.92	2026-03-26 12:29:41	Finished	manual	7	['00:00:13', '00:00:30', '00:00:30', '00:00:31', '00:00:30', '00:00:30', '00:01:40']	00:00:13	2026-03-26 12:30:02	2636a86c-3df9-40ca-a8fe-c5bedb212265
17		Corey	Armstrong	M	25		corey.armstrong@example.com	Williamfurt	Sharonfort	South Africa	Barnes Group	17077	None	42km	M20-29	CHIP-0f49e0ff33f747d1		3	00:00:30.11	2026-03-26 12:29:41	Finished	manual	6	['00:15:16', '00:00:30', '00:00:32', '00:00:30', '00:00:30', '00:01:40']	00:00:30	2026-03-26 12:30:02	e1715032-0c0b-489e-b979-b6aef5b50cb6
18		Kristin	Garcia	F	34		kristin.garcia@example.com	South Shannonville	South Allenfurt	South Africa	Allen Inc	59288	None	10km	F30-39	CHIP-df241f56e4c31841		8	00:00:30.37	2026-03-26 12:29:41	Finished	manual	1	['00:03:36']	00:03:36	2026-03-26 12:30:02	feda68ca-0980-404d-ab78-e1c2cf074ab2
19		George	Davis	M	53		george.davis@example.com	Henryfurt	Hallville	South Africa	Bush, Morgan and Green	64094	None	10km	M20-29	CHIP-e61929905d681c44		9	00:00:30.41	2026-03-26 12:29:41	Finished	manual	1	['00:03:36']	00:03:36	2026-03-26 12:30:02	feda68ca-0980-404d-ab78-e1c2cf074ab2
20		Elizabeth	Unknown_20	F	22		elizabeth.zimmerman@example.com	Hardinstad	North Anthonyhaven	South Africa	Martinez, Swanson and Roy	27264	None	10km	F20-29	CHIP-2175eb3440b0e239		0		2026-03-26 12:30:02	Running	Manual	0	[]		2026-03-26 12:30:02	
21		Patrick	Mcguire	M	49		patrick.mcguire@example.com	North Matthewside	South Rachel	South Africa	King, Ryan and Sanchez	41261	None	21km	M20-29	CHIP-33a63ebe71b5122c		3	00:04:25.54	2026-03-26 12:29:41	Finished	manual	7	['00:00:12', '00:00:30', '00:00:30', '00:00:32', '00:00:30', '00:00:30', '00:01:40']	00:00:12	2026-03-26 12:30:02	2636a86c-3df9-40ca-a8fe-c5bedb212265
22		Veronica	Hill	F	38		veronica.hill@example.com	Wileyton	Diazfort	South Africa	Walters-Powers		None	5km	F40-49	CHIP-37443c3830756d05		3	00:00:30.51	2026-03-26 12:29:42	Finished	manual	1	['00:05:58']	00:05:58	2026-03-26 12:30:02	f0046d6e-9075-4217-ac7f-3df1c503712e
23		Michael	Cummings	M	20		michael.cummings@example.com	East Mary	North Alyssaburgh	South Africa	Griffin and Sons	72613	None	42km	M20-29	CHIP-14bcd6053d6ee87e		5	00:00:30.27	2026-03-26 12:29:41	Finished	manual	6	['00:15:17', '00:00:30', '00:00:32', '00:00:30', '00:00:30', '00:01:40']	00:00:30	2026-03-26 12:30:02	e1715032-0c0b-489e-b979-b6aef5b50cb6
24		Karen	Leonard	F	55		karen.leonard@example.com	Taylorborough	Victoriaport	South Africa	Ortega Group	35313	None	10km	F40-49	CHIP-541526e6f71b822a		2	00:00:29.99	2026-03-26 12:29:41	Finished	manual	1	['00:03:35']	00:03:35	2026-03-26 12:30:02	feda68ca-0980-404d-ab78-e1c2cf074ab2
25		Martha	Barnett	F	44		martha.barnett@example.com	Lake Thomastown	Cruzchester	South Africa	Gibson-Moreno	20848	None	42km	F30-39	CHIP-8448817e0a41a001		7	00:00:30.48	2026-03-26 12:29:41	Finished	manual	6	['00:15:16', '00:00:30', '00:00:32', '00:00:30', '00:00:30', '00:01:40']	00:00:30	2026-03-26 12:30:02	e1715032-0c0b-489e-b979-b6aef5b50cb6
26		Matthew	Knox	M	54		matthew.knox@example.com	South Jennifermouth	Youngside	South Africa	Fitzgerald, Smith and Anderson	52317	None	5km	M20-29	CHIP-ed1a0eb06ff9adb8		0		2026-03-26 12:30:02	Running	Manual	0	[]		2026-03-26 12:30:02	
27		Elizabeth	Reed	F	31		elizabeth.reed@example.com	Scottland	East Kelseystad	South Africa	Baxter PLC	54919	None	10km	F30-39	CHIP-905a560bdc8599ba		4	00:00:30.03	2026-03-26 12:29:41	Finished	manual	1	['00:03:35']	00:03:35	2026-03-26 12:30:02	feda68ca-0980-404d-ab78-e1c2cf074ab2
28		Scott	Berry	M	55		scott.berry@example.com	North Jamesmouth	Tonyamouth	South Africa	Browning Inc	26319	None	21km	M30-39	CHIP-bb8d1ec6e630a259		5	00:04:26.04	2026-03-26 12:29:41	Finished	manual	7	['00:00:12', '00:00:30', '00:00:30', '00:00:31', '00:00:30', '00:00:30', '00:01:40']	00:00:12	2026-03-26 12:30:02	2636a86c-3df9-40ca-a8fe-c5bedb212265
29		Kevin	Ryan	M	56		kevin.ryan@example.com	East Jillland	Suefurt	South Africa	Mendoza-Bird	87882	None	5km	M40-49	CHIP-35b19fdd5e484d94		0		2026-03-26 12:30:02	Running	Manual	0	[]		2026-03-26 12:30:02	
30		Brandy	Vance	F	18		brandy.vance@example.com			South Africa	Cooley, Williams and Ball	41070	None	10km	F40-49	CHIP-a56b65be0abefced		5	00:00:30.06	2026-03-26 12:29:41	Finished	manual	1	['00:03:35']	00:03:35	2026-03-26 12:30:02	feda68ca-0980-404d-ab78-e1c2cf074ab2
31		Demitri	Steyn	M	21	649241846				South Africa	Titan Racing		None	42km	M20-29			0		2026-03-26 12:30:02	Running	Manual	0	[]		2026-03-26 12:30:02	
# Run from the project root directory![alt text](image.png)
```

## 📁 Project Structure

```
Chip UI/
├── app/
│   ├── __init__.py
│   ├── main.py                 # Application entry point
│   ├── core/
│   │   ├── __init__.py
│   │   ├── config.py          # Configuration constants
│   │   └── logging_setup.py   # Logging configuration
│   ├── ui/
│   │   ├── __init__.py
│   │   ├── theme.qss          # QSS styling theme
│   │   ├── main_window.py     # Main application window
│   │   ├── components/        # Reusable UI components
│   │   │   ├── __init__.py
│   │   │   ├── sidebar.py     # Navigation sidebar
│   │   │   ├── topbar.py      # Top bar with status
│   │   │   ├── cards.py       # Card components
│   │   │   ├── tables.py      # Table components
│   │   │   └── empty_state.py # Empty state components
│   │   └── pages/             # Application pages
│   │       ├── __init__.py
│   │       ├── dashboard.py
│   │       ├── race_setup.py
│   │       ├── participants.py
│   │       ├── timing_live.py
│   │       ├── results.py
│   │       ├── exports.py
│   │       ├── devices.py
│   │       ├── settings.py
│   │       └── about.py
│   └── assets/                # Static assets (logos, etc.)
├── requirements.txt
└── README.md
```

## 🎨 Design System

### Colors
- **Primary Red**: `#E50000`
- **Black**: `#000000`
- **White**: `#FFFFFF`
- **Light Gray**: `#B0B0B0`
- **Medium Gray**: `#757575`
- **Dark Gray**: `#3C3C3C`

### Typography
- **Font Family**: Segoe UI, Arial, sans-serif
- **Font Sizes**: 10px - 32px scale
- **Weights**: Normal, Bold

### Spacing
- **Scale**: 4px, 8px, 16px, 24px, 32px, 48px
- **Consistent**: 8px base unit throughout

## 🔧 Development Notes

### Phase 1 Scope
This release includes **UI foundation only**. No business logic, RFID scanning, database operations, or networking is implemented. All interactive elements show placeholder messages.

### Architecture
- **Clean Architecture**: Clear separation between UI, core, and business logic
- **Signal/Slot Pattern**: PyQt6's signal/slot mechanism for loose coupling
- **Component-Based**: Reusable UI components for maintainability
- **Configuration-Driven**: Centralized configuration for colors, spacing, etc.

### Styling
- **QSS Theme**: Complete styling using Qt Style Sheets
- **Dark/Light Ready**: Theme system prepared for light theme support
- **DPI-Friendly**: Scalable design for high-DPI displays
- **Modern Aesthetic**: Inspired by VS Code and modern admin dashboards

## 🚦 Usage

### Navigation
- **Sidebar**: Click items or use arrow keys + Enter
- **Menu Bar**: File operations and navigation shortcuts
- **Keyboard Shortcuts**: Standard shortcuts (Ctrl+N, Ctrl+O, etc.)

### Pages
- Each page is fully designed with empty states
- All buttons and controls are functional (show placeholders)
- Tables support search and filtering where applicable
- Responsive layout adapts to window resizing

## 🔮 Future Phases

**Phase 2**: Business Logic & RFID Integration
- RFID scanning and chip detection
- Race timing logic and state management
- Database integration for data persistence
- Real-time updates and live results

**Phase 3**: Advanced Features
- Import/export functionality
- Advanced reporting and analytics
- Multi-language support
- Cloud synchronization

**Phase 4**: Production Features
- Licensing system
- Automatic updates
- Advanced error handling
- Performance optimization

## 🐛 Troubleshooting

### Common Issues

**Application won't start**
```bash
# Check Python version (3.9+ required)
python --version

# Reinstall dependencies
pip install -r requirements.txt --force-reinstall
```

**Styling issues**
- Ensure Windows display scaling is set to 100% or test with different scales
- Check that PyQt6 is properly installed

**Performance issues**
- Close other applications to free up memory
- Ensure graphics drivers are up to date

### Logging
The application logs to console by default. Check the console output for error messages.

## 📞 Support

For Phase 1 issues:
- Check the troubleshooting section above
- Verify all dependencies are installed correctly
- Ensure you're running from the correct directory

## 📄 License

Proprietary - All rights reserved.

---

**ChipTimer v1.0.0 - Phase 1: UI Foundation**  
*Professional RFID Race Timing for Windows*
