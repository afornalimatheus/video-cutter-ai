import os
import whisper
import subprocess
import re
import json
from datetime import datetime
from yt_dlp import YoutubeDL
from openai import OpenAI
from dotenv import load_dotenv
from textblob import TextBlob
from datetime import datetime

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
            return "😔 Negativo"
        elif positive_count > negative_count or polarity > 0.1:
            return "😊 Positivo"
        else:
            return "😐 Neutro"
            
    except Exception as e:
        return "🤔 Indefinido"

def load_existing_transcription():
    """Carrega uma transcrição existente se disponível"""
    transcript_path = os.path.join(TRANSCRIPTS_DIR, "transcription.txt")
    
    if not os.path.exists(transcript_path):
        return None
    
    segments = []
    try:
        with open(transcript_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and line.startswith('[') and ']' in line:
                    # Parse do formato: [start - end] text
                    bracket_end = line.find(']')
                    timestamp_part = line[1:bracket_end]
                    text_part = line[bracket_end + 1:].strip()
                    
                    if ' - ' in timestamp_part:
                        start_str, end_str = timestamp_part.split(' - ')
                        start = float(start_str)
                        end = float(end_str)
                        
                        segments.append({
                            'start': start,
                            'end': end,
                            'text': text_part
                        })
        
        return segments
    except Exception as e:
        print(f"❌ Erro ao carregar transcrição: {e}")
        return None

def check_existing_files():
    """Verifica quais arquivos já existem"""
    video_files = []
    audio_file = f"{DOWNLOADS_DIR}/audio.mp3"
    transcript_file = f"{TRANSCRIPTS_DIR}/transcription.txt"
    
    # Procura por arquivos de vídeo
    if os.path.exists(DOWNLOADS_DIR):
        for file in os.listdir(DOWNLOADS_DIR):
            if file.startswith('video.') and file.endswith(('.mp4', '.webm', '.mkv')):
                video_files.append(os.path.join(DOWNLOADS_DIR, file))
    
    return {
        'video': video_files[0] if video_files else None,
        'audio': audio_file if os.path.exists(audio_file) else None,
        'transcript': transcript_file if os.path.exists(transcript_file) else None
    }

def save_ai_analysis(cuts):
    """Salva a análise da IA em arquivo JSON"""
    try:
        analysis_path = os.path.join(TRANSCRIPTS_DIR, "ai_analysis.json")
        with open(analysis_path, "w", encoding="utf-8") as f:
            json.dump(cuts, f, indent=2, ensure_ascii=False)
        print(f"💾 Análise da IA salva em {analysis_path}")
    except Exception as e:
        print(f"⚠️ Não foi possível salvar análise: {e}")

def load_ai_analysis():
    """Carrega análise da IA previamente salva"""
    try:
        analysis_path = os.path.join(TRANSCRIPTS_DIR, "ai_analysis.json")
        if os.path.exists(analysis_path):
            with open(analysis_path, "r", encoding="utf-8") as f:
                cuts = json.load(f)
            print(f"📂 Análise da IA carregada de {analysis_path}")
            return cuts
    except Exception as e:
        print(f"⚠️ Erro ao carregar análise: {e}")
    return None

def expand_cuts_to_complete_phrases(cuts, segments, min_duration=5, max_duration=15):
    """Expande os cortes para capturar frases completas com duração adequada"""
    expanded_cuts = []
    
    for cut in cuts:
        original_start = cut['start']
        original_end = cut['end']
        
        # Encontrar segmentos que se sobrepõem com o corte original
        overlapping_segments = []
        for seg in segments:
            if (seg['start'] <= original_end and seg['end'] >= original_start):
                overlapping_segments.append(seg)
        
        if not overlapping_segments:
            continue
        
        # Encontrar índices dos segmentos
        seg_indices = []
        for seg in overlapping_segments:
            for i, s in enumerate(segments):
                if s['start'] == seg['start'] and s['end'] == seg['end']:
                    seg_indices.append(i)
                    break
        
        if not seg_indices:
            continue
            
        min_idx = min(seg_indices)
        max_idx = max(seg_indices)
        
        # Expandir para trás e para frente até atingir duração mínima
        while True:
            current_start = segments[min_idx]['start']
            current_end = segments[max_idx]['end']
            current_duration = current_end - current_start
            
            if current_duration >= min_duration:
                break
                
            # Tentar expandir para trás
            if min_idx > 0 and current_duration < max_duration:
                min_idx -= 1
                continue
                
            # Tentar expandir para frente
            if max_idx < len(segments) - 1 and current_duration < max_duration:
                max_idx += 1
                continue
                
            # Se não pode expandir mais, parar
            break
        
        # Garantir que não exceda duração máxima
        final_start = segments[min_idx]['start']
        final_end = segments[max_idx]['end']
        
        if final_end - final_start > max_duration:
            # Reduzir do final
            duration_excess = (final_end - final_start) - max_duration
            target_end = final_end - duration_excess
            
            # Encontrar o segmento mais próximo do target_end
            for i in range(max_idx, min_idx - 1, -1):
                if segments[i]['end'] <= target_end:
                    max_idx = i
                    final_end = segments[i]['end']
                    break
        
        # Juntar texto de todos os segmentos incluídos
        combined_text = " ".join([
            segments[i]['text'].strip() 
            for i in range(min_idx, max_idx + 1)
        ])
        
        expanded_cuts.append({
            "start": final_start,
            "end": final_end,
            "text": combined_text,
            "reason": cut.get('reason', 'Expandido automaticamente'),
            "sentiment": analyze_sentiment(combined_text),
            "original_duration": round(original_end - original_start, 2),
            "expanded_duration": round(final_end - final_start, 2)
        })
    
    return expanded_cuts

def analyze_content_with_ai(segments):
    """Usa IA para identificar os melhores momentos do vídeo"""
    try:
        # Verificar se a API key está configurada
        api_key = os.getenv('OPENAI_API_KEY')
        if not api_key:
            print("❌ OPENAI_API_KEY não está configurada!")
            print("💡 Configure a variável de ambiente: export OPENAI_API_KEY=sua_chave_aqui")
            return []
        
        # Configurar cliente OpenAI
        client = OpenAI(api_key=api_key)
        
        # Combinar todos os segmentos em um texto
        full_text = ""
        for seg in segments:
            start = round(seg['start'], 2)
            end = round(seg['end'], 2)
            text = seg['text'].strip()
            full_text += f"[{start}-{end}] {text}\n"
        
        prompt = f"""
        Analise esta transcrição de vídeo e identifique os 3-5 MELHORES momentos para clips.
        
        Critérios: frases impactantes, momentos inspiradores, conselhos práticos, citações marcantes.
        
        IMPORTANTE: Para cada momento, indique um intervalo de tempo que capture a frase COMPLETA e contexto.
        Os clips devem ter entre 5-15 segundos para serem úteis.
        
        Retorne APENAS este JSON (sem texto adicional):
        [
          {{"start": SEGUNDOS, "end": SEGUNDOS, "reason": "MOTIVO_BREVE", "text": "TEXTO_DO_MOMENTO"}}
        ]
        
        Transcrição:
        {full_text[:4000]}...
        
        IMPORTANTE: JSON válido completo, máximo 5 momentos, cada um com 5-15 segundos.
        """
        
        print("🤖 Enviando prompt para OpenAI...")
        response = client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3
        )
        
        # Extrair JSON da resposta
        response_text = response.choices[0].message.content.strip()
        print(f"📝 Resposta da IA (primeiros 200 chars): {response_text[:200]}...")
        
        # Tentar múltiplas estratégias para extrair JSON
        cuts = None
        
        # Estratégia 1: JSON direto
        try:
            cuts = json.loads(response_text)
            print("✅ JSON extraído com sucesso (estratégia 1)")
        except:
            pass
        
        # Estratégia 2: Buscar array JSON com regex
        if cuts is None:
            json_match = re.search(r'\[(.*?)\]', response_text, re.DOTALL)
            if json_match:
                try:
                    json_str = '[' + json_match.group(1) + ']'
                    cuts = json.loads(json_str)
                    print("✅ JSON extraído com sucesso (estratégia 2)")
                except:
                    pass
        
        # Estratégia 3: Buscar entre ```json e ```
        if cuts is None:
            json_match = re.search(r'```json\s*(.*?)\s*```', response_text, re.DOTALL)
            if json_match:
                try:
                    cuts = json.loads(json_match.group(1))
                    print("✅ JSON extraído com sucesso (estratégia 3)")
                except:
                    pass
        
        # Estratégia 4: Buscar qualquer texto que comece com [ e termine com ]
        if cuts is None:
            json_match = re.search(r'(\[[\s\S]*\])', response_text)
            if json_match:
                try:
                    cuts = json.loads(json_match.group(1))
                    print("✅ JSON extraído com sucesso (estratégia 4)")
                except:
                    pass
        
        if cuts:
            # Validar estrutura do JSON
            if isinstance(cuts, list) and len(cuts) > 0:
                print("🔧 Expandindo cortes para capturar frases completas...")
                
                # Expandir cortes para frases completas
                expanded_cuts = expand_cuts_to_complete_phrases(cuts, segments)
                
                # Salvar análise para reutilização
                save_ai_analysis(expanded_cuts)
                print(f"✅ {len(expanded_cuts)} momentos identificados e expandidos pela IA")
                return expanded_cuts
            else:
                print("❌ Estrutura JSON inválida")
        
        print("❌ Erro ao extrair JSON da resposta da IA")
        print(f"📄 Resposta completa: {response_text}")
        return []
            
    except Exception as e:
        print(f"❌ Erro na análise com IA: {e}")
        print("💡 Dica: Certifique-se de que a variável OPENAI_API_KEY está configurada")
        return []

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
    print("💡 Dica: Você pode escolher segmentos consecutivos (ex: 5,6,7) para frases completas")
    
    try:
        selected = input("Segmentos escolhidos: ").strip()
        if not selected:
            return []
        
        indices = [int(x.strip()) - 1 for x in selected.split(',')]
        
        # Agrupar segmentos consecutivos
        cuts = []
        if indices:
            indices.sort()
            
            # Agrupar números consecutivos
            groups = []
            current_group = [indices[0]]
            
            for i in range(1, len(indices)):
                if indices[i] == indices[i-1] + 1:
                    current_group.append(indices[i])
                else:
                    groups.append(current_group)
                    current_group = [indices[i]]
            groups.append(current_group)
            
            # Criar cortes para cada grupo
            for group in groups:
                if group:
                    start_idx = group[0]
                    end_idx = group[-1]
                    
                    if 0 <= start_idx < len(segments) and 0 <= end_idx < len(segments):
                        start_time = segments[start_idx]['start']
                        end_time = segments[end_idx]['end']
                        
                        # Combinar texto de todos os segmentos do grupo
                        combined_text = " ".join([
                            segments[i]['text'].strip() 
                            for i in group
                        ])
                        
                        cuts.append({
                            "start": start_time,
                            "end": end_time,
                            "text": combined_text,
                            "reason": f"Selecionado manualmente (segmentos {group[0]+1}-{group[-1]+1})",
                            "sentiment": analyze_sentiment(combined_text)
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
        
        # Mostrar informações sobre expansão se disponível
        if 'original_duration' in cut and 'expanded_duration' in cut:
            original = cut['original_duration']
            expanded = cut['expanded_duration']
            print(f"   📏 Expandido de {original}s para {expanded}s")
        
        print(f"   {cut.get('sentiment', '🤔 Indefinido')}")
        print(f"   📝 \"{cut.get('text', '')[:80]}...\"")
        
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

def generate_summary_and_quotes(segments):
    """Gera um resumo do vídeo e extrai frases de impacto usando IA"""
    try:
        # Verificar se a API key está configurada
        api_key = os.getenv('OPENAI_API_KEY')
        if not api_key:
            print("❌ OPENAI_API_KEY não está configurada!")
            return False
        
        # Configurar cliente OpenAI
        client = OpenAI(api_key=api_key)
        
        # Combinar todos os segmentos em um texto
        full_text = ""
        for seg in segments:
            text = seg['text'].strip()
            full_text += f"{text} "
        
        # Prompt para resumo e frases de impacto
        prompt = f"""
        Analise esta transcrição de vídeo e faça:

        1. RESUMO GERAL (2-3 parágrafos):
        - Principais temas abordados
        - Mensagem central do vídeo
        - Pontos mais importantes

        2. FRASES DE IMPACTO (5-10 frases):
        - Citações marcantes
        - Conselhos práticos
        - Momentos inspiradores
        - Insights importantes

        Formato de resposta:
        ## RESUMO GERAL
        [Seu resumo aqui]

        ## FRASES DE IMPACTO
        • "Frase 1"
        • "Frase 2"
        • "Frase 3"
        [etc...]

        Transcrição:
        {full_text[:6000]}...
        """
        
        print("🤖 Gerando resumo e frases de impacto com IA...")
        response = client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3,
            max_tokens=1500
        )
        
        # Extrair conteúdo da resposta
        content = response.choices[0].message.content.strip()
        
        # Salvar em arquivo
        summary_path = os.path.join(TRANSCRIPTS_DIR, "resumo_e_frases.txt")
        
        with open(summary_path, "w", encoding="utf-8") as f:
            f.write("📄 RESUMO E FRASES DE IMPACTO DO VÍDEO\n")
            f.write("=" * 50 + "\n\n")
            f.write(content)
            f.write("\n\n" + "=" * 50 + "\n")
            f.write("📝 Gerado automaticamente pelo Video Cutter AI\n")
            f.write(f"📅 Data: {datetime.now().strftime('%d/%m/%Y às %H:%M')}\n")
        
        print(f"✅ Resumo e frases salvas em: {summary_path}")
        print("📖 Conteúdo gerado:")
        print("-" * 50)
        print(content[:500] + "..." if len(content) > 500 else content)
        print("-" * 50)
        
        return True
        
    except Exception as e:
        print(f"❌ Erro ao gerar resumo: {e}")
        return False

def generate_summary_only():
    """Gera apenas resumo e frases de impacto sem fazer cortes"""
    print("\n📖 Gerando resumo e frases de impacto...")
    
    segments = load_existing_transcription()
    if not segments:
        print("❌ Não foi possível carregar a transcrição existente.")
        return
    
    print(f"✅ Transcrição carregada! {len(segments)} segmentos encontrados.")
    
    success = generate_summary_and_quotes(segments)
    if success:
        print("\n🎉 Resumo e frases de impacto gerados com sucesso!")
        print("📁 Arquivo salvo na pasta 'transcripts/resumo_e_frases.txt'")
    else:
        print("❌ Não foi possível gerar o resumo.")

def main():
    """Função principal do programa"""
    print("🎬 VIDEO CUTTER AI - Versão Melhorada")
    print("=" * 50)
    print("✨ Agora com cortes inteligentes para frases completas!")
    
    # Verificar arquivos existentes
    existing_files = check_existing_files()
    existing_analysis = load_ai_analysis() if existing_files['transcript'] else None
    
    # Menu principal
    print("\n📋 Escolha uma opção:")
    print("1. Processar novo vídeo do YouTube")
    
    if existing_files['transcript']:
        print("2. Reanalisar vídeo já processado (usar transcrição existente)")
    
    if existing_files['video'] and existing_files['transcript']:
        print("3. Fazer novos cortes do vídeo já processado")
    
    if existing_analysis and existing_files['video']:
        print("4. Usar análise da IA já salva e fazer cortes")
    
    if existing_files['transcript']:
        print("5. Gerar resumo e frases de impacto (apenas texto)")
    
    print("0. Sair")
    
    while True:
        choice = input("\n🎯 Digite sua escolha: ").strip()
        
        if choice == "0":
            print("👋 Até logo!")
            return
        
        elif choice == "1":
            process_new_video()
            break
            
        elif choice == "2" and existing_files['transcript']:
            reanalyze_existing_content()
            break
            
        elif choice == "3" and existing_files['video'] and existing_files['transcript']:
            make_new_cuts_from_existing()
            break
            
        elif choice == "4" and existing_analysis and existing_files['video']:
            use_saved_ai_analysis(existing_analysis, existing_files['video'])
            break
            
        elif choice == "5" and existing_files['transcript']:
            generate_summary_only()
            break
            
        else:
            print("❌ Opção inválida. Tente novamente.")

def process_new_video():
    """Processa um novo vídeo do YouTube"""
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
        
        # Continuar com análise
        analyze_and_cut(segments, video_path)
        
    except KeyboardInterrupt:
        print("\n\n⏹️ Programa interrompido pelo usuário.")
    except Exception as e:
        print(f"\n❌ Erro inesperado: {e}")

def reanalyze_existing_content():
    """Reanalisar conteúdo já processado"""
    print("\n🔄 Carregando transcrição existente...")
    
    segments = load_existing_transcription()
    if not segments:
        print("❌ Não foi possível carregar a transcrição existente.")
        return
    
    print(f"✅ Transcrição carregada! {len(segments)} segmentos encontrados.")
    
    # Verificar se tem vídeo para cortar
    existing_files = check_existing_files()
    if not existing_files['video']:
        print("⚠️ Vídeo não encontrado. Apenas análise será realizada.")
        analyze_and_cut(segments, None)
    else:
        analyze_and_cut(segments, existing_files['video'])

def make_new_cuts_from_existing():
    """Fazer novos cortes do vídeo já processado"""
    print("\n✂️ Carregando arquivos existentes...")
    
    segments = load_existing_transcription()
    existing_files = check_existing_files()
    
    if not segments:
        print("❌ Não foi possível carregar a transcrição existente.")
        return
    
    if not existing_files['video']:
        print("❌ Vídeo não encontrado.")
        return
    
    print(f"✅ Arquivos carregados! {len(segments)} segmentos encontrados.")
    
    # Pular para seleção de cortes
    cuts = select_manual_cuts(segments)
    
    if cuts:
        cut_video(existing_files['video'], cuts)
    else:
        print("❌ Nenhum corte foi selecionado. Programa finalizado.")

def use_saved_ai_analysis(cuts, video_path):
    """Usar análise da IA já salva"""
    print(f"\n📂 Usando análise da IA previamente salva ({len(cuts)} cortes encontrados)")
    
    print(f"\n🎯 Momentos identificados pela IA:")
    for i, cut in enumerate(cuts, 1):
        duration = round(cut['end'] - cut['start'], 2)
        print(f"{i}. [{cut['start']:.1f}s - {cut['end']:.1f}s] ({duration}s)")
        print(f"   💡 {cut['reason']}")
        print(f"   {cut.get('sentiment', '🤔 Indefinido')}")
        print(f"   📝 \"{cut['text'][:80]}...\"")
        print()
    
    confirm = input("Confirma esses cortes? (s/n): ").lower()
    if confirm == 's':
        cut_video(video_path, cuts)
    else:
        print("❌ Cortes cancelados.")

def analyze_and_cut(segments, video_path):
    """Função que faz a análise e corte dos segmentos"""
    # Verificar se existe análise salva
    existing_analysis = load_ai_analysis()
    
    # Escolha do modo de corte
    print("\n🤖 Escolha o modo de corte:")
    print("1. Automático com IA (recomendado) - ✨ Agora com frases completas!")
    print("2. Manual (você escolhe) - ✨ Suporte a segmentos consecutivos!")
    
    if existing_analysis:
        print("3. Usar análise da IA já salva")
    
    while True:
        choice = input(f"\nDigite 1, 2{' ou 3' if existing_analysis else ''}: ").strip()
        
        if choice == "1":
            print("\n🤖 Analisando conteúdo com IA...")
            cuts = analyze_content_with_ai(segments)
            
            if cuts:
                print(f"\n🎯 IA identificou {len(cuts)} momentos interessantes:")
                for i, cut in enumerate(cuts, 1):
                    duration = round(cut['end'] - cut['start'], 2)
                    print(f"{i}. [{cut['start']:.1f}s - {cut['end']:.1f}s] ({duration}s)")
                    print(f"   💡 {cut['reason']}")
                    
                    # Mostrar informações sobre expansão
                    if 'original_duration' in cut and 'expanded_duration' in cut:
                        original = cut['original_duration']
                        expanded = cut['expanded_duration']
                        print(f"   📏 Expandido de {original}s para {expanded}s")
                    
                    print(f"   {cut.get('sentiment', '🤔 Indefinido')}")
                    print(f"   📝 \"{cut['text'][:80]}...\"")
                    print()
                
                confirm = input("Confirma esses cortes? (s/n): ").lower()
                if confirm != 's':
                    cuts = select_manual_cuts(segments)
                
                # Perguntar se quer gerar resumo
                summary_choice = input("\n📖 Gerar resumo e frases de impacto? (s/n): ").lower()
                if summary_choice == 's':
                    generate_summary_and_quotes(segments)
            else:
                print("⚠️ IA não conseguiu analisar. Usando modo manual...")
                cuts = select_manual_cuts(segments)
            break
            
        elif choice == "2":
            cuts = select_manual_cuts(segments)
            break
            
        elif choice == "3" and existing_analysis:
            print(f"\n📂 Usando análise da IA previamente salva ({len(existing_analysis)} cortes)")
            cuts = existing_analysis
            
            print(f"\n🎯 Momentos identificados pela IA:")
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
            break
            
        else:
            print("❌ Opção inválida. Tente novamente.")
    
    # Realizar os cortes (se tiver vídeo)
    if cuts and video_path:
        cut_video(video_path, cuts)
    elif cuts and not video_path:
        print("⚠️ Cortes selecionados, mas vídeo não disponível.")
        print("📋 Cortes selecionados:")
        for i, cut in enumerate(cuts, 1):
            duration = round(cut['end'] - cut['start'], 2)
            print(f"{i}. [{cut['start']:.1f}s - {cut['end']:.1f}s] ({duration}s)")
            print(f"   {cut.get('sentiment', '🤔 Indefinido')}")
            print(f"   📝 \"{cut['text'][:60]}...\"")
    elif not cuts:
        print("❌ Nenhum corte foi selecionado. Programa finalizado.")

if __name__ == "__main__":
    main()
