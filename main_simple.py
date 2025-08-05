import os
import whisper
import subprocess
import re
import json
from yt_dlp import YoutubeDL
from dotenv import load_dotenv
from textblob import TextBlob

# Carrega variáveis do arquivo .env
load_dotenv()

DOWNLOADS_DIR = "downloads"
TRANSCRIPTS_DIR = "transcripts"
CUTS_DIR = "cuts"

os.makedirs(DOWNLOADS_DIR, exist_ok=True)
os.makedirs(TRANSCRIPTS_DIR, exist_ok=True)
os.makedirs(CUTS_DIR, exist_ok=True)

def download_audio(youtube_url):
    ydl_opts = {
        'format': 'bestaudio/best',
        'outtmpl': f'{DOWNLOADS_DIR}/audio.%(ext)s',
        'postprocessors': [{
            'key': 'FFmpegExtractAudio',
            'preferredcodec': 'mp3',
        }],
        'quiet': True
    }

    with YoutubeDL(ydl_opts) as ydl:
        ydl.download([youtube_url])
    
    return f"{DOWNLOADS_DIR}/audio.mp3"

def download_video(youtube_url):
    """Baixa o vídeo completo do YouTube"""
    ydl_opts = {
        'format': 'best[height<=720]',  # Qualidade 720p ou menor para economizar espaço
        'outtmpl': f'{DOWNLOADS_DIR}/video.%(ext)s',
        'quiet': True
    }

    with YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(youtube_url, download=True)
        ext = info.get('ext', 'mp4')
    
    return f"{DOWNLOADS_DIR}/video.{ext}"

def transcribe_audio(audio_path):
    model = whisper.load_model("base")
    result = model.transcribe(audio_path)
    
    transcript_path = os.path.join(TRANSCRIPTS_DIR, "transcription.txt")
    with open(transcript_path, "w", encoding="utf-8") as f:
        for segment in result["segments"]:
            start = round(segment['start'], 2)
            end = round(segment['end'], 2)
            text = segment['text'].strip()
            f.write(f"[{start} - {end}] {text}\n")
    
    print(f"Transcrição salva em {transcript_path}")
    return result["segments"]

def analyze_sentiment(text):
    """Analisa o sentimento de um texto e retorna emoji + descrição"""
    try:
        # Palavras-chave para sentimentos em português
        positive_words = [
            'feliz', 'alegre', 'bom', 'ótimo', 'excelente', 'maravilhoso', 'incrível',
            'legal', 'bacana', 'positivo', 'amor', 'gosto', 'adoro', 'sucesso',
            'vitória', 'ganhar', 'melhor', 'perfeito', 'fantástico', 'show'
        ]
        
        negative_words = [
            'triste', 'ruim', 'péssimo', 'terrível', 'horrível', 'ódio', 'raiva',
            'não aguenta', 'não tem condição', 'problema', 'erro', 'falha', 'burro',
            'pior', 'mal', 'negativo', 'crítica', 'decepcionante', 'duro'
        ]
        
        text_lower = text.lower()
        
        # Conta palavras positivas e negativas
        positive_count = sum(1 for word in positive_words if word in text_lower)
        negative_count = sum(1 for word in negative_words if word in text_lower)
        
        # Usa TextBlob como backup
        blob = TextBlob(text)
        polarity = blob.sentiment.polarity
        
        # Combina análise por palavras-chave e TextBlob
        if negative_count > positive_count or polarity < -0.1:
            return "😠 Negativo"
        elif positive_count > negative_count or polarity > 0.1:
            return "😊 Positivo"
        else:
            return "😐 Neutro"
            
    except Exception as e:
        return "🤔 Indefinido"

def analyze_content_simple(segments):
    """Análise simples sem IA - seleciona por palavras-chave"""
    keywords = [
        'importante', 'dica', 'segredo', 'incrível', 'surpreendente',
        'nunca', 'sempre', 'melhor', 'pior', 'primeiro', 'último',
        'fundamental', 'essencial', 'chave', 'conclusão', 'resumo'
    ]
    
    cuts = []
    for seg in segments:
        text = seg['text'].lower()
        
        # Verifica se contém palavras-chave
        if any(keyword in text for keyword in keywords):
            cuts.append({
                "start": seg['start'],
                "end": seg['end'],
                "text": seg['text'].strip(),
                "reason": "Contém palavra-chave relevante",
                "sentiment": analyze_sentiment(seg['text'].strip())
            })
        
        # Seleciona segmentos mais longos (provavelmente explicações importantes)
        elif len(seg['text'].split()) > 15:
            cuts.append({
                "start": seg['start'],
                "end": seg['end'],
                "text": seg['text'].strip(),
                "reason": "Segmento longo (explicação detalhada)",
                "sentiment": analyze_sentiment(seg['text'].strip())
            })
    
    # Limita a 8 melhores cortes
    return cuts[:8]

def select_manual_cuts(segments):
    """Permite ao usuário selecionar manualmente os cortes"""
    print("\n📋 Segmentos disponíveis para corte:")
    print("=" * 80)
    
    for i, seg in enumerate(segments, 1):
        start = round(seg['start'], 2)
        end = round(seg['end'], 2)
        text = seg['text'].strip()
        sentiment = analyze_sentiment(text)
        
        print(f"{i:2d}. [{start:6.2f} - {end:6.2f}] {sentiment}")
        print(f"    📝 {text}")
        print()
    
    print("✂️ Digite os números dos segmentos que deseja cortar (separados por vírgula):")
    print("Exemplo: 1,3,5,7")
    
    try:
        selected = input("Segmentos escolhidos: ").strip()
        if not selected:
            return []
        
        indices = [int(x.strip()) - 1 for x in selected.split(',')]
        cuts = []
        
        for idx in indices:
            if 0 <= idx < len(segments):
                seg = segments[idx]
                cuts.append({
                    "start": seg['start'],
                    "end": seg['end'],
                    "text": seg['text'].strip(),
                    "reason": "Selecionado manualmente",
                    "sentiment": analyze_sentiment(seg['text'].strip())
                })
        
        return cuts
        
    except (ValueError, IndexError):
        print("❌ Entrada inválida. Tente novamente.")
        return []

def cut_video(original_video, cuts):
    """Corta o vídeo baseado nos momentos selecionados"""
    if not cuts:
        print("❌ Nenhum corte foi selecionado!")
        return
    
    print(f"\n✂️ Iniciando cortes... ({len(cuts)} clips serão gerados)")
    print("=" * 60)
    
    for i, cut in enumerate(cuts, 1):
        start = cut["start"]
        end = cut["end"]
        duration = round(end - start, 2)
        output = f"{CUTS_DIR}/clip_{i:02d}_({duration}s).mp4"
        
        print(f"🎬 Clip {i}/{len(cuts)}: {duration}s - {cut.get('reason', 'Corte manual')}")
        print(f"   {cut.get('sentiment', '🤔 Indefinido')}")
        print(f"   📝 \"{cut.get('text', '')[:60]}...\"")
        
        cmd = [
            "ffmpeg", "-y", "-ss", str(start), "-to", str(end),
            "-i", original_video, "-c", "copy", output
        ]
        
        result = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        
        if result.returncode == 0:
            print(f"   ✅ Gerado: {output}")
        else:
            print(f"   ❌ Erro ao gerar: {output}")
        
        print()
    
    print(f"🎉 Concluído! {len(cuts)} clips foram salvos na pasta '{CUTS_DIR}/'")

def main():
    """Função principal do programa (versão sem OpenAI)"""
    print("🎬 VIDEO CUTTER (Versão Simples)")
    print("=" * 50)
    
    # Entrada da URL
    YOUTUBE_URL = input("🔗 Cole a URL do vídeo do YouTube: ").strip()
    
    if not YOUTUBE_URL:
        print("❌ URL não pode estar vazia!")
        return
    
    try:
        # Download do vídeo e áudio
        print("\n🔽 Baixando o vídeo...")
        video_path = download_video(YOUTUBE_URL)
        
        print("🔽 Baixando o áudio...")
        audio_path = download_audio(YOUTUBE_URL)

        # Transcrição
        print("🧠 Transcrevendo com Whisper...")
        segments = transcribe_audio(audio_path)
        
        print(f"✅ Transcrição completa! {len(segments)} segmentos encontrados.")
        
        # Escolha do modo de corte
        print("\n🤖 Escolha o modo de corte:")
        print("1. Automático simples (por palavras-chave)")
        print("2. Manual (você escolhe)")
        
        while True:
            choice = input("\nDigite 1 ou 2: ").strip()
            
            if choice == "1":
                print("\n🤖 Analisando conteúdo com palavras-chave...")
                cuts = analyze_content_simple(segments)
                
                if cuts:
                    print(f"\n🎯 Encontrados {len(cuts)} momentos interessantes:")
                    for i, cut in enumerate(cuts, 1):
                        duration = round(cut['end'] - cut['start'], 2)
                        print(f"{i}. [{cut['start']:.1f}s - {cut['end']:.1f}s] ({duration}s)")
                        print(f"   💡 {cut['reason']}")
                        print(f"   {cut.get('sentiment', '🤔 Indefinido')}")
                        print(f"   📝 \"{cut['text'][:80]}...\"")
                        print()
                    
                    confirm = input("Confirma esses cortes? (s/n): ").lower()
                    if confirm != 's':
                        cuts = select_manual_cuts(segments)
                else:
                    print("⚠️ Nenhum momento relevante encontrado. Usando modo manual...")
                    cuts = select_manual_cuts(segments)
                break
                
            elif choice == "2":
                cuts = select_manual_cuts(segments)
                break
            else:
                print("❌ Opção inválida. Digite 1 ou 2.")
        
        # Realizar os cortes
        if cuts:
            cut_video(video_path, cuts)
        else:
            print("❌ Nenhum corte foi selecionado. Programa finalizado.")
            
    except KeyboardInterrupt:
        print("\n\n⏹️ Programa interrompido pelo usuário.")
    except Exception as e:
        print(f"\n❌ Erro inesperado: {e}")

if __name__ == "__main__":
    main()
