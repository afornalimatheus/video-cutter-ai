# 🎬 Video Cutter AI

Um projeto Python que utiliza IA para identificar automaticamente os melhores momentos de vídeos do YouTube e criar clips curtos automaticamente.

## 🚀 Funcionalidades

- ✅ Download automático de vídeos do YouTube
- ✅ Transcrição automática com Whisper AI
- ✅ Análise inteligente com OpenAI GPT para identificar momentos relevantes
- ✅ **Análise de sentimento** em cada segmento (😊 Positivo, 😠 Negativo, 😐 Neutro)
- ✅ Corte automático ou manual de vídeos
- ✅ Interface simples e intuitiva com emojis informativos

## 📋 Pré-requisitos

1. **Python 3.8+**
2. **FFmpeg** instalado no sistema
3. **Chave API da OpenAI** (para análise automática)

### Instalação do FFmpeg no macOS:
```bash
brew install ffmpeg
```

### Instalação do FFmpeg no Ubuntu/Debian:
```bash
sudo apt update
sudo apt install ffmpeg
```

### Instalação do FFmpeg no Windows:
Baixe de: https://ffmpeg.org/download.html

## 🛠️ Instalação

1. Clone ou baixe este projeto
2. Instale as dependências:
```bash
pip install -r requirements.txt
```

3. Configure sua chave API da OpenAI:
```bash
export OPENAI_API_KEY="sua_chave_api_aqui"
```

## 🎯 Como usar

1. Execute o programa:
```bash
python main.py
```

2. Cole a URL do vídeo do YouTube quando solicitado

3. Escolha o modo de corte:
   - **Automático com IA**: A IA analisará o conteúdo e sugerirá os melhores momentos
   - **Manual**: Você escolhe manualmente quais segmentos cortar

4. Os clips serão salvos na pasta `cuts/`

### 📤 **Resultado:**

Os clips são salvos na pasta `cuts/` com nomes descritivos como:
- `clip_01_(15.3s).mp4` - Clip de 15.3 segundos
- `clip_02_(8.7s).mp4` - Clip de 8.7 segundos

Cada segmento mostra:
- ⏰ **Timestamp** preciso do início e fim
- 😊😠😐 **Sentimento** detectado automaticamente  
- 📝 **Texto** transcrito do segmento
- 💡 **Razão** pela qual foi selecionado

## 📁 Estrutura do projeto

```
video-cutter-ai/
├── main.py                 # Arquivo principal
├── requirements.txt        # Dependências Python
├── downloads/              # Vídeos e áudios baixados
├── transcripts/           # Transcrições geradas
└── cuts/                  # Clips finais gerados
```

## 🤖 Como funciona a IA

A IA analisa a transcrição do vídeo procurando por:

- 💥 Frases de impacto ou citações marcantes
- 😂 Momentos engraçados ou surpreendentes  
- 💡 Conselhos práticos ou insights valiosos
- ❤️ Momentos emocionais ou inspiradores
- 🎯 Conclusões importantes

## 📝 Exemplos de uso

### Podcasts
- Extrai os melhores insights e citações
- Identifica momentos engraçados
- Destaca conselhos práticos

### Vídeos educativos
- Corta explicações importantes
- Destaca conceitos-chave
- Isola exemplos práticos

### Entrevistas
- Extrai respostas impactantes
- Identifica momentos emocionais
- Destaca revelações importantes

## ⚙️ Configurações avançadas

### Qualidade do vídeo
Por padrão, baixa vídeos em 720p. Para alterar:
```python
'format': 'best[height<=1080]'  # Para 1080p
'format': 'worst'               # Para menor qualidade
```

### Modelo do Whisper
Por padrão usa o modelo "base". Opções:
- `tiny`: Mais rápido, menos preciso
- `base`: Padrão (recomendado)
- `small`: Mais preciso, mais lento
- `medium`: Muito preciso, muito lento
- `large`: Máxima precisão, muito lento

## 🛠️ Solução de problemas

### Erro de API Key da OpenAI
```bash
# No macOS/Linux
export OPENAI_API_KEY="sua_chave"

# No Windows
set OPENAI_API_KEY=sua_chave
```

### Erro de FFmpeg não encontrado
Certifique-se de que o FFmpeg está instalado e no PATH do sistema.

### Erro de permissão no YouTube
Alguns vídeos podem ter restrições. Tente vídeos públicos.

## 📄 Licença

Este projeto é open source e está disponível sob a licença MIT.
