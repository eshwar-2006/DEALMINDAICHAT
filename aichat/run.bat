@echo off
if exist ".venv\Scripts\activate.bat" (
    call ".venv\Scripts\activate.bat"
) else (
    if exist "venv\Scripts\activate.bat" (
        call "venv\Scripts\activate.bat"
    ) else (
        echo [Info] No venv found. Using the current Python environment.
    )
)
python -m streamlit run app.py
pause
