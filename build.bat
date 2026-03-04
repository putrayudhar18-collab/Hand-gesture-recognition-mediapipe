@echo off
echo ========================================
echo Building Virtual Mouse + Voice Keyboard
echo ========================================
echo.

REM Activate virtual environment
call venv\Scripts\activate.bat

REM Build the executable
echo Building executable...
pyinstaller --onefile --windowed --name "VirtualMouse" --icon=NONE ^
    --hidden-import=cv2 ^
    --hidden-import=mediapipe ^
    --hidden-import=pyautogui ^
    --hidden-import=numpy ^
    --hidden-import=PIL ^
    --hidden-import=speech_recognition ^
    --collect-data=mediapipe ^
    bot.py

echo.
echo ========================================
echo Build complete!
echo Executable location: dist\VirtualMouse.exe
echo ========================================
pause
