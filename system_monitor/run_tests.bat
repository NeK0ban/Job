@echo off
echo ========================================
echo  System Monitor - Test Runner
echo ========================================
echo.

cd /d "%~dp0"

echo [1/3] Running tests...
python -m pytest tests/ -v --tb=short
if %ERRORLEVEL% neq 0 (
    echo.
    echo [FAIL] Some tests failed!
    pause
    exit /b 1
)

echo.
echo [2/3] Running coverage...
python -m pytest tests/ --cov=core --cov=security --cov=data --cov=utils --cov=config --cov-report=term-missing 2>nul

echo.
echo ========================================
echo  ALL TESTS PASSED
echo ========================================
pause
