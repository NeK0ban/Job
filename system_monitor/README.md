# System Monitor

Cross-platform system resource monitor for Windows, Linux, and macOS.

## Features

- Real-time CPU, GPU, RAM, Disk, and Network monitoring
- Process management with kill capability
- Security: authentication, encryption, audit logging
- SQLite data storage with migrations
- PyQt6 GUI with dashboard, charts, and system stats
- CLI interface
- Threshold alerts and notifications

## Requirements

- Python 3.10+
- Windows 10/11, Linux, or macOS

## Installation

```bash
pip install -r requirements.txt
```

## Usage

### GUI Mode
```bash
python main.py --gui
```

### CLI Mode
```bash
python main.py --cli
```

### Status Check
```bash
python main.py --status
```

## Configuration

Edit `config.yaml` to customize thresholds, refresh interval, logging, and security settings.

## Project Structure

```
system_monitor/
├── core/
│   ├── system_monitor.py    # Main monitoring logic
│   ├── process_manager.py   # Process listing and management
│   └── hardware_info.py     # Hardware information
├── security/
│   ├── auth.py              # Authentication
│   ├── encryption.py        # Data encryption
│   ├── process_guard.py     # Protected process rules
│   ├── audit_log.py         # Audit logging
│   ├── validator.py         # Input validation
│   └── permissions.py       # Permission management
├── data/
│   ├── storage.py           # SQLite storage
│   ├── history.py           # History management
│   ├── exporter.py          # Data export
│   ├── importer.py          # Data import
│   └── database.py          # Database models
├── config/
│   └── settings.py          # Settings management
├── ui/gui/
│   ├── main_window.py       # Main application window
│   ├── dashboard.py         # Dashboard with charts
│   ├── process_table.py     # Process table view
│   ├── system_stats.py      # System statistics
│   ├── settings_dialog.py   # Settings dialog
│   └── auth_dialog.py       # Login dialog
├── utils/
│   ├── constants.py         # Application constants
│   ├── exceptions.py        # Custom exceptions
│   ├── formatters.py        # Data formatting
│   ├── helpers.py           # Utility helpers
│   └── logger.py            # Logging setup
├── tests/
│   ├── test_utils.py        # Utils tests
│   ├── test_core.py         # Core tests
│   ├── test_config.py       # Config tests
│   ├── test_security.py     # Security tests
│   └── test_data.py         # Data tests
├── main.py                  # Entry point
├── config.yaml              # Default configuration
├── requirements.txt         # Python dependencies
├── pyproject.toml           # Build configuration
└── run_tests.bat            # Test runner (Windows)
```

## Testing

```bash
python -m pytest tests/ -v
```

Or use the batch script on Windows:
```bash
run_tests.bat
```

## License

MIT
