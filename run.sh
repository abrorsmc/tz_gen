#!/bin/bash

echo "╔════════════════════════════════════════════════════════════╗"
echo "║     AI Document Generator - Dual Model System Setup       ║"
echo "╚════════════════════════════════════════════════════════════╝"
echo ""

# Check if Ollama is installed
if ! command -v ollama &> /dev/null; then
    echo "❌ Ollama не установлен!"
    echo "📥 Установите Ollama:"
    echo "   curl -fsSL https://ollama.com/install.sh | sh"
    exit 1
fi

echo "✅ Ollama установлен"

# Check if Ollama is running
if ! curl -s http://localhost:11434/api/tags &> /dev/null; then
    echo "⚠️  Ollama не запущен. Запускаю..."
    ollama serve &
    OLLAMA_PID=$!
    echo "✅ Ollama запущен (PID: $OLLAMA_PID)"
    sleep 3
else
    echo "✅ Ollama уже запущен"
fi

# Check for models
echo ""
echo "📦 Проверка моделей..."
MODELS=$(ollama list)

if echo "$MODELS" | grep -q "gpt-oss"; then
    echo "✅ Модель GPT-OSS найдена - отлично!"
else
    echo "⚠️  Модель GPT-OSS не найдена"
    echo ""
    echo "У вас установлены модели:"
    ollama list
    echo ""
    echo "Рекомендуем использовать GPT-OSS для лучших результатов."
    echo "Если хотите установить: ollama pull gpt-oss:latest"
    echo ""
    read -p "Продолжить с текущими моделями? (y/n) " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        exit 1
    fi
fi

# Check Python dependencies
echo ""
echo "📦 Проверка Python зависимостей..."
if ! pip show Flask &> /dev/null; then
    echo "📥 Установка зависимостей..."
    pip install -r requirements.txt
    echo "✅ Зависимости установлены"
else
    echo "✅ Зависимости уже установлены"
fi

# Create directories
echo ""
echo "📁 Создание директорий..."
mkdir -p uploads outputs
echo "✅ Директории созданы"

# Start Flask app
echo ""
echo "╔════════════════════════════════════════════════════════════╗"
echo "║             🚀 Запуск приложения...                        ║"
echo "╚════════════════════════════════════════════════════════════╝"
echo ""
echo "🌐 Откройте браузер: http://localhost:5000"
echo ""
echo "Нажмите Ctrl+C для остановки"
echo ""

python app.py
