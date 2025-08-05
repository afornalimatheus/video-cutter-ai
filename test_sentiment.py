#!/usr/bin/env python3
"""
Teste rápido da análise de sentimento
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from main import analyze_sentiment

# Testes da análise de sentimento
test_phrases = [
    "Meu povo não aguenta mais o meu roteiro, cara.",
    "Que jogo fantástico! Foi incrível!",
    "Não tem condição, cara. Está péssimo.",
    "O time jogou bem hoje, foi legal.",
    "Isso é um absurdo! Que raiva!",
    "Estou muito feliz com o resultado.",
    "Foi um jogo normal, nada demais.",
    "Que show de bola! Maravilhoso!",
]

print("🧪 TESTE DE ANÁLISE DE SENTIMENTO")
print("=" * 50)

for i, phrase in enumerate(test_phrases, 1):
    sentiment = analyze_sentiment(phrase)
    print(f"{i}. {sentiment}")
    print(f"   📝 \"{phrase}\"")
    print()

print("✅ Teste concluído!")
