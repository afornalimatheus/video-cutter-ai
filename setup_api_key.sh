#!/bin/bash

# Script para configurar a API key da OpenAI
echo "🔑 Configuração da API Key OpenAI"
echo "=================================="
echo ""

# Verificar se já existe uma API key configurada
if [ -n "$OPENAI_API_KEY" ]; then
    echo "✅ API Key já está configurada!"
    echo "   Chave (primeiros 10 chars): ${OPENAI_API_KEY:0:10}..."
    echo ""
    read -p "Deseja alterar a chave? (s/N): " change_key
    if [[ ! $change_key =~ ^[Ss]$ ]]; then
        echo "Mantendo a configuração atual."
        exit 0
    fi
fi

echo "📝 Para obter sua chave da API OpenAI:"
echo "   1. Acesse: https://platform.openai.com/api-keys"
echo "   2. Faça login ou crie uma conta"
echo "   3. Clique em 'Create new secret key'"
echo "   4. Copie a chave gerada"
echo ""

read -p "Cole sua API key aqui: " api_key

if [ -z "$api_key" ]; then
    echo "❌ Nenhuma chave fornecida. Cancelando..."
    exit 1
fi

# Criar arquivo .env
echo "OPENAI_API_KEY=$api_key" > .env
echo ""
echo "✅ API Key salva em .env"
echo "💡 Para usar, execute:"
echo "   source .env && python main.py"
echo ""
echo "🔒 IMPORTANTE: Nunca compartilhe sua API key!"
