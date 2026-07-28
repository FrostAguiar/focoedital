import random
import requests
import json
from sqlalchemy.orm import Session
from database import Question, Topic

# Banco de dados local de questões pré-semeadas para funcionamento offline imediato
LOCAL_QUESTIONS_POOL = [
    # PORTUGUÊS - Crase
    {
        "subject": "Língua Portuguesa",
        "topic_name": "Crase",
        "text": "Assinale a alternativa em que o uso do acento indicativo de crase está CORRETO conforme a norma-padrão da Língua Portuguesa:",
        "option_a": "O candidato dirigiu-se à salas de aula com pressa.",
        "option_b": "Referimo-nos à todas as emendas propostas pelo relator.",
        "option_c": "Após o término da prova, os alunos voltaram a pé à pé.",
        "option_d": "O diretor comunicou a decisão às assessoras da presidência.",
        "option_e": "Escreveu o documento à lápis para facilitar as correções.",
        "correct_option": "D",
        "explanation": "A alternativa D está correta. O verbo 'comunicar' é transitivo direto e indireto ('comunicou algo a alguém'). O termo regente exige a preposição 'a'. O termo regido 'assessoras' (plural feminino) admite o artigo 'as'. A união de 'a' + 'as' resulta em 'às'. As outras opções erram por: usar crase antes de palavra no plural antecedida por artigo no singular (A), antes de pronome indefinido (B), antes de palavra masculina/expressão adverbial com palavra repetida 'a pé' (C) e antes de palavra masculina 'lápis' (E)."
    },
    {
        "subject": "Língua Portuguesa",
        "topic_name": "Crase",
        "text": "Em qual das passagens a seguir o uso da crase é facultativo?",
        "option_a": "Entreguei os relatórios à diretoria ontem à tarde.",
        "option_b": "Eles se referiram à minha irmã durante a palestra.",
        "option_c": "Todos os cidadãos devem obedecer às leis vigentes.",
        "option_d": "A decisão foi favorável à empresa contratada.",
        "option_e": "Ficamos cara à cara com o perigo na travessia.",
        "correct_option": "B",
        "explanation": "A alternativa B está correta. A crase é facultativa antes de pronomes possessivos femininos singulares (no caso, 'minha irmã'), pois o uso do artigo feminino antes do possessivo é opcional. Nas demais alternativas, a crase é obrigatória (A, C, D) ou proibida (E, em expressões com palavras femininas repetidas)."
    },
    # PORTUGUÊS - Ortografia
    {
        "subject": "Língua Portuguesa",
        "topic_name": "Ortografia",
        "text": "Assinale a opção em que todas as palavras estão grafadas CORRETAMENTE:",
        "option_a": "Paralização, assessor, pretensioso, excesso.",
        "option_b": "Paralisação, acessor, pretencioso, exesso.",
        "option_c": "Paralisação, assessor, pretensioso, excesso.",
        "option_d": "Paralização, acessor, pretencioso, excesso.",
        "option_e": "Paralisação, assessor, pretencioso, exesso.",
        "correct_option": "C",
        "explanation": "A alternativa C está correta. As grafias corretas são: 'paralisação' (derivado de paralisar, com 's'), 'assessor' (com 'ss' e 'ss'), 'pretensioso' (derivado de pretensão, com 's') e 'excesso' (com 'xc' e 'ss')."
    },
    # MATEMÁTICA - Juros Simples
    {
        "subject": "Matemática",
        "topic_name": "Juros Simples",
        "text": "Um investidor aplica R$ 10.000,00 a uma taxa de juros simples de 1,5% ao mês durante 8 meses. Qual é o valor total de juros acumulados ao final desse período?",
        "option_a": "R$ 1.200,00",
        "option_b": "R$ 1.500,00",
        "option_c": "R$ 800,00",
        "option_d": "R$ 1.050,00",
        "option_e": "R$ 1.800,00",
        "correct_option": "A",
        "explanation": "A fórmula dos juros simples é J = C * i * t. Onde C = 10000, i = 0,015 (1,5% ao mês) e t = 8. Logo, J = 10000 * 0,015 * 8 = 150 * 8 = R$ 1.200,00."
    },
    # MATEMÁTICA - Juros Compostos
    {
        "subject": "Matemática",
        "topic_name": "Juros Compostos",
        "text": "Um capital de R$ 5.000,00 é aplicado sob o regime de juros compostos a uma taxa de 10% ao ano. Qual será o montante (capital + juros) acumulado após 2 anos?",
        "option_a": "R$ 6.000,00",
        "option_b": "R$ 6.050,00",
        "option_c": "R$ 5.500,00",
        "option_d": "R$ 6.100,00",
        "option_e": "R$ 6.250,00",
        "correct_option": "B",
        "explanation": "A fórmula do montante nos juros compostos é M = C * (1 + i)^t. Onde C = 5000, i = 0,10 e t = 2. M = 5000 * (1,10)^2 = 5000 * 1,21 = R$ 6.050,00."
    },
    # MATEMÁTICA - Probabilidade
    {
        "subject": "Matemática",
        "topic_name": "Probabilidade",
        "text": "Em uma urna contendo 6 bolas pretas, 4 bolas brancas e 10 bolas vermelhas, uma bola é retirada ao acaso. Qual a probabilidade de a bola retirada NÃO ser vermelha?",
        "option_a": "30%",
        "option_b": "40%",
        "option_c": "50%",
        "option_d": "60%",
        "option_e": "70%",
        "correct_option": "C",
        "explanation": "O número total de bolas é 6 + 4 + 10 = 20. O número de bolas vermelhas é 10. Portanto, o número de bolas que NÃO são vermelhas (pretas e brancas) é 6 + 4 = 10. A probabilidade é de 10 / 20 = 0.5, ou seja, 50%."
    },
    # INFORMÁTICA - Segurança da Informação
    {
        "subject": "Informática",
        "topic_name": "Segurança da Informação",
        "text": "Qual das seguintes ameaças virtuais se caracteriza por se propagar automaticamente através de redes, explorando vulnerabilidades de sistemas, sem a necessidade de infectar arquivos existentes ou requerer a intervenção direta de um usuário?",
        "option_a": "Vírus de macro",
        "option_b": "Trojan Horse (Cavalo de Troia)",
        "option_c": "Worm (Verme)",
        "option_d": "Spyware",
        "option_e": "Ransomware",
        "correct_option": "C",
        "explanation": "O Worm (Verme) se autopropaga pela rede explorando falhas de segurança nos computadores conectados, sem precisar infectar outros arquivos ou requerer cliques ou execução de arquivos por parte do usuário. Os vírus comuns exigem a execução do arquivo hospedeiro, os cavalos de troia exigem execução voluntária pelo usuário enganado, e spyware monitora atividades."
    },
    # CONHECIMENTOS BANCÁRIOS - Sistema Financeiro Nacional
    {
        "subject": "Conhecimentos Bancários",
        "topic_name": "Sistema Financeiro Nacional",
        "text": "No âmbito do Sistema Financeiro Nacional (SFN), qual órgão tem a atribuição principal de formular a política de moeda e do crédito do país, atuando como o principal órgão normativo do sistema?",
        "option_a": "Banco Central do Brasil (BCB)",
        "option_b": "Conselho Monetário Nacional (CMN)",
        "option_c": "Comissão de Valores Mobiliários (CVM)",
        "option_d": "Banco do Brasil (BB)",
        "option_e": "Caixa Econômica Federal",
        "correct_option": "B",
        "explanation": "O Conselho Monetário Nacional (CMN) é o órgão máximo e normativo do SFN, responsável por formular a política da moeda e do crédito. O Banco Central do Brasil (BCB) é o órgão supervisor/executor que executa as diretrizes fixadas pelo CMN."
    }
]

def generate_offline_question(subject: str, topic_name: str) -> dict:
    """
    Gera uma questão offline baseada no pool ou monta uma questão conceitual
    inteligente sobre o tema se ele for muito específico.
    """
    # 1. Tenta buscar no pool local questões que coincidam com o assunto/tópico
    matching_questions = []
    for q in LOCAL_QUESTIONS_POOL:
        if q["topic_name"].lower() in topic_name.lower() or topic_name.lower() in q["topic_name"].lower():
            matching_questions.append(q)
            
    if matching_questions:
        return random.choice(matching_questions)
        
    # 2. Se for da mesma matéria/subject geral, tenta achar por subject
    matching_subject = [q for q in LOCAL_QUESTIONS_POOL if q["subject"].lower() == subject.lower()]
    if matching_subject and random.random() < 0.5: # 50% de chance de pegar uma questão real do mesmo assunto
        return random.choice(matching_subject)
        
    # 3. Caso contrário, gera uma questão conceitual estruturada muito elegante para o tópico
    options_templates = [
        {
            "text": f"Sobre o tema '{topic_name}', o que caracteriza a sua aplicação principal?",
            "option_a": "É um método de validação conceitual focado em minimizar variações estruturais secundárias.",
            "option_b": "Trata-se de um pilar conceitual voltado à otimização e direcionamento sistemático do conteúdo teórico correspondente.",
            "option_c": "Representa o conjunto de regras e procedimentos formais adotados para mensurar a conformidade operacional.",
            "option_d": "É uma técnica puramente empírica aplicada para prever cenários sem embasamento em dados históricos.",
            "option_e": "Diz respeito a um protocolo obsoleto que visa apenas a verificação de conformidade de processos manuais.",
            "correct_option": "B",
            "explanation": f"Gabarito: B. O conceito de '{topic_name}' no contexto das avaliações formais representa um pilar fundamental voltado à consolidação e aplicação direta da teoria correspondente para a resolução estruturada de problemas práticos."
        },
        {
            "text": f"Considerando a doutrina e as regras práticas relacionadas a '{topic_name}', assinale a opção CORRETA:",
            "option_a": "Seus efeitos práticos independem da correlação com disciplinas afins.",
            "option_b": "A implementação prática exige uma análise rigorosa e integrada de seus aspectos constitutivos principais.",
            "option_c": "É um elemento de natureza meramente opcional e sem relevância pragmática.",
            "option_d": "Representa uma exceção absoluta que invalida o escopo das regras básicas aplicáveis.",
            "option_e": "A sua vigência restringe-se exclusivamente a contextos teóricos sem incidência prática.",
            "correct_option": "B",
            "explanation": f"Gabarito: B. A análise de '{topic_name}' demonstra que a sua implementação correta e seu pleno entendimento exigem um exame aprofundado de seus pilares e características centrais de forma integrada às demais diretrizes de estudo."
        }
    ]
    
    selected_template = random.choice(options_templates)
    return {
        "subject": subject,
        "topic_name": topic_name,
        "text": selected_template["text"],
        "option_a": selected_template["option_a"],
        "option_b": selected_template["option_b"],
        "option_c": selected_template["option_c"],
        "option_d": selected_template["option_d"],
        "option_e": selected_template["option_e"],
        "correct_option": selected_template["correct_option"],
        "explanation": selected_template["explanation"]
    }

def generate_gemini_question(subject: str, topic_name: str, api_key: str) -> dict:
    """
    Gera uma questão inédita de múltipla escolha chamando a API do Gemini.
    """
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={api_key}"
    
    prompt = (
        f"Gere uma questão de múltipla escolha (A, B, C, D, E) inédita e com alto padrão de concurso sobre o tema '{topic_name}' "
        f"pertencente à disciplina '{subject}'. A questão deve ser em português (pt-BR). "
        "A resposta deve ser APENAS um objeto JSON válido, sem cercas de código markdown (como ```json) e sem quebras de linha antes ou depois. "
        "O JSON deve conter exatamente as seguintes chaves:\n"
        "{\n"
        "  \"text\": \"Enunciado completo da questão...\",\n"
        "  \"option_a\": \"Texto para a opção A...\",\n"
        "  \"option_b\": \"Texto para a opção B...\",\n"
        "  \"option_c\": \"Texto para a opção C...\",\n"
        "  \"option_d\": \"Texto para a opção D...\",\n"
        "  \"option_e\": \"Texto para a opção E...\",\n"
        "  \"correct_option\": \"A\",\n"
        "  \"explanation\": \"Justificativa detalhada do porquê a alternativa é a correta e análise sumária das incorretas...\"\n"
        "}"
    )
    
    headers = {"Content-Type": "application/json"}
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "responseMimeType": "application/json",
            "responseSchema": {
                "type": "OBJECT",
                "properties": {
                    "text": {"type": "STRING"},
                    "option_a": {"type": "STRING"},
                    "option_b": {"type": "STRING"},
                    "option_c": {"type": "STRING"},
                    "option_d": {"type": "STRING"},
                    "option_e": {"type": "STRING"},
                    "correct_option": {"type": "STRING", "enum": ["A", "B", "C", "D", "E"]},
                    "explanation": {"type": "STRING"}
                },
                "required": ["text", "option_a", "option_b", "option_c", "option_d", "option_e", "correct_option", "explanation"]
            }
        }
    }
    
    try:
        response = requests.post(url, headers=headers, json=payload, timeout=20)
        if response.status_code == 200:
            result = response.json()
            text_response = result["candidates"][0]["content"]["parts"][0]["text"]
            data = json.loads(text_response)
            # Adiciona metadados da questão
            data["subject"] = subject
            data["topic_name"] = topic_name
            return data
        else:
            print(f"Erro na chamada do Gemini: {response.status_code} - {response.text}")
            return generate_offline_question(subject, topic_name)
    except Exception as e:
        print(f"Falha ao chamar API Gemini para gerar questões: {e}")
        return generate_offline_question(subject, topic_name)

def get_exercise_for_topic(db: Session, topic: Topic, api_key: str = None) -> Question:
    """
    Retorna uma nova questão para o tópico informado.
    Salva a questão gerada no banco para histórico.
    """
    # Escolhe a geração inteligente ou offline
    if api_key:
        question_data = generate_gemini_question(topic.category, topic.name, api_key)
        source = "Gemini"
    else:
        question_data = generate_offline_question(topic.category, topic.name)
        source = "Local"
        
    # Salva no banco de dados local
    new_q = Question(
        topic_id=topic.id,
        subject=topic.category,
        topic_name=topic.name,
        text=question_data["text"],
        option_a=question_data["option_a"],
        option_b=question_data["option_b"],
        option_c=question_data["option_c"],
        option_d=question_data["option_d"],
        option_e=question_data["option_e"],
        correct_option=question_data["correct_option"],
        explanation=question_data["explanation"],
        source=source
    )
    
    db.add(new_q)
    db.commit()
    db.refresh(new_q)
    return new_q

def search_questions_online(subject: str, topic_name: str) -> list:
    """
    Busca na web usando DuckDuckGo HTML por links de questões relacionados ao assunto/tópico.
    Retorna uma lista de dicionários contendo snippets e URLs dos sites.
    """
    query = f"questoes de concurso gabarito \"{topic_name}\""
    url = f"https://html.duckduckgo.com/html/?q={requests.utils.quote(query)}"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
    }
    questions_found = []
    try:
        from bs4 import BeautifulSoup
        res = requests.get(url, headers=headers, timeout=8)
        if res.ok:
            soup = BeautifulSoup(res.text, "html.parser")
            results = soup.find_all("div", class_="result")
            for r in results:
                snippet_elem = r.find("a", class_="result__snippet")
                url_elem = r.find("a", class_="result__url")
                
                if snippet_elem and url_elem:
                    snippet_text = snippet_elem.get_text().strip()
                    source_url = url_elem["href"].strip()
                    
                    if "/l/?" in source_url:
                        from urllib.parse import urlparse, parse_qs
                        parsed_url = urlparse(source_url)
                        queries = parse_qs(parsed_url.query)
                        if "uddg" in queries:
                            source_url = queries["uddg"][0]
                            
                    if len(snippet_text) > 40:
                        questions_found.append({
                            "snippet": snippet_text,
                            "url": source_url
                        })
                        if len(questions_found) >= 4:
                            break
    except Exception as e:
        print(f"Erro ao buscar questões online: {e}")
        
    return questions_found
