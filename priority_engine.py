import io
import re
import json
import os
import requests
from pypdf import PdfReader

# Default subjects list to help categorize if parser gets lost
COMMON_SUBJECTS = [
    "PORTUGUES", "PORTUGUÊS", "MATEMATICA", "MATEMÁTICA", "RACIOCINIO LOGICO", "RACIOCÍNIO LÓGICO",
    "INFORMATICA", "INFORMÁTICA", "DIREITO", "CONHECIMENTOS BANCARIOS", "CONHECIMENTOS BANCÁRIOS",
    "ADMINISTRACAO", "ADMINISTRAÇÃO", "FINANCAS", "FINANÇAS", "INGLES", "INGLÊS", "HISTORIA", "HISTÓRIA",
    "GEOGRAFIA", "QUIMICA", "QUÍMICA", "FISICA", "FÍSICA", "BIOLOGIA"
]

def extract_text_from_pdf(pdf_bytes: bytes) -> str:
    """Extrai texto bruto de um arquivo PDF recebido como bytes."""
    try:
        reader = PdfReader(io.BytesIO(pdf_bytes))
        text = ""
        for page in reader.pages:
            page_text = page.extract_text()
            if page_text:
                text += page_text + "\n"
        return text
    except Exception as e:
        print(f"Erro ao ler PDF: {e}")
        return ""

def parse_syllabus_local(text: str, target_subjects: list = None) -> list:
    """
    Parser local heurístico linha por linha para separar matérias e tópicos.
    Identifica cabeçalhos de matérias e divide os assuntos de forma limpa.
    """
    lines = [line.strip() for line in text.split("\n") if line.strip()]
    parsed_topics = []
    
    # Normaliza a lista de matérias-alvo
    subjects_to_use = []
    if target_subjects:
        subjects_to_use = [s.strip().upper() for s in target_subjects if s.strip()]
    else:
        subjects_to_use = COMMON_SUBJECTS
        
    current_subject = "Geral"
    subject_blocks = {}  # dict of subject -> list of lines
    
    for line in lines:
        clean = line.upper()
        found_subject = None
        
        # 1. Tenta identificar se a linha começa com o assunto (mesmo que haja tópicos na mesma linha)
        for subj in subjects_to_use:
            # Padrão: início da linha (permitindo números/letras/romanos opcionais) seguido pelo assunto inteiro
            pattern = r"^(?:\b\d+(?:\.\d+)*[\.\-\)]\s*|\b[IVXLCDM]+[\.\-\)]\s*|\-\s*)?" + re.escape(subj) + r"\b"
            if re.search(pattern, clean):
                found_subject = subj.title()
                break
                
        # 2. Se a linha for curta (título), tenta busca parcial geral
        if not found_subject and len(clean) < 50:
            for subj in subjects_to_use:
                if re.search(r"\b" + re.escape(subj) + r"\b", clean):
                    found_subject = subj.title()
                    break
                    
        if found_subject:
            current_subject = found_subject
            if current_subject not in subject_blocks:
                subject_blocks[current_subject] = []
                
            # Remove o nome da matéria do início da linha para limpar o primeiro assunto
            pattern_remove = r"^(?:\d+(?:\.\d+)*[\.\-\)]\s*|[IVXLCDM]+[\.\-\)]\s*|\-\s*)?" + re.escape(current_subject.upper()) + r"(?::|\b\s*\-\s*|\b)?"
            line_cleaned = re.sub(pattern_remove, "", line, flags=re.IGNORECASE).strip()
            if line_cleaned:
                subject_blocks[current_subject].append(line_cleaned)
        else:
            if current_subject not in subject_blocks:
                subject_blocks[current_subject] = []
            subject_blocks[current_subject].append(line)
            
    # Processa cada bloco de assunto acumulado
    for category, block_lines in subject_blocks.items():
        if not block_lines:
            continue
            
        # 1. Agrupamento Inteligente de Linhas (Smart Line Joiner)
        joined_lines = []
        for line in block_lines:
            line_str = line.strip()
            if not line_str:
                continue
            
            if not joined_lines:
                joined_lines.append(line_str)
                continue
                
            last_line = joined_lines[-1]
            starts_with_lowercase = line_str[0].islower()
            ends_with_separator = last_line.endswith(",") or last_line.endswith("-") or last_line.endswith(";")
            
            starts_with_connective = re.match(r"^(?:e|ou|de|da|do|com|para|em|sob)\b", line_str) is not None
            
            # Evita a quebra de linha em ordinal indicators (º, ª) de artigos ou numerais
            starts_with_ordinal = line_str.startswith("º") or line_str.startswith("ª")
            ends_with_ordinal = re.search(r"\b\d+[\u00ba\u00aa]\.?\s*$", last_line) is not None or last_line.endswith("º") or last_line.endswith("ª")
            
            if starts_with_lowercase or starts_with_connective or ends_with_separator or starts_with_ordinal or ends_with_ordinal:
                if last_line.endswith("-"):
                    joined_lines[-1] = last_line[:-1] + line_str
                else:
                    joined_lines[-1] = last_line + " " + line_str
            else:
                joined_lines.append(line_str)
                
        # 2. Processa cada linha unida como um grupo de tópicos
        for paragraph in joined_lines:
            splits = re.split(r"\b\d{1,2}(?:\.\d{1,2})*[\.\-\)]\s+|\b[IVXLCDM]{1,4}[\.\-\)]\s+", paragraph)
            
            line_topics = []
            for s in splits:
                s_clean = s.strip()
                s_clean = re.sub(r"[\.,;\s]+$", "", s_clean)
                if len(s_clean) > 4 and not s_clean.isupper():
                    line_topics.append(s_clean)
                    
            if len(line_topics) <= 1:
                raw_splits = paragraph.split(";")
                line_topics = [t.strip() for t in raw_splits if len(t.strip()) > 5]
                
            if not line_topics and len(paragraph.strip()) > 10:
                line_topics.append(paragraph.strip())
                
            for t in line_topics:
                t_final = re.sub(r"[\.,;\s]+$", "", t).strip()
                if len(t_final) > 4:
                    if len(t_final) > 120:
                        t_final = t_final[:117] + "..."
                    parsed_topics.append({
                        "category": category,
                        "name": t_final
                    })
            
    # Fallback final
    if not parsed_topics:
        parsed_topics.append({
            "category": "Geral",
            "name": "Estudar conteúdo programático básico"
        })
        
    return parsed_topics

def parse_syllabus_gemini(text: str, api_key: str, target_subjects: list = None) -> list:
    """Analisa o texto do edital usando a API do Gemini para gerar JSON estruturado."""
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={api_key}"
    
    # Adiciona a restrição de matérias no prompt, se aplicável
    subjects_instruction = ""
    if target_subjects:
        subjects_list_str = ", ".join(target_subjects)
        subjects_instruction = (
            f"\n\nIMPORTANTE: Classifique todos os assuntos extraídos estritamente em uma das seguintes matérias fornecidas: [{subjects_list_str}]. "
            "Se um assunto não se encaixar perfeitamente em nenhuma delas, tente associá-lo à matéria mais próxima da lista ou ignore-o se for completamente fora do assunto. "
            "Não invente ou adicione matérias fora desta lista."
        )
    
    prompt = (
        "Você é um especialista em concursos públicos. Analise o texto programático do edital fornecido e extraia as disciplinas/matérias "
        "e seus respectivos assuntos (tópicos específicos de estudo). Descarte quaisquer conteúdos puramente burocráticos (como datas, "
        "regras de inscrição, bibliografias recomendadas, etc.) e foque APENAS nos assuntos/tópicos que serão cobrados nas provas."
        f"{subjects_instruction}\n\n"
        "Retorne APENAS um objeto JSON contendo uma lista de tópicos sob a chave 'topics'. "
        "Cada item na lista deve conter exatamente:\n"
        "- 'category': O nome da matéria principal (ex: Língua Portuguesa, Direito Constitucional, Raciocínio Lógico).\n"
        "- 'name': O assunto específico a ser estudado (ex: Concordância Verbal, Princípios Fundamentais, Lógica de Argumentação).\n\n"
        f"Texto do Edital:\n{text[:25000]}" # Limita o contexto para evitar estourar tokens
    )
    
    headers = {"Content-Type": "application/json"}
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "responseMimeType": "application/json",
            "responseSchema": {
                "type": "OBJECT",
                "properties": {
                    "topics": {
                        "type": "ARRAY",
                        "items": {
                            "type": "OBJECT",
                            "properties": {
                                "category": {"type": "STRING"},
                                "name": {"type": "STRING"}
                            },
                            "required": ["category", "name"]
                        }
                    }
                },
                "required": ["topics"]
            }
        }
    }
    
    try:
        response = requests.post(url, headers=headers, json=payload, timeout=30)
        if response.status_code == 200:
            result = response.json()
            text_response = result["candidates"][0]["content"]["parts"][0]["text"]
            data = json.loads(text_response)
            return data.get("topics", [])
        else:
            print(f"Erro na API do Gemini: Status {response.status_code} - {response.text}")
            return parse_syllabus_local(text, target_subjects)
    except Exception as e:
        print(f"Erro ao usar Gemini para parsear edital: {e}")
        return parse_syllabus_local(text, target_subjects)

def match_past_exams_stats(topics: list, stats_text: str) -> list:
    """
    Recebe uma lista de tópicos e um texto contendo estatísticas de provas anteriores,
    como 'Ortografia: 15%' ou 'Matemática - Álgebra: 10 questões'.
    Tenta mapear as estatísticas aos tópicos existentes, atribuindo pesos (frequências).
    Retorna os tópicos atualizados com o peso (0.0 a 1.0).
    """
    # Limpa linhas do texto de estatísticas
    lines = [line.strip() for line in stats_text.split("\n") if line.strip()]
    
    # Extrai o nome do tópico e o valor numérico (peso ou quantidade)
    parsed_stats = []
    for line in lines:
        # Procura números na linha (percentual ou inteiros)
        # Ex: "Regência Verbal: 12%" ou "Álgebra - 8 questões" ou "Juros 15"
        numbers = re.findall(r"(\d+(?:[\.,]\d+)?)\s*%", line)
        is_percentage = True
        
        if not numbers:
            numbers = re.findall(r"\b(\d+)\b", line)
            is_percentage = False
            
        if numbers:
            val = float(numbers[0].replace(",", "."))
            # Remove o número e termos como %, questões, etc. da linha para obter o nome do assunto
            subject_part = re.sub(r"\b\d+(?:[\.,]\d+)?\s*%?", "", line)
            subject_part = re.sub(r"\b(questões|questoes|pontos|recorrência|incidência)\b", "", subject_part, flags=re.IGNORECASE)
            subject_part = re.sub(r"[:\-–\(\)]", "", subject_part).strip()
            if len(subject_part) > 2:
                parsed_stats.append({
                    "raw_text": subject_part.lower(),
                    "value": val,
                    "is_percentage": is_percentage
                })

    # Se não temos estatísticas válidas, retorna peso padrão uniforme (ex: 0.1)
    if not parsed_stats:
        for t in topics:
            t["frequency_weight"] = 0.1
        return topics

    # Normalizar valores para pesos relativos (0.0 a 1.0)
    # Se houver porcentagens, dividimos por 100. Se forem contagens, dividimos pelo máximo
    max_val = max([item["value"] for item in parsed_stats]) if parsed_stats else 1.0
    
    for item in parsed_stats:
        if item["is_percentage"]:
            item["weight"] = item["value"] / 100.0
        else:
            item["weight"] = item["value"] / max_val if max_val > 0 else 0.1

    # Tenta associar cada estatística ao tópico mais próximo
    for t in topics:
        topic_name_lower = t["name"].lower()
        topic_cat_lower = t["category"].lower()
        
        best_match_weight = 0.0
        matched = False
        
        for stat in parsed_stats:
            stat_name = stat["raw_text"]
            
            # 1. Correspondência exata ou substring forte
            if stat_name in topic_name_lower or topic_name_lower in stat_name:
                best_match_weight = max(best_match_weight, stat["weight"])
                matched = True
            else:
                # 2. Correspondência por palavras comuns (ex: "Regência Verbal" e "Regência Nominal" combinando com "Regência")
                stat_words = set(w for w in stat_name.split() if len(w) > 3)
                topic_words = set(w for w in topic_name_lower.split() if len(w) > 3)
                intersection = stat_words.intersection(topic_words)
                if intersection:
                    # Dá um peso proporcional à quantidade de palavras coincidentes
                    factor = len(intersection) / len(stat_words)
                    best_match_weight = max(best_match_weight, stat["weight"] * factor)
                    matched = True
                    
        # Se encontrou associação, define o peso. Senão, define um peso padrão baixo (ex: 0.02)
        t["frequency_weight"] = best_match_weight if matched else 0.02

    # Se todos os tópicos ficaram com peso mínimo, dá um pequeno peso proporcional à sua categoria
    return topics

def calculate_priority(frequency_weight: float, accuracy_rate: float) -> float:
    """
    Fórmula de prioridade do FocoEdital:
    Prioridade = Peso de Incidência * (1 - Taxa de Acertos)
    Valores retornados variam de 0.0 (Prioridade Mínima) a 1.0 (Prioridade Máxima)
    """
    # Limita acurácia entre 0 e 1
    acc = max(0.0, min(1.0, accuracy_rate))
    # Limita peso de incidência entre 0 e 1
    weight = max(0.0, min(1.0, frequency_weight))
    
    priority = weight * (1.0 - acc)
    return round(priority, 4)

def generate_daily_schedule(topics: list, daily_hours: float) -> list:
    """
    Distribui os tópicos/assuntos sequencialmente em dias de estudo (Dia 1, Dia 2...),
    respeitando a quantidade de horas diárias do usuário (daily_hours) e priorizando
    assuntos de maior prioridade.
    """
    # Ordena os tópicos por prioridade decrescente (do maior para o menor)
    sorted_topics = sorted(topics, key=lambda t: t.priority_score, reverse=True)
    
    current_day = 1
    current_day_hours = 0.0
    
    for topic in sorted_topics:
        # Se as horas estimadas não estiverem setadas ou forem 0, calcula com base na prioridade
        if not topic.estimated_hours or topic.estimated_hours == 0:
            if topic.priority_score >= 0.08:
                topic.estimated_hours = 3.0
            elif topic.priority_score >= 0.03:
                topic.estimated_hours = 2.0
            else:
                topic.estimated_hours = 1.0
                
        # Algoritmo ganancioso de bin packing:
        if current_day_hours == 0:
            # Primeiro item do dia sempre entra
            topic.scheduled_day = current_day
            current_day_hours = topic.estimated_hours
        elif current_day_hours + topic.estimated_hours > daily_hours:
            # Excedeu o limite diário, joga para o próximo dia
            current_day += 1
            topic.scheduled_day = current_day
            current_day_hours = topic.estimated_hours
        else:
            # Cabe no dia corrente
            topic.scheduled_day = current_day
            current_day_hours += topic.estimated_hours
            
    return sorted_topics

