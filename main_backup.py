import os
import whisper
import subprocess
import re
import json
from yt_dlp import YoutubeDL
from openai import OpenAI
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
            return "� Negativo"
        elif positive_count > negative_count or polarity > 0.1:
            return "� Positivo"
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
        
        # Expandir para incluir segmentos adjacentes até atingir duração mínima
        extended_segments = overlapping_segments.copy()
        
        # Encontrar índices dos segmentos
        seg_indices = []
        for seg in extended_segments:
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

def smart_cut_grouping(segments, min_duration=5, max_duration=15):
    """Agrupa segmentos em cortes inteligentes baseados em pausas e contexto"""
    cuts = []
    current_group = []
    last_end = 0
    
    for i, segment in enumerate(segments):
        # Detectar pausa significativa (mais de 1 segundo)
        pause_duration = segment['start'] - last_end if last_end > 0 else 0
        is_significant_pause = pause_duration > 1.0
        
        # Calcular duração atual do grupo
        if current_group:
            group_start = current_group[0]['start']
            group_end = segment['end']
            group_duration = group_end - group_start
        else:
            group_duration = 0
        
        # Decidir se deve iniciar novo grupo
        should_start_new = (
            is_significant_pause and 
            current_group and 
            group_duration >= min_duration
        ) or group_duration > max_duration
        
        if should_start_new and current_group:
            # Finalizar grupo atual
            group_start = current_group[0]['start']
            group_end = current_group[-1]['end']
            group_text = " ".join([seg['text'].strip() for seg in current_group])
            
            cuts.append({
                "start": group_start,
                "end": group_end,
                "text": group_text,
                "reason": "Agrupamento inteligente",
                "sentiment": analyze_sentiment(group_text),
                "duration": round(group_end - group_start, 2),
                "segment_count": len(current_group)
            })
            
            current_group = []
        
        current_group.append(segment)
        last_end = segment['end']
    
    # Adicionar último grupo se existir
    if current_group:
        group_start = current_group[0]['start']
        group_end = current_group[-1]['end']
        group_text = " ".join([seg['text'].strip() for seg in current_group])
        
        if group_end - group_start >= min_duration:
            cuts.append({
                "start": group_start,
                "end": group_end,
                "text": group_text,
                "reason": "Agrupamento inteligente (final)",
                "sentiment": analyze_sentiment(group_text),
                "duration": round(group_end - group_start, 2),
                "segment_count": len(current_group)
            })
    
    return cuts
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
        
        Retorne APENAS este JSON (sem texto adicional):
        [
          {{"start": SEGUNDOS, "end": SEGUNDOS, "reason": "MOTIVO_BREVE", "text": "TEXTO_DO_MOMENTO"}}
        ]
        
        Transcrição:
        {full_text[:3000]}...
        
        IMPORTANTE: JSON válido completo, máximo 5 momentos.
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
                # Adicionar análise de sentimento aos cortes da IA
                for cut in cuts:
                    if isinstance(cut, dict) and 'text' in cut:
                        cut['sentiment'] = analyze_sentiment(cut.get('text', ''))
                
                # Salvar análise para reutilização
                save_ai_analysis(cuts)
                print(f"✅ {len(cuts)} momentos identificados pela IA")
                return cuts
            else:
                print("❌ Estrutura JSON inválida")
        
        print("❌ Erro ao extrair JSON da resposta da IA")
        print(f"📄 Resposta completa: {response_text}")
        return []
            
    except Exception as e:
        print(f"❌ Erro na análise com IA: {e}")
        print("💡 Dica: Certifique-se de que a variável OPENAI_API_KEY está configurada")
        return []
    """Usa IA para identificar os melhores momentos do vídeo"""
    try:
        # Configurar cliente OpenAI (você precisará definir sua API key)
        client = OpenAI(api_key=os.getenv('OPENAI_API_KEY'))
        
        # Combinar todos os segmentos em um texto
        full_text = ""
        for seg in segments:
            start = round(seg['start'], 2)
            end = round(seg['end'], 2)
            text = seg['text'].strip()
            full_text += f"[{start}-{end}] {text}\n"
        
        prompt = f"""
        Analise o seguinte texto transcrito de um vídeo do YouTube e identifique os 5-8 melhores momentos para criar clips curtos.
        
        Procure por:
        - Frases de impacto ou citações marcantes
        - Momentos engraçados ou surpreendentes
        - Conselhos práticos ou insights valiosos
        - Momentos emocionais ou inspiradores
        - Conclusões importantes
        
        Para cada momento identificado, retorne APENAS um JSON válido no formato:
        [
            {{
                "start": tempo_inicio_em_segundos,
                "end": tempo_fim_em_segundos,
                "reason": "breve_explicacao_do_porque_esse_momento_e_interessante",
                "text": "texto_do_segmento"
            }}
        ]
        
        Texto do vídeo:
        {full_text}
        
        IMPORTANTE: Retorne APENAS o JSON, sem explicações adicionais.
        """
        
        response = client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3
        )
        
        # Extrair JSON da resposta
        response_text = response.choices[0].message.content
        json_match = re.search(r'\[(.*?)\]', response_text, re.DOTALL)
        
        if json_match:
            json_str = '[' + json_match.group(1) + ']'
            cuts = json.loads(json_str)
            
            # Adicionar análise de sentimento aos cortes da IA
            for cut in cuts:
                cut['sentiment'] = analyze_sentiment(cut.get('text', ''))
            
            # Salvar análise para reutilização
            save_ai_analysis(cuts)
            
            return cuts
        else:
            print("❌ Erro ao extrair JSON da resposta da IA")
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
    """Função principal do programa"""
    print("🎬 VIDEO CUTTER AI")
    print("=" * 50)
    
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
    """Função que faz a análise e corte dos segmentos"""
    # Escolha do modo de corte
    print("\n🤖 Escolha o modo de corte:")
    print("1. Automático com IA (recomendado)")
    print("2. Manual (você escolhe)")
    
    while True:
        choice = input("\nDigite 1 ou 2: ").strip()
        
        if choice == "1":
            print("\n🤖 Analisando conteúdo com IA...")
            cuts = analyze_content_with_ai(segments)
            
            if cuts:
                print(f"\n🎯 IA identificou {len(cuts)} momentos interessantes:")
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
                print("⚠️ IA não conseguiu analisar. Usando modo manual...")
                cuts = select_manual_cuts(segments)
            break
            
        elif choice == "2":
            cuts = select_manual_cuts(segments)
            break
        else:
            print("❌ Opção inválida. Digite 1 ou 2.")
    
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

def analyze_and_cut(segments, video_path):
    """Função que faz a análise e corte dos segmentos"""
    # Verificar se existe análise salva
    existing_analysis = load_ai_analysis()
    
    # Escolha do modo de corte
    print("\n🤖 Escolha o modo de corte:")
    print("1. Automático com IA (recomendado)")
    print("2. Manual (você escolhe)")
    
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
                    print(f"   {cut.get('sentiment', '🤔 Indefinido')}")
                    print(f"   📝 \"{cut['text'][:80]}...\"")
                    print()
                
                confirm = input("Confirma esses cortes? (s/n): ").lower()
                if confirm != 's':
                    cuts = select_manual_cuts(segments)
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