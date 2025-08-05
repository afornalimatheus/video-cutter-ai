#!/bin/bash

echo "🎬 VIDEO CUTTER AI - Script de Instalação"
echo "=========================================="

# Verificar se Python está instalado
if ! command -v python3 &> /dev/null; then
    echo "❌ Python 3 não está instalado!"
    echo "   Instale Python 3.8+ antes de continuar."
    exit 1
fi

# Verificar se FFmpeg está instalado
if ! command -v ffmpeg &> /dev/null; then
    echo "❌ FFmpeg não está instalado!"
    echo "   Para instalar no macOS: brew install ffmpeg"
    echo "   Para instalar no Ubuntu: sudo apt install ffmpeg"
    exit 1
fi

echo "✅ Python e FFmpeg encontrados!"

# Instalar dependências
echo "📦 Instalando dependências Python..."
pip3 install -r requirements.txt

echo ""
echo "🎉 Instalação concluída!"
echo ""
echo "📝 Próximos passos:"
echo "1. Configure sua chave da OpenAI no arquivo .env (opcional)"
echo "2. Execute: python3 main.py (versão com IA)"
echo "   ou: python3 main_simple.py (versão sem IA)"
echo ""
echo "💡 Dica: Use main_simple.py se não tiver chave da OpenAI"
