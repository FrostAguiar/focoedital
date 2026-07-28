import os
from fastapi import FastAPI, Depends, UploadFile, File, Form, HTTPException, status
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from sqlalchemy import func
from dotenv import load_dotenv

# Carrega variáveis de ambiente tanto do diretório atual quanto do pai (onde fica o .env original)
load_dotenv()
load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))

import database
from database import get_db, Goal, Topic, Question, UserAnswer, init_db
import priority_engine
import generator

app = FastAPI(title="FocoEdital API", description="API para Gerenciador de Estudos e Edital")

# Habilita CORS para desenvolvimento local se necessário
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Inicializa banco de dados na inicialização da API
@app.on_event("startup")
def startup_event():
    database.init_db()
    
    # Exibe informações de IP para acesso de outros dispositivos
    import socket
    local_ip = "127.0.0.1"
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        local_ip = s.getsockname()[0]
        s.close()
    except Exception:
        try:
            local_ip = socket.gethostbyname(socket.gethostname())
        except Exception:
            pass

    print("\n" + "="*55)
    print("      FOCOEDITAL - SERVIDOR INICIADO COM SUCESSO")
    print("="*55)
    print(f" -> Acesso neste Computador:  http://localhost:8080")
    print(f" -> Acesso em outros dispositivos (mesmo Wi-Fi):")
    print(f"    http://{local_ip}:8080")
    print("="*55 + "\n")

# Variável contendo a API key do Gemini, se configurada no .env
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

@app.get("/api/status")
def get_status():
    return {
        "status": "online",
        "has_gemini_key": bool(GEMINI_API_KEY)
    }

# --- ENDPOINTS PARA METAS ---

@app.get("/api/goals")
def list_goals(db: Session = Depends(get_db)):
    goals = db.query(Goal).order_by(Goal.created_at.desc()).all()
    # Adiciona contagem de tópicos para facilidade no frontend
    result = []
    for g in goals:
        topic_count = db.query(Topic).filter(Topic.goal_id == g.id).count()
        result.append({
            "id": g.id,
            "name": g.name,
            "created_at": g.created_at,
            "topic_count": topic_count,
            "target_subjects": g.target_subjects,
            "exam_date": g.exam_date
        })
    return result

@app.post("/api/goals")
def create_goal(name: str = Form(...), db: Session = Depends(get_db)):
    goal = Goal(name=name)
    db.add(goal)
    db.commit()
    db.refresh(goal)
    return goal

@app.delete("/api/goals/{goal_id}")
def delete_goal(goal_id: int, db: Session = Depends(get_db)):
    goal = db.query(Goal).filter(Goal.id == goal_id).first()
    if not goal:
        raise HTTPException(status_code=404, detail="Meta não encontrada")
    db.delete(goal)
    db.commit()
    return {"message": "Meta excluída com sucesso"}

@app.put("/api/goals/{goal_id}/config")
def update_goal_config(
    goal_id: int,
    target_subjects: str = Form(None),
    exam_date: str = Form(None),
    db: Session = Depends(get_db)
):
    goal = db.query(Goal).filter(Goal.id == goal_id).first()
    if not goal:
        raise HTTPException(status_code=404, detail="Meta não encontrada")
        
    if target_subjects is not None:
        if target_subjects.strip():
            subjects = [s.strip() for s in target_subjects.split(",") if s.strip()]
            goal.target_subjects = ", ".join(subjects)
        else:
            goal.target_subjects = None
            
    if exam_date is not None:
        goal.exam_date = exam_date.strip() if exam_date.strip() else None
        
    db.commit()
    db.refresh(goal)
    return goal

# --- ENDPOINTS PARA TÓPICOS E PROCESSAMENTO DE EDITAL ---

@app.get("/api/goals/{goal_id}/topics")
def list_goal_topics(goal_id: int, db: Session = Depends(get_db)):
    # Retorna tópicos ordenados por prioridade (do maior para o menor)
    topics = db.query(Topic).filter(Topic.goal_id == goal_id).order_by(Topic.priority_score.desc()).all()
    return topics

@app.post("/api/goals/{goal_id}/upload-pdf")
async def upload_syllabus_pdf(
    goal_id: int,
    file: UploadFile = File(...),
    stats_text: str = Form(""),
    target_subjects_str: str = Form(""),
    db: Session = Depends(get_db)
):
    goal = db.query(Goal).filter(Goal.id == goal_id).first()
    if not goal:
        raise HTTPException(status_code=404, detail="Meta não encontrada")
        
    # Salva as matérias alvo na Meta
    target_subjects_list = []
    if target_subjects_str.strip():
        target_subjects_list = [s.strip() for s in target_subjects_str.split(",") if s.strip()]
        goal.target_subjects = ", ".join(target_subjects_list)
    else:
        goal.target_subjects = None
    
    # 1. Lê e extrai texto do PDF
    try:
        contents = await file.read()
        pdf_text = priority_engine.extract_text_from_pdf(contents)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Erro ao processar arquivo PDF: {str(e)}")
        
    if not pdf_text.strip():
        raise HTTPException(status_code=400, detail="Não foi possível extrair texto do PDF enviado. Ele pode ser escaneado como imagem.")

    # 2. Faz o parsing dos tópicos (Gemini se chave presente, senão local)
    if GEMINI_API_KEY:
        print("[INFO] Usando Gemini API para analisar edital.")
        raw_topics = priority_engine.parse_syllabus_gemini(
            pdf_text, GEMINI_API_KEY, target_subjects=target_subjects_list if target_subjects_list else None
        )
    else:
        print("[INFO] Usando Parser Local para analisar edital.")
        raw_topics = priority_engine.parse_syllabus_local(
            pdf_text, target_subjects=target_subjects_list if target_subjects_list else None
        )

    # 3. Associa as estatísticas de incidência (provas anteriores) se fornecidas
    if stats_text.strip():
        raw_topics = priority_engine.match_past_exams_stats(raw_topics, stats_text)
    else:
        # Peso padrão de incidência
        for t in raw_topics:
            t["frequency_weight"] = 0.05

    # 4. Remove tópicos anteriores desta meta para evitar duplicados
    db.query(Topic).filter(Topic.goal_id == goal_id).delete()

    # 5. Salva os novos tópicos no banco de dados
    new_topics_list = []
    for t_data in raw_topics:
        priority_val = priority_engine.calculate_priority(t_data["frequency_weight"], 0.0) # acurácia inicial = 0.0
        
        # Calcula estimativa de horas de estudo baseada na prioridade inicial
        if priority_val >= 0.08:
            est_hours = 3.0
        elif priority_val >= 0.03:
            est_hours = 2.0
        else:
            est_hours = 1.0
            
        new_topic = Topic(
            goal_id=goal_id,
            name=t_data["name"],
            category=t_data["category"],
            frequency_weight=t_data["frequency_weight"],
            priority_score=priority_val,
            theory_read=False,
            exercises_done=False,
            reviewed=False,
            accuracy_rate=0.0,
            estimated_hours=est_hours,
            scheduled_day=None
        )
        db.add(new_topic)
        new_topics_list.append(new_topic)
        
    # Gera um cronograma padrão inicial automático de 2 horas diárias para visualização imediata
    priority_engine.generate_daily_schedule(new_topics_list, 2.0)
    db.commit()
    return {"message": f"{len(raw_topics)} tópicos importados com sucesso."}

@app.put("/api/topics/{topic_id}/status")
def update_topic_status(
    topic_id: int,
    theory_read: bool = Form(None),
    exercises_done: bool = Form(None),
    reviewed: bool = Form(None),
    db: Session = Depends(get_db)
):
    topic = db.query(Topic).filter(Topic.id == topic_id).first()
    if not topic:
        raise HTTPException(status_code=404, detail="Tópico não encontrado")
        
    if theory_read is not None:
        topic.theory_read = theory_read
    if exercises_done is not None:
        topic.exercises_done = exercises_done
    if reviewed is not None:
        topic.reviewed = reviewed
        
    db.commit()
    db.refresh(topic)
    return topic

# --- ENDPOINTS DO CRONOGRAMA ---

@app.post("/api/goals/{goal_id}/schedule")
def generate_schedule(goal_id: int, daily_hours: float = Form(...), db: Session = Depends(get_db)):
    goal = db.query(Goal).filter(Goal.id == goal_id).first()
    if not goal:
        raise HTTPException(status_code=404, detail="Meta não encontrada")
        
    topics = db.query(Topic).filter(Topic.goal_id == goal_id).all()
    if not topics:
        raise HTTPException(status_code=400, detail="Esta meta não possui tópicos. Faça upload do edital primeiro.")
        
    # Distribui os tópicos no cronograma diário
    priority_engine.generate_daily_schedule(topics, daily_hours)
    db.commit()
    
    return {"message": "Cronograma gerado com sucesso."}

@app.get("/api/goals/{goal_id}/schedule")
def get_schedule(goal_id: int, db: Session = Depends(get_db)):
    goal = db.query(Goal).filter(Goal.id == goal_id).first()
    if not goal:
        raise HTTPException(status_code=404, detail="Meta não encontrada")
        
    topics = db.query(Topic).filter(Topic.goal_id == goal_id).all()
    
    # Agrupa tópicos por dia agendado
    schedule = {}
    unscheduled = []
    
    for t in topics:
        if t.scheduled_day:
            day_str = str(t.scheduled_day)
            if day_str not in schedule:
                schedule[day_str] = []
            schedule[day_str].append(t)
        else:
            unscheduled.append(t)
            
    # Ordena tópicos dentro de cada dia pela prioridade score decrescente
    for day in schedule:
        schedule[day] = sorted(schedule[day], key=lambda t: t.priority_score, reverse=True)
        
    return {
        "schedule": schedule,
        "unscheduled": unscheduled
    }

# --- ENDPOINTS DO SIMULADOR DE EXERCÍCIOS ---

@app.post("/api/topics/{topic_id}/exercise")
def get_exercise(topic_id: int, db: Session = Depends(get_db)):
    topic = db.query(Topic).filter(Topic.id == topic_id).first()
    if not topic:
        raise HTTPException(status_code=404, detail="Tópico não encontrado")
        
    # Gera a questão usando a API key do Gemini se disponível
    question = generator.get_exercise_for_topic(db, topic, GEMINI_API_KEY)
    
    # Busca por questões e links relacionados na internet
    web_questions = generator.search_questions_online(topic.category, topic.name)
    
    return {
        "id": question.id,
        "topic_id": topic.id,
        "subject": question.subject,
        "topic_name": question.topic_name,
        "text": question.text,
        "options": {
            "A": question.option_a,
            "B": question.option_b,
            "C": question.option_c,
            "D": question.option_d,
            "E": question.option_e
        },
        "source": question.source,
        "web_questions": web_questions
    }

@app.post("/api/exercises/{question_id}/submit")
def submit_answer(question_id: int, chosen_option: str = Form(...), db: Session = Depends(get_db)):
    # 1. Recupera questão
    question = db.query(Question).filter(Question.id == question_id).first()
    if not question:
        raise HTTPException(status_code=404, detail="Questão não encontrada")
        
    topic = db.query(Topic).filter(Topic.id == question.topic_id).first()
    if not topic:
        raise HTTPException(status_code=404, detail="Tópico não associado")

    # 2. Valida resposta
    is_correct = (chosen_option.upper() == question.correct_option.upper())
    
    # 3. Registra resposta no histórico
    user_ans = UserAnswer(
        topic_id=topic.id,
        question_id=question.id,
        chosen_option=chosen_option.upper(),
        is_correct=is_correct
    )
    db.add(user_ans)
    
    # 4. Atualiza acurácia do tópico
    all_answers = db.query(UserAnswer).filter(UserAnswer.topic_id == topic.id).all()
    correct_count = sum(1 for ans in all_answers if ans.is_correct)
    total_count = len(all_answers)
    
    topic.accuracy_rate = correct_count / total_count if total_count > 0 else 0.0
    
    # Se fez exercícios, marca como exercitado
    topic.exercises_done = True
    
    # 5. Recalcula pontuação de prioridade
    topic.priority_score = priority_engine.calculate_priority(topic.frequency_weight, topic.accuracy_rate)
    
    db.commit()
    db.refresh(topic)
    
    return {
        "is_correct": is_correct,
        "correct_option": question.correct_option,
        "explanation": question.explanation,
        "new_accuracy_rate": topic.accuracy_rate,
        "new_priority_score": topic.priority_score
    }

# --- ENDPOINT DE ESTATÍSTICAS ---

@app.get("/api/stats")
def get_global_stats(db: Session = Depends(get_db)):
    # Total de matérias/tópicos
    total_topics = db.query(Topic).count()
    if total_topics == 0:
        return {
            "total_goals": db.query(Goal).count(),
            "total_topics": 0,
            "overall_accuracy": 0.0,
            "theory_completion": 0.0,
            "exercise_completion": 0.0,
            "reviewed_completion": 0.0,
            "high_priority_count": 0
        }
        
    total_goals = db.query(Goal).count()
    
    # Completude de tarefas
    read_theory_count = db.query(Topic).filter(Topic.theory_read == True).count()
    exercises_done_count = db.query(Topic).filter(Topic.exercises_done == True).count()
    reviewed_count = db.query(Topic).filter(Topic.reviewed == True).count()
    
    # Taxa de acerto global baseada nas respostas cadastradas
    total_answers = db.query(UserAnswer).count()
    correct_answers = db.query(UserAnswer).filter(UserAnswer.is_correct == True).count()
    overall_accuracy = correct_answers / total_answers if total_answers > 0 else 0.0
    
    # Tópicos de alta prioridade (Priority Score > 0.08)
    high_priority_count = db.query(Topic).filter(Topic.priority_score >= 0.08).count()
    
    return {
        "total_goals": total_goals,
        "total_topics": total_topics,
        "overall_accuracy": round(overall_accuracy, 4),
        "theory_completion": round(read_theory_count / total_topics, 4),
        "exercise_completion": round(exercises_done_count / total_topics, 4),
        "reviewed_completion": round(reviewed_count / total_topics, 4),
        "high_priority_count": high_priority_count
    }

# --- ENDPOINTS ADICIONAIS PARA GERENCIAMENTO MANUAL E DESEMPENHO ---

def get_form_value(val, default=None):
    from fastapi.params import Form as FastAPIForm
    if isinstance(val, FastAPIForm):
        return val.default if val.default is not Ellipsis else default
    return val

@app.post("/api/goals/{goal_id}/topics")
def create_topic_manually(
    goal_id: int,
    name: str = Form(...),
    category: str = Form(...),
    estimated_hours: float = Form(2.0),
    frequency_weight: float = Form(0.05),
    db: Session = Depends(get_db)
):
    goal = db.query(Goal).filter(Goal.id == goal_id).first()
    if not goal:
        raise HTTPException(status_code=404, detail="Meta não encontrada")
        
    name = get_form_value(name)
    category = get_form_value(category)
    estimated_hours = get_form_value(estimated_hours, 2.0)
    frequency_weight = get_form_value(frequency_weight, 0.05)
    
    priority_val = priority_engine.calculate_priority(frequency_weight, 0.0)
    
    new_topic = Topic(
        goal_id=goal_id,
        name=name.strip(),
        category=category.strip(),
        frequency_weight=frequency_weight,
        priority_score=priority_val,
        theory_read=False,
        exercises_done=False,
        reviewed=False,
        accuracy_rate=0.0,
        estimated_hours=estimated_hours,
        scheduled_day=None
    )
    db.add(new_topic)
    db.commit()
    db.refresh(new_topic)
    
    # Recalcula cronograma diário
    all_topics = db.query(Topic).filter(Topic.goal_id == goal_id).all()
    priority_engine.generate_daily_schedule(all_topics, 2.0)
    db.commit()
    
    return new_topic

@app.delete("/api/topics/{topic_id}")
def delete_topic(topic_id: int, db: Session = Depends(get_db)):
    topic = db.query(Topic).filter(Topic.id == topic_id).first()
    if not topic:
        raise HTTPException(status_code=404, detail="Tópico não encontrado")
        
    goal_id = topic.goal_id
    db.delete(topic)
    db.commit()
    
    # Recalcula cronograma diário
    all_topics = db.query(Topic).filter(Topic.goal_id == goal_id).all()
    priority_engine.generate_daily_schedule(all_topics, 2.0)
    db.commit()
    
    return {"message": "Tópico excluído com sucesso"}

@app.put("/api/topics/{topic_id}")
def edit_topic(
    topic_id: int,
    name: str = Form(None),
    category: str = Form(None),
    estimated_hours: float = Form(None),
    frequency_weight: float = Form(None),
    db: Session = Depends(get_db)
):
    topic = db.query(Topic).filter(Topic.id == topic_id).first()
    if not topic:
        raise HTTPException(status_code=404, detail="Tópico não encontrado")
        
    name = get_form_value(name)
    category = get_form_value(category)
    estimated_hours = get_form_value(estimated_hours)
    frequency_weight = get_form_value(frequency_weight)
    
    if name is not None:
        topic.name = name.strip()
    if category is not None:
        topic.category = category.strip()
    if estimated_hours is not None:
        topic.estimated_hours = estimated_hours
    if frequency_weight is not None:
        topic.frequency_weight = frequency_weight
        topic.priority_score = priority_engine.calculate_priority(topic.frequency_weight, topic.accuracy_rate)
        
    db.commit()
    db.refresh(topic)
    
    # Recalcula cronograma diário
    all_topics = db.query(Topic).filter(Topic.goal_id == topic.goal_id).all()
    priority_engine.generate_daily_schedule(all_topics, 2.0)
    db.commit()
    
    return topic

@app.get("/api/goals/{goal_id}/performance")
def get_goal_performance(goal_id: int, db: Session = Depends(get_db)):
    goal = db.query(Goal).filter(Goal.id == goal_id).first()
    if not goal:
        raise HTTPException(status_code=404, detail="Meta não encontrada")
        
    answers = db.query(UserAnswer).join(Topic).filter(Topic.goal_id == goal_id).order_by(UserAnswer.timestamp.desc()).all()
    
    total_answers = len(answers)
    correct_answers = sum(1 for a in answers if a.is_correct)
    overall_accuracy = correct_answers / total_answers if total_answers > 0 else 0.0
    
    subjects_stats = {}
    topics = db.query(Topic).filter(Topic.goal_id == goal_id).all()
    for t in topics:
        if t.category not in subjects_stats:
            subjects_stats[t.category] = {"total": 0, "correct": 0}
            
    for a in answers:
        cat = a.topic.category
        if cat not in subjects_stats:
            subjects_stats[cat] = {"total": 0, "correct": 0}
        subjects_stats[cat]["total"] += 1
        if a.is_correct:
            subjects_stats[cat]["correct"] += 1
            
    subjects_list = []
    for name, stats in subjects_stats.items():
        acc = stats["correct"] / stats["total"] if stats["total"] > 0 else 0.0
        subjects_list.append({
            "subject": name,
            "total_answers": stats["total"],
            "correct_answers": stats["correct"],
            "accuracy": round(acc, 4)
        })
        
    to_improve = []
    sorted_topics = sorted(topics, key=lambda t: t.priority_score, reverse=True)
    for t in sorted_topics[:5]:
        reason = "Acurácia baixa" if t.exercises_done and t.accuracy_rate < 0.7 else "Necessário estudar (alta relevância)"
        if not t.theory_read:
            reason = "Teoria pendente"
        to_improve.append({
            "id": t.id,
            "name": t.name,
            "category": t.category,
            "priority_score": round(t.priority_score, 4),
            "accuracy_rate": round(t.accuracy_rate, 4) if t.exercises_done else None,
            "reason": reason
        })
        
    history_list = []
    for a in answers[:30]:
        history_list.append({
            "id": a.id,
            "timestamp": a.timestamp,
            "subject": a.topic.category,
            "topic_name": a.topic.name,
            "chosen_option": a.chosen_option,
            "is_correct": a.is_correct,
            "question": {
                "text": a.question.text,
                "option_a": a.question.option_a,
                "option_b": a.question.option_b,
                "option_c": a.question.option_c,
                "option_d": a.question.option_d,
                "option_e": a.question.option_e,
                "correct_option": a.question.correct_option,
                "explanation": a.question.explanation
            }
        })
        
    return {
        "total_answers": total_answers,
        "correct_answers": correct_answers,
        "overall_accuracy": round(overall_accuracy, 4),
        "subjects": subjects_list,
        "to_improve": to_improve,
        "history": history_list
    }

@app.get("/api/goals/{goal_id}/contest_info")
def get_contest_info(goal_id: int, db: Session = Depends(get_db)):
    goal = db.query(Goal).filter(Goal.id == goal_id).first()
    if not goal:
        raise HTTPException(status_code=404, detail="Meta não encontrada")
    
    # 1. Faz as buscas no DuckDuckGo
    import requests
    from bs4 import BeautifulSoup
    
    # Helper local para busca
    def search_ddg(query: str):
        url = f"https://html.duckduckgo.com/html/?q={requests.utils.quote(query)}"
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
        }
        snippets = []
        sources = []
        try:
            res = requests.get(url, headers=headers, timeout=8)
            if res.ok:
                soup = BeautifulSoup(res.text, "html.parser")
                results = soup.find_all("div", class_="result")
                for r in results:
                    snippet_elem = r.find("a", class_="result__snippet")
                    title_elem = r.find("a", class_="result__a")
                    if snippet_elem and title_elem:
                        title_text = title_elem.get_text().strip()
                        snippet_text = snippet_elem.get_text().strip()
                        source_url = title_elem["href"].strip()
                        
                        if "/l/?" in source_url:
                            from urllib.parse import urlparse, parse_qs
                            parsed_url = urlparse(source_url)
                            queries = parse_qs(parsed_url.query)
                            if "uddg" in queries:
                                source_url = queries["uddg"][0]
                                
                        snippets.append(f"- **{title_text}**: {snippet_text}")
                        sources.append({"title": title_text, "url": source_url})
                        if len(snippets) >= 5:
                            break
        except Exception as e:
            print(f"Erro na busca: {e}")
        return snippets, sources

    contest_snippets, contest_sources = search_ddg(f"concurso {goal.name} edital vagas data prova peso questoes")
    news_snippets, news_sources = search_ddg(f"concurso {goal.name} ultimas noticias")
    
    search_combined = "=== Informações Gerais e Prova ===\n" + "\n".join(contest_snippets) + "\n\n=== Últimas Notícias ===\n" + "\n".join(news_snippets)
    
    all_sources = contest_sources + news_sources
    seen_urls = set()
    unique_sources = []
    for s in all_sources:
        if s["url"] not in seen_urls:
            seen_urls.add(s["url"])
            unique_sources.append(s)
            
    # 2. Se houver chave Gemini, solicita o resumo estruturado
    ai_summary = None
    if GEMINI_API_KEY:
        url_gemini = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={GEMINI_API_KEY}"
        headers_gemini = {"Content-Type": "application/json"}
        prompt = (
            f"Você é um assistente especialista em concursos públicos brasileiros.\n"
            f"Abaixo estão os trechos obtidos em pesquisas na web sobre o concurso '{goal.name}'.\n"
            f"Consolide essas informações em um resumo estruturado e focado para o candidato, contendo:\n"
            f"1. 📅 **Informações Básicas**: Banca, status (autorizado, edital publicado), data da prova, vagas, remuneração.\n"
            f"2. 📊 **Estrutura das Provas**: Matérias cobradas, número de questões e pesos das disciplinas (se houver).\n"
            f"3. 📰 **Últimas Notícias**: Andamento atual do certame.\n\n"
            f"Formatado em Markdown com emojis e títulos organizados.\n\n"
            f"Buscas:\n{search_combined}\n\n"
            f"Resumo:"
        )
        payload = {
            "contents": [{"parts": [{"text": prompt}]}]
        }
        try:
            res_gemini = requests.post(url_gemini, headers=headers_gemini, json=payload, timeout=15)
            if res_gemini.ok:
                ai_summary = res_gemini.json()["contents"][0]["parts"][0]["text"]
        except Exception as e:
            print(f"Erro ao chamar Gemini: {e}")
            
    if not ai_summary:
        # Fallback se a IA estiver sem chave ou der erro
        ai_summary = (
            f"# Resultados de busca para Concurso: {goal.name}\n\n"
            f"*(Aviso: Chave Gemini indisponível. Exibindo dados brutos da pesquisa)*\n\n"
            f"## 🔎 Informações de Editais e Provas\n" + ("\n".join(contest_snippets) if contest_snippets else "Nenhum resultado encontrado.") + "\n\n"
            f"## 📰 Últimas Notícias\n" + ("\n".join(news_snippets) if news_snippets else "Nenhum resultado encontrado.")
        )
        
    # Adiciona a seção de fontes ao final
    sources_markdown = "\n\n## 🔗 Fontes Pesquisadas na Web\n"
    if unique_sources:
        for s in unique_sources[:6]:
            sources_markdown += f"- [{s['title']}]({s['url']})\n"
    else:
        sources_markdown += "- Nenhum link de fonte disponível nas buscas recentes.\n"
        
    ai_summary = ai_summary + sources_markdown
        
    return {
        "contest_name": goal.name,
        "info_markdown": ai_summary
    }

@app.post("/api/goals/{goal_id}/topics/bulk")
def create_topics_bulk(
    goal_id: int,
    text: str = Form(...),
    db: Session = Depends(get_db)
):
    goal = db.query(Goal).filter(Goal.id == goal_id).first()
    if not goal:
        raise HTTPException(status_code=404, detail="Meta não encontrada")
        
    text = get_form_value(text)
    if not text:
        raise HTTPException(status_code=400, detail="O texto está vazio")
        
    lines = text.splitlines()
    imported_count = 0
    
    for line in lines:
        line_clean = line.strip()
        if not line_clean:
            continue
            
        category = "Geral"
        topics_part = line_clean
        
        if ":" in line_clean:
            parts = line_clean.split(":", 1)
            category = parts[0].strip()
            topics_part = parts[1].strip()
            
        # Divide por vírgula (,) ou ponto e vírgula (;) se houver múltiplos tópicos na linha
        import re
        topic_names = [t.strip() for t in re.split(r'[,;]', topics_part) if t.strip()]
            
        for topic_name in topic_names:
            priority_val = priority_engine.calculate_priority(0.15, 0.0) # default weight Média (0.15), acc 0.0
            
            new_topic = Topic(
                goal_id=goal_id,
                name=topic_name,
                category=category,
                frequency_weight=0.15,
                priority_score=priority_val,
                theory_read=False,
                exercises_done=False,
                reviewed=False,
                accuracy_rate=0.0,
                estimated_hours=2.0,
                scheduled_day=None
            )
            db.add(new_topic)
            imported_count += 1
            
    db.commit()
    
    # Recalcula cronograma diário
    all_topics = db.query(Topic).filter(Topic.goal_id == goal_id).all()
    priority_engine.generate_daily_schedule(all_topics, 2.0)
    db.commit()
    
    return {"message": f"{imported_count} assuntos importados com sucesso"}

# --- SIMULADO SCHEMA & ENDPOINTS ---
from pydantic import BaseModel
from typing import List

class SimuladoRequest(BaseModel):
    subjects: List[str]
    num_questions: int
    strategy: str  # "priority" ou "random"

class SimuladoAnswer(BaseModel):
    question_id: int
    chosen_option: str

class SimuladoSubmitRequest(BaseModel):
    answers: List[SimuladoAnswer]

@app.post("/api/goals/{goal_id}/simulado/create")
def create_simulado(goal_id: int, req: SimuladoRequest, db: Session = Depends(get_db)):
    goal = db.query(Goal).filter(Goal.id == goal_id).first()
    if not goal:
        raise HTTPException(status_code=404, detail="Meta não encontrada")
        
    # 1. Filtra tópicos da meta pelas matérias selecionadas
    topics = db.query(Topic).filter(Topic.goal_id == goal_id).all()
    if req.subjects:
        topics = [t for t in topics if t.category in req.subjects]
        
    if not topics:
        raise HTTPException(status_code=400, detail="Nenhum assunto encontrado para as matérias selecionadas")
        
    # 2. Ordena os tópicos com base na estratégia
    import random
    if req.strategy == "priority":
        # Ordena por prioridade decrescente
        topics.sort(key=lambda t: t.priority_score, reverse=True)
    else:
        # Aleatório
        random.shuffle(topics)
        
    # 3. Seleciona os tópicos e busca/gera questões
    questions_list = []
    selected_question_ids = set()
    
    # Tentamos obter questões para os tópicos selecionados
    topic_index = 0
    # Iteramos pelos tópicos disponíveis de forma circular ou linear até atingir o limite
    while len(questions_list) < req.num_questions and topics:
        if topic_index >= len(topics):
            # Se já passamos por todos, paramos
            break
            
        topic = topics[topic_index]
        topic_index += 1
        
        try:
            # get_exercise_for_topic tenta buscar localmente primeiro e depois Gemini
            question = generator.get_exercise_for_topic(db, topic, GEMINI_API_KEY)
            if question and question.id not in selected_question_ids:
                selected_question_ids.add(question.id)
                questions_list.append({
                    "id": question.id,
                    "topic_id": topic.id,
                    "subject": topic.category,
                    "topic_name": topic.name,
                    "text": question.text,
                    "option_a": question.option_a,
                    "option_b": question.option_b,
                    "option_c": question.option_c,
                    "option_d": question.option_d,
                    "option_e": question.option_e
                })
        except Exception as e:
            print(f"Erro ao buscar questão para simulado no tópico '{topic.name}': {e}")
            
    if not questions_list:
        raise HTTPException(status_code=500, detail="Não foi possível gerar questões para o simulado. Verifique se há questões ou conectividade com a IA.")
        
    return {
        "contest_name": goal.name,
        "questions": questions_list
    }

@app.post("/api/goals/{goal_id}/simulado/submit")
def submit_simulado(goal_id: int, req: SimuladoSubmitRequest, db: Session = Depends(get_db)):
    goal = db.query(Goal).filter(Goal.id == goal_id).first()
    if not goal:
        raise HTTPException(status_code=404, detail="Meta não encontrada")
        
    results = []
    correct_count = 0
    
    for ans in req.answers:
        question = db.query(Question).filter(Question.id == ans.question_id).first()
        if not question:
            continue
            
        topic = db.query(Topic).filter(Topic.id == question.topic_id).first()
        if not topic:
            continue
            
        is_correct = (ans.chosen_option.upper() == question.correct_option.upper())
        if is_correct:
            correct_count += 1
            
        # 1. Registra no histórico de respostas
        user_ans = UserAnswer(
            topic_id=topic.id,
            question_id=question.id,
            chosen_option=ans.chosen_option.upper(),
            is_correct=is_correct
        )
        db.add(user_ans)
        db.flush() # Gera o ID do UserAnswer sem commitar
        
        # 2. Atualiza a acurácia do tópico
        all_answers = db.query(UserAnswer).filter(UserAnswer.topic_id == topic.id).all()
        topic_correct = sum(1 for a in all_answers if a.is_correct)
        topic_total = len(all_answers)
        topic.accuracy_rate = topic_correct / topic_total if topic_total > 0 else 0.0
        
        # Marca como praticado
        topic.exercises_done = True
        
        # Recalcula a prioridade do tópico
        topic.priority_score = priority_engine.calculate_priority(topic.frequency_weight, topic.accuracy_rate)
        
        results.append({
            "question_id": question.id,
            "subject": topic.category,
            "topic_name": topic.name,
            "text": question.text,
            "options": {
                "A": question.option_a,
                "B": question.option_b,
                "C": question.option_c,
                "D": question.option_d,
                "E": question.option_e
            },
            "correct_option": question.correct_option,
            "chosen_option": ans.chosen_option,
            "is_correct": is_correct,
            "explanation": question.explanation
        })
        
    db.commit()
    
    total_q = len(req.answers)
    accuracy = correct_count / total_q if total_q > 0 else 0.0
    
    return {
        "total_questions": total_q,
        "correct_answers": correct_count,
        "accuracy": round(accuracy, 4),
        "results": results
    }

# --- STATIC FILES ---

# Tenta montar a pasta static se ela existir
import sys
if getattr(sys, 'frozen', False):
    # Quando rodando via executável PyInstaller
    static_dir = os.path.join(sys._MEIPASS, "static")
else:
    # Quando rodando em desenvolvimento Python
    static_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")

if os.path.exists(static_dir):
    app.mount("/static", StaticFiles(directory=static_dir), name="static")

    @app.get("/")
    def read_root():
        return FileResponse(os.path.join(static_dir, "index.html"))

if __name__ == "__main__":
    import uvicorn
    import socket
    
    # Obtém o IP local da máquina para exibir no console
    local_ip = "127.0.0.1"
    try:
        # Cria uma conexão UDP rápida para identificar a interface de rede ativa na rede local
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        local_ip = s.getsockname()[0]
        s.close()
    except Exception:
        try:
            local_ip = socket.gethostbyname(socket.gethostname())
        except Exception:
            pass

    print("\n=======================================================")
    print("      FOCOEDITAL - SERVIDOR INICIADO COM SUCESSO")
    print("=======================================================")
    print(f" -> Acesso no Computador:  http://localhost:8080")
    print(f" -> Acesso em outros dispositivos (mesmo Wi-Fi):")
    print(f"    http://{local_ip}:8080")
    print("=======================================================\n")
    
    uvicorn.run("main:app", host="0.0.0.0", port=8080, reload=True)
