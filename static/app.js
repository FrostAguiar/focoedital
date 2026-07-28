// STATE MANAGEMENT
let goals = [];
let activeGoalId = null;
let activeTopics = [];
let activeQuestion = null;
let activeTopicIdForExercises = null;
let roadmapViewMode = 'priority';

// Simulado State
let simuladoState = {
    questions: [],
    answers: {}, // question_id -> option
    currentIdx: 0,
    elapsedSeconds: 0,
    timerInterval: null
};

// DOM ELEMENTS
const serverStatus = document.getElementById('serverStatus');
const geminiStatus = document.getElementById('geminiStatus');
const statGoals = document.getElementById('statGoals');
const statTopics = document.getElementById('statTopics');
const statAccuracy = document.getElementById('statAccuracy');
const statProgress = document.getElementById('statProgress');
const statProgressBar = document.getElementById('statProgressBar');
const goalsList = document.getElementById('goalsList');

// VIEWS
const viewWelcome = document.getElementById('viewWelcome');
const viewUpload = document.getElementById('viewUpload');
const viewRoadmap = document.getElementById('viewRoadmap');
const viewSchedule = document.getElementById('viewSchedule');
const viewPerformance = document.getElementById('viewPerformance');
const viewSimulado = document.getElementById('viewSimulado');
const scheduleTimeline = document.getElementById('scheduleTimeline');

// MODALS
const newGoalModal = document.getElementById('newGoalModal');
const exerciseModal = document.getElementById('exerciseModal');

// DROPZONE ELEMENTS
const dropzone = document.getElementById('dropzone');
const pdfFileInput = document.getElementById('pdfFileInput');
const selectedFileName = document.getElementById('selectedFileName');

// INITIALIZATION
window.addEventListener('DOMContentLoaded', () => {
    checkApiStatus();
    loadGoalsList();
    loadGlobalStats();
    setupDropzone();
});

// CHECK API & GEMINI KEY
async function checkApiStatus() {
    try {
        const res = await fetch('/api/status');
        if (res.ok) {
            const data = await res.json();
            serverStatus.className = "status-badge tag-online";
            serverStatus.querySelector('.status-label').innerText = "Servidor Conectado";
            
            if (data.has_gemini_key) {
                geminiStatus.className = "status-badge tag-ai-active";
                geminiStatus.querySelector('.status-label').innerText = "IA Gemini Ativa";
            } else {
                geminiStatus.className = "status-badge tag-offline";
                geminiStatus.querySelector('.status-label').innerText = "IA Gemini Offline (Local)";
            }
        }
    } catch (e) {
        serverStatus.className = "status-badge tag-offline";
        serverStatus.querySelector('.status-label').innerText = "Servidor Offline";
        geminiStatus.className = "status-badge tag-offline";
        geminiStatus.querySelector('.status-label').innerText = "IA Offline";
    }
}

// FETCH GLOBAL STATS
async function loadGlobalStats() {
    try {
        const res = await fetch('/api/stats');
        if (res.ok) {
            const data = await res.json();
            statGoals.innerText = data.total_goals;
            statTopics.innerText = data.total_topics;
            statAccuracy.innerText = `${Math.round(data.overall_accuracy * 100)}%`;
            
            // Progresso de tarefas
            const totalCompletion = Math.round(((data.theory_completion + data.exercise_completion + data.reviewed_completion) / 3) * 100);
            statProgress.innerText = `${totalCompletion}%`;
            statProgressBar.style.width = `${totalCompletion}%`;
        }
    } catch (e) {
        console.error("Erro ao carregar estatísticas:", e);
    }
}

// FETCH GOALS
async function loadGoalsList() {
    try {
        const res = await fetch('/api/goals');
        if (res.ok) {
            goals = await res.json();
            renderGoalsList();
        }
    } catch (e) {
        console.error("Erro ao carregar metas:", e);
    }
}

function renderGoalsList() {
    if (goals.length === 0) {
        goalsList.innerHTML = `
            <div class="empty-state">
                <p>Nenhuma meta criada.</p>
            </div>
        `;
        return;
    }

    goalsList.innerHTML = goals.map(g => `
        <div class="goal-item ${g.id === activeGoalId ? 'active' : ''}" onclick="selectGoal(${g.id})">
            <div class="goal-item-name">🎯 ${g.name}</div>
            <div class="goal-item-meta">
                <span>Criada em: ${new Date(g.created_at).toLocaleDateString('pt-BR')}</span>
                <span>${g.topic_count} tópicos</span>
            </div>
        </div>
    `).join('');
}

// SELECT GOAL
async function selectGoal(goalId) {
    try {
        activeGoalId = goalId;
        renderGoalsList();
        
        // Reseta o estado do simulado para a nova meta
        if (typeof restartSimuladoConfig === 'function') {
            restartSimuladoConfig();
        }
        
        const goal = goals.find(g => g.id == goalId);
        if (!goal) {
            alert(`Meta com ID ${goalId} não encontrada localmente.`);
            return;
        }

        // Carrega tópicos da meta
        const res = await fetch(`/api/goals/${goalId}/topics`);
        if (res.ok) {
            activeTopics = await res.json();
            
            if (activeTopics.length === 0) {
                // Abre aba de upload/configuração
                showUploadView();
            } else {
                // Abre aba do Roadmap
                showRoadmapView();
            }
        } else {
            alert(`Erro do servidor ao buscar tópicos (Status: ${res.status}).`);
        }
    } catch (e) {
        alert(`Erro ao carregar meta: ${e.message}`);
        console.error(e);
    }
}

// VIEW SWITCHER
function showWelcome() {
    viewWelcome.classList.add('active');
    viewUpload.classList.remove('active');
    viewRoadmap.classList.remove('active');
    viewSchedule.classList.remove('active');
    if (viewPerformance) viewPerformance.classList.remove('active');
    if (viewSimulado) viewSimulado.classList.remove('active');
}

function showUploadView() {
    try {
        const goal = goals.find(g => g.id == activeGoalId);
        document.getElementById('uploadGoalTitle').innerText = goal ? `🎯 ${goal.name}` : "Carregar Edital";
        
        // Mostra o botão de cancelar/voltar se já houver tópicos cadastrados nesta meta
        const btnCancel = document.getElementById('btnCancelUpload');
        if (btnCancel) {
            btnCancel.style.display = activeTopics.length > 0 ? "inline-block" : "none";
        }
        
        // Reseta formulário
        document.getElementById('uploadForm').reset();
        selectedFileName.style.display = "none";
        selectedFileName.innerText = "";
        
        // Pre-popula matérias alvo se houver
        const targetSubjectsInput = document.getElementById('targetSubjectsInput');
        if (targetSubjectsInput) {
            targetSubjectsInput.value = (goal && goal.target_subjects) ? goal.target_subjects : "";
        }
        
        viewWelcome.classList.remove('active');
        viewUpload.classList.add('active');
        viewRoadmap.classList.remove('active');
        viewSchedule.classList.remove('active');
        viewPerformance.classList.remove('active');
        if (viewSimulado) viewSimulado.classList.remove('active');
    } catch (e) {
        alert(`Erro ao abrir tela de upload: ${e.message}`);
        console.error(e);
    }
}

function showRoadmapView() {
    try {
        const goal = goals.find(g => g.id == activeGoalId);
        document.getElementById('roadmapGoalTitle').innerText = goal ? `🎯 ${goal.name}` : "Roadmap de Estudos";
        
        renderRoadmapTopics();
        
        viewWelcome.classList.remove('active');
        viewUpload.classList.remove('active');
        viewRoadmap.classList.add('active');
        viewSchedule.classList.remove('active');
        viewPerformance.classList.remove('active');
        if (viewSimulado) viewSimulado.classList.remove('active');
    } catch (e) {
        alert(`Erro ao abrir roteiro: ${e.message}`);
        console.error(e);
    }
}

async function showScheduleView() {
    try {
        const goal = goals.find(g => g.id == activeGoalId);
        document.getElementById('scheduleGoalTitle').innerText = goal ? `🎯 ${goal.name}` : "Cronograma de Estudos";
        
        // Pre-popula a data da prova
        const inputExamDate = document.getElementById('inputExamDate');
        if (inputExamDate) {
            inputExamDate.value = (goal && goal.exam_date) ? goal.exam_date : "";
        }
        
        viewWelcome.classList.remove('active');
        viewUpload.classList.remove('active');
        viewRoadmap.classList.remove('active');
        viewSchedule.classList.add('active');
        viewPerformance.classList.remove('active');
        if (viewSimulado) viewSimulado.classList.remove('active');
        
        await fetchAndRenderSchedule();
        calculateRecommendedHours();
    } catch (e) {
        alert(`Erro ao abrir cronograma: ${e.message}`);
        console.error(e);
    }
}

async function showPerformanceView() {
    try {
        const goal = goals.find(g => g.id == activeGoalId);
        document.getElementById('performanceGoalTitle').innerText = goal ? `📈 ${goal.name} - Desempenho` : "Desempenho & Questões";
        
        viewWelcome.classList.remove('active');
        viewUpload.classList.remove('active');
        viewRoadmap.classList.remove('active');
        viewSchedule.classList.remove('active');
        viewPerformance.classList.add('active');
        if (viewSimulado) viewSimulado.classList.remove('active');
        
        await fetchAndRenderPerformance();
    } catch (e) {
        alert(`Erro ao abrir desempenho: ${e.message}`);
        console.error(e);
    }
}

async function showSimuladoView() {
    try {
        const goal = goals.find(g => g.id == activeGoalId);
        document.getElementById('simuladoGoalTitle').innerText = goal ? `📝 ${goal.name} - Simulados` : "Simulado de Questões";
        
        viewWelcome.classList.remove('active');
        viewUpload.classList.remove('active');
        viewRoadmap.classList.remove('active');
        viewSchedule.classList.remove('active');
        viewPerformance.classList.remove('active');
        viewSimulado.classList.add('active');
        
        // Inicializa a configuração do simulado se não houver um ativo
        if (!simuladoState.questions || simuladoState.questions.length === 0) {
            setupSimuladoConfigView();
        }
    } catch (e) {
        alert(`Erro ao abrir simulado: ${e.message}`);
        console.error(e);
    }
}

async function fetchAndRenderPerformance() {
    if (!activeGoalId) return;
    
    try {
        const res = await fetch(`/api/goals/${activeGoalId}/performance`);
        if (res.ok) {
            const data = await res.json();
            
            // 1. Preenche estatísticas gerais
            document.getElementById('perfTotalAnswers').innerText = data.total_answers;
            document.getElementById('perfCorrectAnswers').innerText = data.correct_answers;
            document.getElementById('perfOverallAccuracy').innerText = `${Math.round(data.overall_accuracy * 100)}%`;
            
            // 2. Preenche desempenho por matéria
            const subjectsContainer = document.getElementById('perfSubjectsContainer');
            if (data.subjects.length === 0) {
                subjectsContainer.innerHTML = `<p style="font-size: 0.85rem; color: var(--text-secondary);">Nenhuma questão respondida ainda.</p>`;
            } else {
                subjectsContainer.innerHTML = data.subjects.map(s => {
                    const percentage = Math.round(s.accuracy * 100);
                    return `
                        <div class="perf-subject-row">
                            <div class="perf-subject-info">
                                <span class="perf-subject-name">📚 ${s.subject}</span>
                                <span class="perf-subject-stats">${s.correct_answers}/${s.total_answers} acertos (${percentage}%)</span>
                            </div>
                            <div class="perf-progress-bg">
                                <div class="perf-progress-fill" style="width: ${percentage}%;"></div>
                            </div>
                        </div>
                    `;
                }).join('');
            }
            
            // 3. Preenche tópicos para melhorar
            const improveContainer = document.getElementById('perfImprovementContainer');
            if (data.to_improve.length === 0) {
                improveContainer.innerHTML = `<p style="font-size: 0.85rem; color: var(--text-secondary);">Nenhum ponto crítico identificado no momento.</p>`;
            } else {
                improveContainer.innerHTML = data.to_improve.map(item => {
                    const accText = item.accuracy_rate !== null ? `${Math.round(item.accuracy_rate * 100)}% acerto` : 'Não iniciado';
                    const badgeClass = item.priority_score >= 0.08 ? 'p-high' : 'p-medium';
                    return `
                        <div class="perf-improve-item">
                            <div class="perf-improve-details">
                                <span class="perf-improve-subject">${item.category}</span>
                                <span class="perf-improve-name">${item.name}</span>
                                <span class="perf-improve-reason">Acurácia: ${accText} • Motivo: ${item.reason}</span>
                            </div>
                            <div class="perf-improve-badge ${badgeClass}" style="background: rgba(239, 68, 68, 0.1); color: var(--accent-red); font-size: 0.75rem; padding: 0.25rem 0.6rem; border-radius: 12px; font-weight: 700;">Prioridade: ${(item.priority_score * 100).toFixed(0)}</div>
                        </div>
                    `;
                }).join('');
            }
            
            // 4. Preenche histórico de questões
            const historyContainer = document.getElementById('perfHistoryContainer');
            if (data.history.length === 0) {
                historyContainer.innerHTML = `<p style="font-size: 0.85rem; color: var(--text-secondary); text-align: center; padding: 2rem 0;">Nenhuma questão no histórico ainda.</p>`;
            } else {
                historyContainer.innerHTML = data.history.map((h, idx) => {
                    const isCorrect = h.is_correct;
                    const date = new Date(h.timestamp).toLocaleString('pt-BR');
                    const chosenClass = isCorrect ? 'correct' : 'chosen';
                    
                    return `
                        <div class="perf-history-card">
                            <div class="perf-history-header">
                                <span class="badge" style="font-size:0.75rem; padding:0.25rem 0.6rem; border-radius:12px; font-weight:700; background:${isCorrect ? 'rgba(34,197,94,0.1)' : 'rgba(239,68,68,0.1)'}; color:${isCorrect ? 'var(--accent-green)' : 'var(--accent-red)'};">
                                    ${isCorrect ? '✓ Correta' : '✗ Incorreta'}
                                </span>
                                <div class="perf-history-meta">
                                    <span>📚 ${h.subject}</span>
                                    <span>•</span>
                                    <span>${date}</span>
                                </div>
                            </div>
                            <div class="perf-history-qtext">
                                <strong>Tópico: ${h.topic_name}</strong><br>
                                ${h.question.text}
                            </div>
                            <div class="perf-history-opts">
                                <div class="perf-history-opt ${h.chosen_option === 'A' ? chosenClass : ''} ${h.question.correct_option === 'A' ? 'correct' : ''}"><strong>A)</strong> ${h.question.option_a}</div>
                                <div class="perf-history-opt ${h.chosen_option === 'B' ? chosenClass : ''} ${h.question.correct_option === 'B' ? 'correct' : ''}"><strong>B)</strong> ${h.question.option_b}</div>
                                <div class="perf-history-opt ${h.chosen_option === 'C' ? chosenClass : ''} ${h.question.correct_option === 'C' ? 'correct' : ''}"><strong>C)</strong> ${h.question.option_c}</div>
                                <div class="perf-history-opt ${h.chosen_option === 'D' ? chosenClass : ''} ${h.question.correct_option === 'D' ? 'correct' : ''}"><strong>D)</strong> ${h.question.option_d}</div>
                                <div class="perf-history-opt ${h.chosen_option === 'E' ? chosenClass : ''} ${h.question.correct_option === 'E' ? 'correct' : ''}"><strong>E)</strong> ${h.question.option_e}</div>
                            </div>
                            ${h.question.explanation ? `
                                <div class="perf-history-expl">
                                    <strong>Explicação:</strong> ${h.question.explanation}
                                </div>
                            ` : ''}
                        </div>
                    `;
                }).join('');
            }
        }
    } catch (e) {
        console.error("Erro ao buscar desempenho:", e);
    }
}

async function fetchAndRenderSchedule() {
    if (!activeGoalId) return;
    
    try {
        const res = await fetch(`/api/goals/${activeGoalId}/schedule`);
        if (res.ok) {
            const data = await res.json();
            renderScheduleTimeline(data.schedule, data.unscheduled);
        }
    } catch (e) {
        console.error("Erro ao buscar cronograma:", e);
        scheduleTimeline.innerHTML = `<div class="empty-state"><p>Erro ao carregar cronograma.</p></div>`;
    }
}

function renderScheduleTimeline(schedule, unscheduled) {
    const dayKeys = Object.keys(schedule).sort((a, b) => parseInt(a) - parseInt(b));
    
    if (dayKeys.length === 0) {
        scheduleTimeline.innerHTML = `
            <div class="empty-state" style="padding: 3rem 1.5rem; text-align: center;">
                <p style="margin-bottom: 1rem;">Nenhum cronograma gerado para esta meta.</p>
                <p style="font-size: 0.85rem; color: var(--text-secondary); margin-bottom: 1.5rem;">Defina a quantidade de horas e clique no botão acima para organizar suas matérias.</p>
            </div>
        `;
        return;
    }

    let timelineHtml = dayKeys.map(dayNum => {
        const dayTopics = schedule[dayNum];
        const totalHours = dayTopics.reduce((sum, t) => sum + (t.estimated_hours || 0), 0);
        
        const topicsHtml = dayTopics.map(topic => {
            const accuracyText = topic.exercises_done ? `${Math.round(topic.accuracy_rate * 100)}% acerto` : 'Sem exerc.';
            let accuracyClass = topic.exercises_done ? (topic.accuracy_rate >= 0.7 ? 'good' : 'bad') : '';

            return `
                <div class="schedule-topic-item">
                    <div class="schedule-topic-details">
                        <span class="schedule-topic-cat">${topic.category}</span>
                        <span class="schedule-topic-name">${topic.name}</span>
                    </div>
                    <div class="schedule-topic-time">
                        <span>⏱️ ${topic.estimated_hours}h</span>
                        <span class="accuracy-badge ${accuracyClass}" style="margin-left: 0.5rem; font-size: 0.75rem; padding: 0.2rem 0.5rem;">${accuracyText}</span>
                    </div>
                    <div class="topic-status-group" style="justify-content: flex-end;">
                        <div class="status-checkbox ${topic.theory_read ? 'checked' : ''}" 
                             onclick="toggleTopicField(${topic.id}, 'theory_read', ${topic.theory_read})">
                            📖 Teoria
                        </div>
                        <div class="status-checkbox ${topic.reviewed ? 'checked' : ''}" 
                             onclick="toggleTopicField(${topic.id}, 'reviewed', ${topic.reviewed})">
                            🔁 Revisão
                        </div>
                        <button class="btn-primary-sm" style="background: linear-gradient(135deg, #a855f7 0%, #7e22ce 100%);" 
                                onclick="openExerciseSimulator(${topic.id})">
                            📝 Praticar
                        </button>
                    </div>
                </div>
            `;
        }).join('');

        return `
            <div class="schedule-day-card">
                <div class="schedule-day-header">
                    <span class="schedule-day-title">📅 Dia ${dayNum}</span>
                    <span class="schedule-day-hours">${totalHours} horas estimadas</span>
                </div>
                <div class="schedule-day-topics">
                    ${topicsHtml}
                </div>
            </div>
        `;
    }).join('');
    
    if (unscheduled && unscheduled.length > 0) {
        const unscheduledHtml = unscheduled.map(topic => `
            <div class="schedule-topic-item" style="border-left: 3px solid var(--text-muted);">
                <div class="schedule-topic-details">
                    <span class="schedule-topic-cat">${topic.category}</span>
                    <span class="schedule-topic-name">${topic.name}</span>
                </div>
                <div class="schedule-topic-time">
                    <span>⏱️ ${topic.estimated_hours}h</span>
                </div>
                <div class="topic-status-group" style="justify-content: flex-end;">
                    <button class="btn-primary-sm" onclick="openExerciseSimulator(${topic.id})">📝 Praticar</button>
                </div>
            </div>
        `).join('');
        
        timelineHtml += `
            <div class="schedule-day-card" style="border-left-color: var(--text-muted); opacity: 0.85;">
                <div class="schedule-day-header">
                    <span class="schedule-day-title">❓ Assuntos Não Agendados</span>
                    <span class="schedule-day-hours" style="background: rgba(255,255,255,0.05); color: var(--text-secondary);">${unscheduled.length} tópicos</span>
                </div>
                <div class="schedule-day-topics">
                    ${unscheduledHtml}
                </div>
            </div>
        `;
    }

    scheduleTimeline.innerHTML = timelineHtml;
}

async function generateOrUpdateSchedule() {
    if (!activeGoalId) return;
    
    const dailyHoursInput = document.getElementById('inputDailyHours');
    const dailyHours = parseFloat(dailyHoursInput.value);
    
    if (isNaN(dailyHours) || dailyHours <= 0) {
        alert("Por favor, digite um valor válido de horas diárias (ex: 2 ou 3.5).");
        return;
    }

    const formData = new FormData();
    formData.append('daily_hours', dailyHours);

    try {
        const res = await fetch(`/api/goals/${activeGoalId}/schedule`, {
            method: 'POST',
            body: formData
        });

        if (res.ok) {
            await showScheduleView();
            const topicsRes = await fetch(`/api/goals/${activeGoalId}/topics`);
            if (topicsRes.ok) {
                activeTopics = await topicsRes.json();
                calculateRecommendedHours();
            }
        } else {
            const err = await res.json();
            alert(`Erro ao gerar cronograma: ${err.detail || 'Erro desconhecido'}`);
        }
    } catch (e) {
        console.error("Erro ao gerar cronograma:", e);
        alert("Ocorreu uma falha ao gerar o cronograma.");
    }
}

async function saveExamDateAndRecalculate() {
    if (!activeGoalId) return;
    
    const inputExamDate = document.getElementById('inputExamDate');
    const examDateVal = inputExamDate.value;
    
    const formData = new FormData();
    formData.append('exam_date', examDateVal);
    
    try {
        const res = await fetch(`/api/goals/${activeGoalId}/config`, {
            method: 'PUT',
            body: formData
        });
        
        if (res.ok) {
            const updatedGoal = await res.json();
            const index = goals.findIndex(g => g.id === activeGoalId);
            if (index !== -1) {
                goals[index] = { ...goals[index], exam_date: updatedGoal.exam_date };
            }
            calculateRecommendedHours();
        }
    } catch (e) {
        console.error("Erro ao salvar data da prova:", e);
    }
}

function calculateRecommendedHours() {
    const inputExamDate = document.getElementById('inputExamDate');
    const recommendationCard = document.getElementById('examRecommendationCard');
    const recommendationMessage = document.getElementById('recommendationMessage');
    const btnApply = document.getElementById('btnApplyRecommendation');
    
    if (!inputExamDate || !recommendationCard) return;
    
    const examDateVal = inputExamDate.value;
    if (!examDateVal) {
        recommendationCard.style.display = "none";
        return;
    }
    
    const today = new Date();
    today.setHours(0, 0, 0, 0);
    
    const examDate = new Date(examDateVal + "T00:00:00");
    
    const diffTime = examDate.getTime() - today.getTime();
    const diffDays = Math.ceil(diffTime / (1000 * 60 * 60 * 24));
    
    recommendationCard.style.display = "flex";
    
    if (diffDays <= 0) {
        recommendationMessage.innerHTML = "⚠️ A data da prova informada deve ser posterior ao dia de hoje!";
        btnApply.style.display = "none";
        return;
    }
    
    const totalHours = activeTopics.reduce((sum, t) => sum + (t.estimated_hours || 0), 0);
    
    if (totalHours === 0) {
        recommendationMessage.innerHTML = `Faltam <strong>${diffDays} dias</strong> para a sua prova, mas nenhum edital foi carregado ainda.`;
        btnApply.style.display = "none";
        return;
    }
    
    const recommendedHours = (totalHours / diffDays).toFixed(1);
    
    recommendationMessage.innerHTML = `Faltam <strong>${diffDays} dias</strong> para sua prova. Para estudar todo o edital (<strong>${totalHours.toFixed(1)}h</strong>), você precisará estudar cerca de <strong>${recommendedHours} horas por dia</strong>.`;
    btnApply.style.display = "inline-block";
    btnApply.setAttribute('data-rec-hours', recommendedHours);
}

function applyRecommendedHours() {
    const btnApply = document.getElementById('btnApplyRecommendation');
    const recHours = parseFloat(btnApply.getAttribute('data-rec-hours'));
    
    if (isNaN(recHours) || recHours <= 0) return;
    
    const dailyHoursInput = document.getElementById('inputDailyHours');
    if (dailyHoursInput) {
        dailyHoursInput.value = recHours;
        generateOrUpdateSchedule();
    }
}

// RENDER ROADMAP TOPICS
function setRoadmapMode(mode) {
    roadmapViewMode = mode;
    
    const btnPriority = document.getElementById('btnViewPriority');
    const btnSubject = document.getElementById('btnViewSubject');
    
    if (btnPriority && btnSubject) {
        if (mode === 'priority') {
            btnPriority.classList.add('active');
            btnSubject.classList.remove('active');
        } else {
            btnPriority.classList.remove('active');
            btnSubject.classList.add('active');
        }
    }
    
    renderRoadmapTopics();
}

function renderRoadmapTopics() {
    try {
        const container = document.getElementById('topicsContainer');
        if (!container) {
            alert("Erro: Elemento topicsContainer não encontrado no HTML.");
            return;
        }
        if (activeTopics.length === 0) {
            container.innerHTML = `<div class="empty-state"><p>Nenhum tópico carregado para esta meta.</p></div>`;
            return;
        }

        if (roadmapViewMode === 'priority') {
            container.innerHTML = activeTopics.map(topic => renderSingleTopicCardHtml(topic)).join('');
        } else {
            // Agrupa por matéria
            const grouped = {};
            activeTopics.forEach(topic => {
                if (!grouped[topic.category]) {
                    grouped[topic.category] = [];
                }
                grouped[topic.category].push(topic);
            });

            const sortedCategories = Object.keys(grouped).sort();
            
            container.innerHTML = sortedCategories.map(cat => {
                const catTopics = grouped[cat];
                const cardsHtml = catTopics.map(topic => renderSingleTopicCardHtml(topic)).join('');
                return `
                    <div class="subject-group-wrapper">
                        <div class="subject-group-header">
                            <span>📚 ${cat}</span>
                            <span style="font-size: 0.75rem; background: rgba(255,255,255,0.05); padding: 0.2rem 0.5rem; border-radius: 12px; color: var(--text-secondary); font-weight: 500;">${catTopics.length} assuntos</span>
                        </div>
                        <div class="subject-group-cards" style="display: flex; flex-direction: column; gap: 0.75rem;">
                            ${cardsHtml}
                        </div>
                    </div>
                `;
            }).join('');
        }
    } catch (e) {
        alert(`Erro de renderização do Roteiro: ${e.message}`);
        console.error(e);
    }
}

function renderSingleTopicCardHtml(topic) {
    try {
        let priorityClass = 'low';
        let priorityLabel = 'Baixa';
        
        if (topic.priority_score >= 0.08) {
            priorityClass = 'high';
            priorityLabel = 'Alta';
        } else if (topic.priority_score >= 0.03) {
            priorityClass = 'medium';
            priorityLabel = 'Média';
        }
        
        const accuracyText = topic.exercises_done ? `${Math.round(topic.accuracy_rate * 100)}% de acerto` : 'Sem exercícios';
        let accuracyClass = '';
        if (topic.exercises_done) {
            accuracyClass = topic.accuracy_rate >= 0.7 ? 'good' : 'bad';
        }

        return `
            <div class="topic-card">
                <div class="topic-priority-bar ${priorityClass}" title="Prioridade ${priorityLabel}"></div>
                <div class="topic-details">
                    <span class="topic-subject">${topic.category}</span>
                    <span class="topic-title">${topic.name}</span>
                </div>
                <div class="topic-indicators" style="display: flex; align-items: center; gap: 0.5rem;">
                    <span class="accuracy-badge ${accuracyClass}">${accuracyText}</span>
                    <div class="topic-card-actions" style="display: flex; gap: 0.25rem;">
                        <button class="btn-card-action btn-card-edit" onclick="openEditTopicModal(${topic.id}, event)" title="Editar Assunto" style="background:none; border:none; color:var(--text-secondary); cursor:pointer; font-size:0.85rem;">✏️</button>
                        <button class="btn-card-action btn-card-delete" onclick="deleteTopic(${topic.id}, event)" title="Excluir Assunto" style="background:none; border:none; color:var(--text-secondary); cursor:pointer; font-size:0.85rem;">🗑️</button>
                    </div>
                </div>
                <div class="topic-status-group">
                    <div class="status-checkbox ${topic.theory_read ? 'checked' : ''}" 
                         onclick="toggleTopicField(${topic.id}, 'theory_read', ${topic.theory_read})">
                        📖 Teoria
                    </div>
                    <div class="status-checkbox ${topic.reviewed ? 'checked' : ''}" 
                         onclick="toggleTopicField(${topic.id}, 'reviewed', ${topic.reviewed})">
                        🔁 Revisão
                    </div>
                    <button class="btn-primary-sm" style="background: linear-gradient(135deg, #a855f7 0%, #7e22ce 100%);" 
                            onclick="openExerciseSimulator(${topic.id})">
                        📝 Praticar
                    </button>
                </div>
            </div>
        `;
    } catch (e) {
        console.error("Erro ao renderizar cartão do tópico:", e, topic);
        return `<div class="topic-card error-card" style="padding:1rem; border:1px solid var(--accent-red); border-radius:12px; background:rgba(239,68,68,0.05); color:#fff;">
            <strong>Erro no cartão:</strong> ${topic ? topic.name : 'Tópico inválido'}
        </div>`;
    }
}

// TOGGLE STUDY STATUS (THEORY, REVIEW)
async function toggleTopicField(topicId, field, currentVal) {
    const formData = new FormData();
    formData.append(field, !currentVal);

    try {
        const res = await fetch(`/api/topics/${topicId}/status`, {
            method: 'PUT',
            body: formData
        });
        if (res.ok) {
            // Atualiza localmente
            const updatedTopic = await res.json();
            const index = activeTopics.findIndex(t => t.id === topicId);
            if (index !== -1) {
                activeTopics[index] = updatedTopic;
                renderRoadmapTopics();
                loadGlobalStats();
                
                // Se a visão de cronograma estiver ativa, atualiza ela também
                if (viewSchedule.classList.contains('active')) {
                    fetchAndRenderSchedule();
                }
            }
        }
    } catch (e) {
        console.error("Erro ao atualizar status do tópico:", e);
    }
}

// NEW GOAL MODAL
function showNewGoalModal() {
    newGoalModal.classList.add('active');
    document.getElementById('goalNameInput').focus();
}

function hideNewGoalModal() {
    newGoalModal.classList.remove('active');
}

async function handleCreateGoal(event) {
    event.preventDefault();
    const nameInput = document.getElementById('goalNameInput');
    const name = nameInput.value.strip ? nameInput.value.strip() : nameInput.value;
    if (!name) return;

    const formData = new FormData();
    formData.append('name', name);

    try {
        const res = await fetch('/api/goals', {
            method: 'POST',
            body: formData
        });
        if (res.ok) {
            const newGoal = await res.json();
            hideNewGoalModal();
            nameInput.value = '';
            
            // Recarrega lista e seleciona
            await loadGoalsList();
            selectGoal(newGoal.id);
            loadGlobalStats();
        }
    } catch (e) {
        console.error("Erro ao criar meta:", e);
    }
}

// DELETE GOAL
async function deleteCurrentGoal() {
    if (!activeGoalId) return;
    const confirmDelete = confirm("Tem certeza que deseja excluir esta meta de estudos? Todos os tópicos e histórico de exercícios serão perdidos permanentemente.");
    if (!confirmDelete) return;

    try {
        const res = await fetch(`/api/goals/${activeGoalId}`, {
            method: 'DELETE'
        });
        if (res.ok) {
            activeGoalId = null;
            await loadGoalsList();
            showWelcome();
            loadGlobalStats();
        }
    } catch (e) {
        console.error("Erro ao deletar meta:", e);
    }
}

// DROPZONE SETUP
function setupDropzone() {
    dropzone.addEventListener('click', () => pdfFileInput.click());
    
    pdfFileInput.addEventListener('change', () => {
        if (pdfFileInput.files.length > 0) {
            showSelectedFile(pdfFileInput.files[0].name);
        }
    });

    dropzone.addEventListener('dragover', (e) => {
        e.preventDefault();
        dropzone.classList.add('dragover');
    });

    dropzone.addEventListener('dragleave', () => {
        dropzone.classList.remove('dragover');
    });

    dropzone.addEventListener('drop', (e) => {
        e.preventDefault();
        dropzone.classList.remove('dragover');
        if (e.dataTransfer.files.length > 0) {
            pdfFileInput.files = e.dataTransfer.files;
            showSelectedFile(e.dataTransfer.files[0].name);
        }
    });
}

function showSelectedFile(name) {
    selectedFileName.innerText = `📄 ${name}`;
    selectedFileName.style.display = "block";
}

// HANDLE SYLLABUS PDF UPLOAD
async function handleUpload(event) {
    event.preventDefault();
    if (!activeGoalId) return;

    const file = pdfFileInput.files[0];
    if (!file) {
        alert("Por favor, selecione um edital em formato PDF.");
        return;
    }

    const statsText = document.getElementById('statsText').value;
    const targetSubjects = document.getElementById('targetSubjectsInput').value;

    const formData = new FormData();
    formData.append('file', file);
    formData.append('stats_text', statsText);
    formData.append('target_subjects_str', targetSubjects);

    // Loader UI
    const btnText = document.getElementById('btnUploadText');
    const btnLoader = document.getElementById('btnUploadLoader');
    const btnSubmit = document.getElementById('btnSubmitUpload');
    
    btnText.style.display = "none";
    btnLoader.style.display = "inline-block";
    btnSubmit.disabled = true;

    try {
        const res = await fetch(`/api/goals/${activeGoalId}/upload-pdf`, {
            method: 'POST',
            body: formData
        });

        if (res.ok) {
            // Sucesso! Atualiza os tópicos
            await selectGoal(activeGoalId);
            await loadGlobalStats();
            await loadGoalsList(); // atualiza contagem de tópicos no sidebar
        } else {
            const error = await res.json();
            alert(`Erro na análise: ${error.detail || 'Erro desconhecido'}`);
        }
    } catch (e) {
        console.error("Erro no envio:", e);
        alert("Ocorreu uma falha ao enviar o edital para processamento.");
    } finally {
        btnText.style.display = "inline-block";
        btnLoader.style.display = "none";
        btnSubmit.disabled = false;
    }
}

// --- EXERCISE SIMULATOR ---

async function openExerciseSimulator(topicId) {
    activeTopicIdForExercises = topicId;
    const topic = activeTopics.find(t => t.id === topicId);
    if (!topic) return;

    document.getElementById('exSubject').innerText = topic.category;
    document.getElementById('exTopic').innerText = topic.name;
    
    // Abre o Modal
    exerciseModal.classList.add('active');
    
    // Reseta tela
    document.getElementById('exQuestionText').innerText = "Gerando ou buscando questão inteligente para este tópico...";
    document.getElementById('exerciseForm').style.display = "none";
    document.getElementById('feedbackArea').style.display = "none";
    
    await generateNextQuestion();
}

async function generateNextQuestion() {
    if (!activeTopicIdForExercises) return;
    
    document.getElementById('exQuestionText').innerText = "Gerando ou buscando questão inteligente para este tópico...";
    document.getElementById('exerciseForm').style.display = "none";
    document.getElementById('feedbackArea').style.display = "none";
    document.getElementById('webQuestionsSection').style.display = "none";
    document.getElementById('btnSubmitAnswer').disabled = false;

    try {
        const res = await fetch(`/api/topics/${activeTopicIdForExercises}/exercise`, {
            method: 'POST'
        });
        
        if (res.ok) {
            activeQuestion = await res.json();
            
            // Popula opções
            document.getElementById('exQuestionText').innerText = activeQuestion.text;
            document.getElementById('optA').innerText = activeQuestion.options.A;
            document.getElementById('optB').innerText = activeQuestion.options.B;
            document.getElementById('optC').innerText = activeQuestion.options.C;
            document.getElementById('optD').innerText = activeQuestion.options.D;
            document.getElementById('optE').innerText = activeQuestion.options.E;
            
            // Limpa seleções anteriores
            const radios = document.getElementsByName('option');
            radios.forEach(r => {
                r.checked = false;
                r.closest('.option-item').style.borderColor = "";
                r.closest('.option-item').style.background = "";
            });
            
            // Mostra questões da web se houver
            const webSection = document.getElementById('webQuestionsSection');
            const webList = document.getElementById('webQuestionsList');
            if (activeQuestion.web_questions && activeQuestion.web_questions.length > 0) {
                webSection.style.display = "block";
                webList.innerHTML = activeQuestion.web_questions.map(wq => `
                    <div class="web-question-link-item" style="background: rgba(255,255,255,0.02); border: 1px solid var(--border-color); border-radius: 8px; padding: 0.75rem 1rem;">
                        <p style="font-size: 0.8rem; color: var(--text-secondary); line-height: 1.5; margin-bottom: 0.4rem;">${wq.snippet}</p>
                        <a href="${wq.url}" target="_blank" style="font-size: 0.75rem; color: var(--accent-blue); font-weight: 600; text-decoration: none; display: inline-flex; align-items: center; gap: 0.25rem;">
                            Ir para o site da questão ↗
                        </a>
                    </div>
                `).join('');
            } else {
                webSection.style.display = "none";
            }
            
            document.getElementById('exerciseForm').style.display = "flex";
        } else {
            document.getElementById('exQuestionText').innerText = "Não foi possível gerar exercícios para este tópico no momento. Verifique sua conexão.";
        }
    } catch (e) {
        console.error("Erro na geração de questão:", e);
        document.getElementById('exQuestionText').innerText = "Erro de conexão ao buscar questão.";
    }
}

async function handleSubmitAnswer(event) {
    event.preventDefault();
    if (!activeQuestion) return;

    const radios = document.getElementsByName('option');
    let selectedVal = null;
    radios.forEach(r => {
        if (r.checked) selectedVal = r.value;
    });

    if (!selectedVal) return;

    const formData = new FormData();
    formData.append('chosen_option', selectedVal);

    try {
        const res = await fetch(`/api/exercises/${activeQuestion.id}/submit`, {
            method: 'POST',
            body: formData
        });

        if (res.ok) {
            const result = await res.json();
            
            // Desabilita novas submissões
            document.getElementById('btnSubmitAnswer').disabled = true;
            document.getElementById('exerciseForm').style.display = "none";
            
            // Mostra Feedback
            const feedbackArea = document.getElementById('feedbackArea');
            const feedbackTitle = document.getElementById('feedbackTitle');
            const feedbackText = document.getElementById('feedbackText');
            
            feedbackArea.style.display = "flex";
            
            if (result.is_correct) {
                feedbackArea.className = "feedback-area correct";
                feedbackTitle.innerText = "🎉 Resposta Correta!";
            } else {
                feedbackArea.className = "feedback-area incorrect";
                feedbackTitle.innerText = `❌ Resposta Incorreta (Gabarito: ${result.correct_option})`;
            }
            
            feedbackText.innerHTML = `
                <p style="margin-bottom: 0.5rem;">Sua opção: <strong>${selectedVal}</strong>. Gabarito oficial: <strong>${result.correct_option}</strong>.</p>
                <p><strong>Explicação:</strong> ${result.explanation}</p>
            `;
            
            // Atualiza os dados locais do tópico e recalcula prioridade
            const topicIdx = activeTopics.findIndex(t => t.id === activeTopicIdForExercises);
            if (topicIdx !== -1) {
                activeTopics[topicIdx].accuracy_rate = result.new_accuracy_rate;
                activeTopics[topicIdx].priority_score = result.new_priority_score;
                activeTopics[topicIdx].exercises_done = true;
                
                // Re-ordena localmente por prioridade
                activeTopics.sort((a, b) => b.priority_score - a.priority_score);
            }
            
            loadGlobalStats();
        }
    } catch (e) {
        console.error("Erro ao enviar resposta:", e);
        alert("Falha de rede ao submeter resposta.");
    }
}

function closeExerciseModal() {
    exerciseModal.classList.remove('active');
    activeTopicIdForExercises = null;
    activeQuestion = null;
    
    // Atualiza a renderização com as novas prioridades imediatas no painel de estudos!
    renderRoadmapTopics();
    
    // Se a visão de cronograma estiver ativa, atualiza ela também
    if (viewSchedule.classList.contains('active')) {
        fetchAndRenderSchedule();
    }
}

// MODAL GESTÃO MANUAL DE TÓPICOS
function openAddTopicModal() {
    document.getElementById('modalTopicTitle').innerText = "Adicionar Novo Assunto";
    document.getElementById('modalTopicId').value = "";
    document.getElementById('topicNameInput').value = "";
    document.getElementById('topicHoursInput').value = "2.0";
    document.getElementById('topicWeightSelect').value = "0.15";
    document.getElementById('topicNewSubjectInput').value = "";
    
    const select = document.getElementById('topicSubjectSelect');
    const categories = [...new Set(activeTopics.map(t => t.category))].sort();
    
    let optionsHtml = categories.map(cat => `<option value="${cat}">${cat}</option>`).join('');
    optionsHtml += `<option value="__NEW__">Outra (Criar Nova)...</option>`;
    
    select.innerHTML = optionsHtml;
    
    if (categories.length > 0) {
        select.value = categories[0];
    } else {
        select.value = "__NEW__";
    }
    
    toggleNewSubjectInput();
    document.getElementById('modalAddEditTopic').style.display = "flex";
}

function openEditTopicModal(topicId, event) {
    if (event) event.stopPropagation();
    
    const topic = activeTopics.find(t => t.id === topicId);
    if (!topic) return;
    
    document.getElementById('modalTopicTitle').innerText = "Editar Assunto";
    document.getElementById('modalTopicId').value = topicId;
    document.getElementById('topicNameInput').value = topic.name;
    document.getElementById('topicHoursInput').value = topic.estimated_hours;
    
    // Tenta selecionar a incidência próxima do valor
    const weightVal = topic.frequency_weight;
    if (weightVal <= 0.05) {
        document.getElementById('topicWeightSelect').value = "0.05";
    } else if (weightVal >= 0.20) {
        document.getElementById('topicWeightSelect').value = "0.25";
    } else {
        document.getElementById('topicWeightSelect').value = "0.15";
    }
    
    document.getElementById('topicNewSubjectInput').value = "";
    
    const select = document.getElementById('topicSubjectSelect');
    const categories = [...new Set(activeTopics.map(t => t.category))].sort();
    
    // Certifica que a categoria atual do tópico está incluída na lista
    if (!categories.includes(topic.category)) {
        categories.push(topic.category);
        categories.sort();
    }
    
    let optionsHtml = categories.map(cat => `<option value="${cat}">${cat}</option>`).join('');
    optionsHtml += `<option value="__NEW__">Outra (Criar Nova)...</option>`;
    
    select.innerHTML = optionsHtml;
    select.value = topic.category;
    
    toggleNewSubjectInput();
    document.getElementById('modalAddEditTopic').style.display = "flex";
}

function closeAddTopicModal() {
    document.getElementById('modalAddEditTopic').style.display = "none";
}

function toggleNewSubjectInput() {
    const select = document.getElementById('topicSubjectSelect');
    const groupNewSubject = document.getElementById('groupNewSubject');
    
    if (select.value === "__NEW__") {
        groupNewSubject.style.display = "flex";
        document.getElementById('topicNewSubjectInput').required = true;
    } else {
        groupNewSubject.style.display = "none";
        document.getElementById('topicNewSubjectInput').required = false;
    }
}

async function saveTopicForm(event) {
    event.preventDefault();
    if (!activeGoalId) return;
    
    const topicId = document.getElementById('modalTopicId').value;
    const name = document.getElementById('topicNameInput').value.trim();
    const subjectSelect = document.getElementById('topicSubjectSelect').value;
    const newSubject = document.getElementById('topicNewSubjectInput').value.trim();
    const hours = parseFloat(document.getElementById('topicHoursInput').value);
    const weight = parseFloat(document.getElementById('topicWeightSelect').value);
    
    const category = (subjectSelect === "__NEW__") ? newSubject : subjectSelect;
    
    if (!category) {
        alert("Por favor, selecione ou digite o nome da matéria.");
        return;
    }
    
    const formData = new FormData();
    formData.append('name', name);
    formData.append('category', category);
    formData.append('estimated_hours', hours);
    formData.append('frequency_weight', weight);
    
    try {
        let res;
        if (!topicId) {
            // Criação
            res = await fetch(`/api/goals/${activeGoalId}/topics`, {
                method: 'POST',
                body: formData
            });
        } else {
            // Edição
            res = await fetch(`/api/topics/${topicId}`, {
                method: 'PUT',
                body: formData
            });
        }
        
        if (res.ok) {
            closeAddTopicModal();
            // Recarrega tópicos
            const topicsRes = await fetch(`/api/goals/${activeGoalId}/topics`);
            if (topicsRes.ok) {
                activeTopics = await topicsRes.json();
                renderRoadmapTopics();
                
                // Se o cronograma estiver ativo, atualiza
                if (viewSchedule.classList.contains('active')) {
                    fetchAndRenderSchedule();
                }
                loadGlobalStats();
            }
        } else {
            const err = await res.json();
            alert(`Erro ao salvar assunto: ${err.detail || 'Erro desconhecido'}`);
        }
    } catch (e) {
        console.error("Erro ao salvar assunto:", e);
        alert("Ocorreu uma falha ao salvar o assunto.");
    }
}

async function deleteTopic(topicId, event) {
    if (event) event.stopPropagation();
    
    if (!confirm("Tem certeza de que deseja excluir este assunto? Todo o histórico de acertos e cronograma deste assunto será apagado.")) {
        return;
    }
    
    try {
        const res = await fetch(`/api/topics/${topicId}`, {
            method: 'DELETE'
        });
        
        if (res.ok) {
            // Recarrega tópicos
            const topicsRes = await fetch(`/api/goals/${activeGoalId}/topics`);
            if (topicsRes.ok) {
                activeTopics = await topicsRes.json();
                renderRoadmapTopics();
                
                // Se o cronograma estiver ativo, atualiza
                if (viewSchedule.classList.contains('active')) {
                    fetchAndRenderSchedule();
                }
                loadGlobalStats();
            }
        } else {
            const err = await res.json();
            alert(`Erro ao excluir assunto: ${err.detail || 'Erro desconhecido'}`);
        }
    } catch (e) {
        console.error("Erro ao excluir assunto:", e);
        alert("Ocorreu uma falha ao excluir o assunto.");
    }
}

// BATCH IMPORT & ONLINE CONTEST SEARCH LOGIC
function switchImportTab(tab) {
    const btnManual = document.getElementById('btnImportTabManual');
    const btnPdf = document.getElementById('btnImportTabPdf');
    const contentManual = document.getElementById('importContentManual');
    const contentPdf = document.getElementById('importContentPdf');

    if (tab === 'manual') {
        btnManual.classList.add('active');
        btnManual.style.background = 'var(--accent-blue)';
        btnManual.style.color = '#fff';
        btnPdf.classList.remove('active');
        btnPdf.style.background = 'transparent';
        btnPdf.style.color = 'var(--text-secondary)';
        
        contentManual.style.display = 'flex';
        contentPdf.style.display = 'none';
    } else {
        btnPdf.classList.add('active');
        btnPdf.style.background = 'var(--accent-blue)';
        btnPdf.style.color = '#fff';
        btnManual.classList.remove('active');
        btnManual.style.background = 'transparent';
        btnManual.style.color = 'var(--text-secondary)';
        
        contentPdf.style.display = 'flex';
        contentManual.style.display = 'none';
    }
}

async function fetchContestOnlineInfo() {
    if (!activeGoalId) {
        alert("Nenhuma meta ativa selecionada.");
        return;
    }
    
    const btnText = document.getElementById('btnSearchContestText');
    const btnLoader = document.getElementById('btnSearchContestLoader');
    const container = document.getElementById('contestOnlineInfoContainer');
    const content = document.getElementById('contestOnlineInfoContent');
    const btn = document.getElementById('btnSearchContest');

    btn.disabled = true;
    btnText.innerText = "Pesquisando na web...";
    btnLoader.style.display = 'inline-block';

    try {
        const res = await fetch(`/api/goals/${activeGoalId}/contest_info`);
        if (res.ok) {
            const data = await res.json();
            
            // Rendeza o Markdown usando marked.js
            if (typeof marked !== 'undefined') {
                content.innerHTML = marked.parse(data.info_markdown);
            } else {
                // Fallback básico se marked não carregou
                content.innerText = data.info_markdown;
            }
            
            container.style.display = 'flex';
        } else {
            alert(`Erro do servidor ao pesquisar: ${res.status}`);
        }
    } catch (e) {
        alert(`Falha de conexão ao pesquisar informações: ${e.message}`);
        console.error(e);
    } finally {
        btn.disabled = false;
        btnText.innerText = "🔍 Pesquisar Concurso via IA";
        btnLoader.style.display = 'none';
    }
}

async function handleBulkImport() {
    if (!activeGoalId) {
        alert("Nenhuma meta selecionada.");
        return;
    }

    const textInput = document.getElementById('bulkImportText');
    const text = textInput.value.trim();
    
    if (!text) {
        alert("Por favor, digite ou cole as matérias e assuntos antes de prosseguir.");
        return;
    }

    const formData = new FormData();
    formData.append('text', text);

    try {
        const res = await fetch(`/api/goals/${activeGoalId}/topics/bulk`, {
            method: 'POST',
            body: formData
        });

        if (res.ok) {
            const data = await res.json();
            alert(data.message || "Assuntos importados com sucesso!");
            textInput.value = "";
            
            // Recarrega meta e vai para o roteiro
            await selectGoal(activeGoalId);
        } else {
            const err = await res.json();
            alert(`Erro na importação: ${err.detail || 'Falha desconhecida'}`);
        }
    } catch (e) {
        alert(`Erro de conexão na importação: ${e.message}`);
        console.error(e);
    }
}

// --- SIMULADO SIMULATOR FUNCTIONS ---

function setupSimuladoConfigView() {
    // Esconde as sub-views ativas/resultado e mostra configuração
    document.getElementById('simuladoConfigArea').style.display = 'flex';
    document.getElementById('simuladoActiveArea').style.display = 'none';
    document.getElementById('simuladoResultArea').style.display = 'none';
    
    // Lista disciplinas únicas da meta
    const container = document.getElementById('simuladoSubjectsList');
    container.innerHTML = '';
    
    if (!activeTopics || activeTopics.length === 0) {
        container.innerHTML = `<p style="font-size:0.85rem; color:var(--text-muted); font-style:italic;">Nenhum assunto importado nesta meta ainda.</p>`;
        return;
    }
    
    const subjects = [...new Set(activeTopics.map(t => t.category))].sort();
    subjects.forEach((subj, idx) => {
        const div = document.createElement('div');
        div.style.display = 'flex';
        div.style.alignItems = 'center';
        div.style.gap = '0.5rem';
        div.innerHTML = `
            <input type="checkbox" id="simSubjCheck_${idx}" value="${subj}" checked style="width: 16px; height: 16px; cursor: pointer;">
            <label for="simSubjCheck_${idx}" style="cursor: pointer; font-size: 0.9rem; color: var(--text-primary); font-weight: 500;">${subj}</label>
        `;
        container.appendChild(div);
    });
}

async function startSimulado() {
    if (!activeGoalId) {
        alert("Nenhuma meta selecionada.");
        return;
    }
    
    // Obtém matérias marcadas
    const checkedBoxes = document.querySelectorAll('#simuladoSubjectsList input[type="checkbox"]:checked');
    const selectedSubjects = Array.from(checkedBoxes).map(cb => cb.value);
    
    if (selectedSubjects.length === 0) {
        alert("Por favor, selecione pelo menos uma matéria para o simulado.");
        return;
    }
    
    const numQuestions = parseInt(document.getElementById('simuladoNumQuestions').value, 10);
    const strategy = document.getElementById('simuladoStrategy').value;
    
    // Inicia chamada ao backend
    try {
        const res = await fetch(`/api/goals/${activeGoalId}/simulado/create`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                subjects: selectedSubjects,
                num_questions: numQuestions,
                strategy: strategy
            })
        });
        
        if (res.ok) {
            const data = await res.json();
            
            // Inicializa estado do simulado
            simuladoState.questions = data.questions;
            simuladoState.answers = {};
            simuladoState.currentIdx = 0;
            simuladoState.elapsedSeconds = 0;
            
            // Limpa timer anterior se houver
            if (simuladoState.timerInterval) {
                clearInterval(simuladoState.timerInterval);
            }
            
            // Inicia Timer
            const timerEl = document.getElementById('simuladoTimer');
            timerEl.innerText = "Tempo: 00:00";
            simuladoState.timerInterval = setInterval(() => {
                simuladoState.elapsedSeconds++;
                const mins = String(Math.floor(simuladoState.elapsedSeconds / 60)).padStart(2, '0');
                const secs = String(simuladoState.elapsedSeconds % 60).padStart(2, '0');
                timerEl.innerText = `Tempo: ${mins}:${secs}`;
            }, 1000);
            
            // Alterna visualizações
            document.getElementById('simuladoConfigArea').style.display = 'none';
            document.getElementById('simuladoActiveArea').style.display = 'grid';
            document.getElementById('simuladoResultArea').style.display = 'none';
            
            renderSimuladoQuestion();
        } else {
            const err = await res.json();
            alert(`Falha ao gerar simulado: ${err.detail || 'Erro no servidor'}`);
        }
    } catch (e) {
        alert(`Erro de conexão ao criar simulado: ${e.message}`);
        console.error(e);
    }
}

function renderSimuladoQuestion() {
    const q = simuladoState.questions[simuladoState.currentIdx];
    if (!q) return;
    
    // Atualiza indicadores e cabeçalho
    document.getElementById('simuladoQuestionIndicator').innerText = `Questão ${simuladoState.currentIdx + 1} de ${simuladoState.questions.length}`;
    document.getElementById('simuladoQuestionSubject').innerText = q.subject;
    document.getElementById('simuladoQuestionTopic').innerText = q.topic_name;
    document.getElementById('simuladoQuestionText').innerText = q.text;
    
    // Atualiza opções
    document.getElementById('simOptTextA').innerText = q.option_a;
    document.getElementById('simOptTextB').innerText = q.option_b;
    document.getElementById('simOptTextC').innerText = q.option_c;
    document.getElementById('simOptTextD').innerText = q.option_d;
    document.getElementById('simOptTextE').innerText = q.option_e;
    
    // Reseta visual das opções
    const optIds = ['A', 'B', 'C', 'D', 'E'];
    optIds.forEach(opt => {
        const item = document.getElementById(`simOpt${opt}`);
        item.classList.remove('selected');
        item.style.borderColor = 'var(--border-color)';
    });
    
    // Marca opção escolhida se houver
    const chosen = simuladoState.answers[q.id];
    if (chosen) {
        const chosenItem = document.getElementById(`simOpt${chosen}`);
        chosenItem.classList.add('selected');
        chosenItem.style.borderColor = 'var(--accent-blue)';
    }
    
    // Roda a grade lateral de círculos de navegação
    const navGrid = document.getElementById('simuladoNavGrid');
    navGrid.innerHTML = '';
    
    simuladoState.questions.forEach((question, idx) => {
        const btn = document.createElement('button');
        btn.style.width = '36px';
        btn.style.height = '36px';
        btn.style.borderRadius = '50%';
        btn.style.border = '2px solid var(--border-color)';
        btn.style.fontSize = '0.85rem';
        btn.style.fontWeight = '700';
        btn.style.cursor = 'pointer';
        btn.style.display = 'flex';
        btn.style.alignItems = 'center';
        btn.style.justifyContent = 'center';
        btn.innerText = idx + 1;
        
        // Estilos dependendo se respondida, selecionada ou padrão
        const isCurrent = idx === simuladoState.currentIdx;
        const isAnswered = simuladoState.answers[question.id] !== undefined;
        
        if (isCurrent) {
            btn.style.borderColor = 'var(--accent-blue)';
            btn.style.background = 'rgba(37, 99, 235, 0.08)';
            btn.style.color = 'var(--accent-blue)';
        } else if (isAnswered) {
            btn.style.borderColor = 'var(--accent-blue)';
            btn.style.background = 'var(--accent-blue)';
            btn.style.color = '#ffffff';
        } else {
            btn.style.background = 'transparent';
            btn.style.color = 'var(--text-secondary)';
        }
        
        btn.onclick = () => {
            simuladoState.currentIdx = idx;
            renderSimuladoQuestion();
        };
        navGrid.appendChild(btn);
    });
}

function selectSimuladoOption(option) {
    const q = simuladoState.questions[simuladoState.currentIdx];
    if (!q) return;
    
    // Registra a resposta localmente
    simuladoState.answers[q.id] = option;
    
    // Re-renderiza a questão atual para atualizar o design de seleção instantaneamente
    renderSimuladoQuestion();
}

function prevSimuladoQuestion() {
    if (simuladoState.currentIdx > 0) {
        simuladoState.currentIdx--;
        renderSimuladoQuestion();
    }
}

function nextSimuladoQuestion() {
    if (simuladoState.currentIdx < simuladoState.questions.length - 1) {
        simuladoState.currentIdx++;
        renderSimuladoQuestion();
    }
}

async function finishSimulado() {
    const totalQ = simuladoState.questions.length;
    const answeredCount = Object.keys(simuladoState.answers).length;
    
    let confirmMsg = `Deseja realmente entregar o simulado?`;
    if (answeredCount < totalQ) {
        confirmMsg = `Você respondeu apenas ${answeredCount} de ${totalQ} questões. Deseja entregar assim mesmo?`;
    }
    
    if (!confirm(confirmMsg)) return;
    
    // Prepara as respostas estruturadas para o backend
    const answersPayload = simuladoState.questions.map(q => {
        return {
            question_id: q.id,
            chosen_option: simuladoState.answers[q.id] || "" // envia string vazia se não respondida
        };
    });
    
    try {
        const res = await fetch(`/api/goals/${activeGoalId}/simulado/submit`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ answers: answersPayload })
        });
        
        if (res.ok) {
            const data = await res.json();
            
            // Para o Timer
            if (simuladoState.timerInterval) {
                clearInterval(simuladoState.timerInterval);
            }
            
            // Preenche card de resultados
            document.getElementById('simResultScore').innerText = `${data.correct_answers} / ${data.total_questions}`;
            document.getElementById('simResultAccuracy').innerText = `${Math.round(data.accuracy * 100)}%`;
            
            // Rendeza as respostas e explicações de revisão
            const container = document.getElementById('simuladoQuestionsReviewContainer');
            container.innerHTML = '';
            
            data.results.forEach((r, idx) => {
                const card = document.createElement('div');
                card.style.border = '1px solid var(--border-color)';
                card.style.borderRadius = '14px';
                card.style.padding = '1.25rem';
                card.style.background = 'var(--bg-dark)';
                card.style.display = 'flex';
                card.style.flexDirection = 'column';
                card.style.gap = '0.75rem';
                
                // Cabeçalho da questão revisada
                const header = document.createElement('div');
                header.style.display = 'flex';
                header.style.justifyContent = 'space-between';
                header.style.alignItems = 'center';
                header.style.borderBottom = '1px solid var(--border-color)';
                header.style.paddingBottom = '0.5rem';
                
                const indicator = document.createElement('span');
                indicator.style.fontWeight = '700';
                indicator.style.fontSize = '0.9rem';
                indicator.style.color = 'var(--text-primary)';
                indicator.innerText = `Questão ${idx + 1} (${r.subject})`;
                
                const badge = document.createElement('span');
                badge.style.padding = '0.2rem 0.6rem';
                badge.style.borderRadius = '6px';
                badge.style.fontSize = '0.75rem';
                badge.style.fontWeight = '700';
                if (r.is_correct) {
                    badge.style.background = 'rgba(16, 185, 129, 0.1)';
                    badge.style.color = '#10b981';
                    badge.innerText = '✔️ Correta';
                } else {
                    badge.style.background = 'rgba(239, 68, 68, 0.1)';
                    badge.style.color = '#ef4444';
                    badge.innerText = r.chosen_option ? '❌ Incorreta' : '⚪ Não Respondida';
                }
                
                header.appendChild(indicator);
                header.appendChild(badge);
                card.appendChild(header);
                
                // Enunciado
                const text = document.createElement('div');
                text.style.fontSize = '0.9rem';
                text.style.color = 'var(--text-primary)';
                text.style.lineHeight = '1.5';
                text.style.whiteSpace = 'pre-wrap';
                text.innerText = r.text;
                card.appendChild(text);
                
                // Opções
                const optionsDiv = document.createElement('div');
                optionsDiv.style.display = 'flex';
                optionsDiv.style.flexDirection = 'column';
                optionsDiv.style.gap = '0.5rem';
                
                const optLetters = ['A', 'B', 'C', 'D', 'E'];
                optLetters.forEach(letter => {
                    const optText = r.options[letter];
                    if (!optText) return;
                    
                    const optRow = document.createElement('div');
                    optRow.style.display = 'flex';
                    optRow.style.alignItems = 'center';
                    optRow.style.gap = '0.75rem';
                    optRow.style.padding = '0.5rem 0.75rem';
                    optRow.style.borderRadius = '8px';
                    optRow.style.border = '1px solid var(--border-color)';
                    optRow.style.fontSize = '0.85rem';
                    
                    // Colore a linha da opção dependendo se foi a escolhida e se está certa/errada
                    const wasChosen = r.chosen_option === letter;
                    const isCorrectOpt = r.correct_option === letter;
                    
                    if (isCorrectOpt) {
                        optRow.style.background = 'rgba(16, 185, 129, 0.08)';
                        optRow.style.borderColor = '#10b981';
                        optRow.style.color = '#10b981';
                        optRow.style.fontWeight = '600';
                    } else if (wasChosen) {
                        optRow.style.background = 'rgba(239, 68, 68, 0.08)';
                        optRow.style.borderColor = '#ef4444';
                        optRow.style.color = '#ef4444';
                    } else {
                        optRow.style.background = '#ffffff';
                        optRow.style.color = 'var(--text-secondary)';
                    }
                    
                    optRow.innerHTML = `
                        <strong style="width: 20px;">${letter})</strong>
                        <span>${optText}</span>
                    `;
                    optionsDiv.appendChild(optRow);
                });
                card.appendChild(optionsDiv);
                
                // Explicação
                if (r.explanation) {
                    const expBox = document.createElement('div');
                    expBox.className = 'explanation-box';
                    expBox.style.marginTop = '0.5rem';
                    expBox.style.padding = '0.75rem 1rem';
                    expBox.style.borderRadius = '8px';
                    expBox.style.background = '#ffffff';
                    expBox.style.borderLeft = '4px solid var(--accent-blue)';
                    expBox.style.fontSize = '0.85rem';
                    expBox.style.lineHeight = '1.5';
                    expBox.innerHTML = `<strong>💡 Explicação:</strong> ${r.explanation}`;
                    card.appendChild(expBox);
                }
                
                container.appendChild(card);
            });
            
            // Alterna visualizações
            document.getElementById('simuladoConfigArea').style.display = 'none';
            document.getElementById('simuladoActiveArea').style.display = 'none';
            document.getElementById('simuladoResultArea').style.display = 'flex';
            
            // Rola a página para o topo dos resultados
            viewSimulado.scrollTop = 0;
            
            // Atualiza a lista geral de tópicos local para recalcular o Roadmap
            if (activeGoalId) {
                const topicsRes = await fetch(`/api/goals/${activeGoalId}/topics`);
                if (topicsRes.ok) {
                    activeTopics = await topicsRes.json();
                }
            }
        } else {
            const err = await res.json();
            alert(`Erro ao entregar simulado: ${err.detail || 'Falha desconhecida'}`);
        }
    } catch (e) {
        alert(`Erro de conexão ao enviar simulado: ${e.message}`);
        console.error(e);
    }
}

function restartSimuladoConfig() {
    // Limpa estado anterior
    simuladoState.questions = [];
    simuladoState.answers = {};
    simuladoState.currentIdx = 0;
    simuladoState.elapsedSeconds = 0;
    
    if (simuladoState.timerInterval) {
        clearInterval(simuladoState.timerInterval);
    }
    
    setupSimuladoConfigView();
}
