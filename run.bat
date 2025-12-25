@echo off
chcp 65001 > nul
color 0A

echo.
echo ╔════════════════════════════════════════════════════════════╗
echo ║     AI Document Generator - Dual Model System Setup       ║
echo ╚════════════════════════════════════════════════════════════╝
echo.

REM Check if Ollama is installed
where ollama >nul 2>&1
if %ERRORLEVEL% NEQ 0 (
    echo ❌ Ollama не установлен!
    echo 📥 Скачайте Ollama: https://ollama.com/download
    pause
    exit /b 1
)

echo ✅ Ollama установлен

REM Check if Ollama is running
curl -s http://localhost:11434/api/tags >nul 2>&1
if %ERRORLEVEL% NEQ 0 (
    echo ⚠️  Ollama не запущен. Запускаю...
    start /B ollama serve
    timeout /t 3 /nobreak >nul
    echo ✅ Ollama запущен
) else (
    echo ✅ Ollama уже запущен
)

REM Check for models
echo.
echo 📦 Проверка моделей...
ollama list | findstr "gpt-oss" >nul
if %ERRORLEVEL% EQU 0 (
    echo ✅ Модель GPT-OSS найдена - отлично!
) else (
    echo ⚠️  Модель GPT-OSS не найдена
    echo.
    echo У вас установлены модели:
    ollama list
    echo.
    echo Рекомендуем использовать GPT-OSS для лучших результатов.
    echo Если хотите установить: ollama pull gpt-oss:latest
    echo.
    pause
)

REM Check Python dependencies
echo.
echo 📦 Проверка Python зависимостей...
pip show Flask >nul 2>&1
if %ERRORLEVEL% NEQ 0 (
    echo 📥 Установка зависимостей...
    pip install -r requirements.txt
    echo ✅ Зависимости установлены
) else (
    echo ✅ Зависимости уже установлены
)

REM Create directories
echo.
echo 📁 Создание директорий...
if not exist "uploads" mkdir uploads
if not exist "outputs" mkdir outputs
echo ✅ Директории созданы

REM Start Flask app
echo.
echo ╔════════════════════════════════════════════════════════════╗
echo ║             🚀 Запуск приложения...                        ║
echo ╚════════════════════════════════════════════════════════════╝
echo.
echo 🌐 Откройте браузер: http://localhost:5000
echo.
echo Нажмите Ctrl+C для остановки
echo.

python app.py
