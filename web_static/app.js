const state = {
  sessionId: null,
  busy: false,
  summary: null,
  recommendedTopic: "",
};

const PROGRESS_KEY = "satPracticeAgentProgress.v1";

const els = {
  paperCount: document.querySelector("#paperCount"),
  questionCount: document.querySelector("#questionCount"),
  paperList: document.querySelector("#paperList"),
  topicSelect: document.querySelector("#topicSelect"),
  countInput: document.querySelector("#countInput"),
  allInput: document.querySelector("#allInput"),
  uploadForm: document.querySelector("#uploadForm"),
  paperUpload: document.querySelector("#paperUpload"),
  fetchOfficialBtn: document.querySelector("#fetchOfficialBtn"),
  startBtn: document.querySelector("#startBtn"),
  reloadBtn: document.querySelector("#reloadBtn"),
  newQuizBtn: document.querySelector("#newQuizBtn"),
  continueBtn: document.querySelector("#continueBtn"),
  practiceRecommendedBtn: document.querySelector("#practiceRecommendedBtn"),
  resetProgressBtn: document.querySelector("#resetProgressBtn"),
  readinessScore: document.querySelector("#readinessScore"),
  readinessMeta: document.querySelector("#readinessMeta"),
  answeredTotal: document.querySelector("#answeredTotal"),
  recommendedTopic: document.querySelector("#recommendedTopic"),
  masteryList: document.querySelector("#masteryList"),
  sessionMeta: document.querySelector("#sessionMeta"),
  statusDot: document.querySelector("#statusDot"),
  emptyState: document.querySelector("#emptyState"),
  questionCard: document.querySelector("#questionCard"),
  scoreCard: document.querySelector("#scoreCard"),
  scoreTitle: document.querySelector("#scoreTitle"),
  progressText: document.querySelector("#progressText"),
  topicBadge: document.querySelector("#topicBadge"),
  sourceText: document.querySelector("#sourceText"),
  questionFigure: document.querySelector("#questionFigure"),
  questionImage: document.querySelector("#questionImage"),
  promptText: document.querySelector("#promptText"),
  choices: document.querySelector("#choices"),
  feedback: document.querySelector("#feedback"),
  scoreList: document.querySelector("#scoreList"),
};

async function api(path, options = {}) {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const data = await response.json();
  if (!response.ok) {
    throw new Error(data.error || "Request failed");
  }
  return data;
}

async function loadSummary(reload = false) {
  setStatus(reload ? "Reloading" : "Ready");
  const summary = await api(reload ? "/api/reload" : "/api/summary");
  renderSummary(summary);
  setStatus("Ready");
}

async function uploadPapers() {
  const files = Array.from(els.paperUpload.files || []);
  if (!files.length) return;

  setStatus("Uploading");
  const form = new FormData();
  files.forEach((file) => form.append("papers", file));

  try {
    const response = await fetch("/api/upload", {
      method: "POST",
      body: form,
    });
    const summary = await response.json();
    if (!response.ok) {
      throw new Error(summary.error || "Upload failed");
    }
    renderSummary(summary);
    resetHome();
    els.sessionMeta.textContent = `${summary.uploaded.length} file(s) uploaded. Choose a quiz.`;
    setStatus("Ready");
  } catch (error) {
    showError(error.message);
  } finally {
    els.paperUpload.value = "";
  }
}

async function fetchOfficialPapers() {
  if (state.busy) return;
  state.busy = true;
  els.fetchOfficialBtn.disabled = true;
  setStatus("Fetching");
  els.sessionMeta.textContent = "Fetching official files and updating the local cache. You can keep this tab open.";

  try {
    const summary = await api("/api/fetch-official", {
      method: "POST",
      body: JSON.stringify({}),
    });
    renderSummary(summary);
    resetHome();
    const fetch = summary.fetch;
    els.sessionMeta.textContent =
      `${fetch.downloaded.length} downloaded, ${fetch.skipped.length} already present from College Board.`;
    setStatus("Ready");
  } catch (error) {
    showError(error.message);
  } finally {
    state.busy = false;
    els.fetchOfficialBtn.disabled = false;
  }
}

function renderSummary(summary) {
  state.summary = summary;
  els.paperCount.textContent = summary.paperCount;
  els.questionCount.textContent = summary.questionCount;
  els.paperList.innerHTML = "";
  els.topicSelect.innerHTML = '<option value="">All topics</option>';

  summary.papers.forEach((paper) => {
    const item = document.createElement("article");
    item.className = "paper-item";
    item.innerHTML = `
      <span class="paper-name"></span>
      <p class="paper-meta">${paper.questions} questions • ${paper.graded} graded</p>
    `;
    item.querySelector(".paper-name").textContent = paper.source;
    els.paperList.append(item);
  });

  summary.topics.forEach((topic) => {
    const option = document.createElement("option");
    option.value = topic.topic;
    option.textContent = `${topic.topic} (${topic.questions})`;
    els.topicSelect.append(option);
  });
  renderPrepDashboard();
}

async function startQuiz() {
  if (state.busy) return;
  state.busy = true;
  setStatus("Starting");
  clearFeedback();

  try {
    const payload = {
      topic: els.topicSelect.value,
      count: Number(els.countInput.value || 20),
      all: els.allInput.checked,
    };
    const session = await api("/api/start", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    state.sessionId = session.sessionId;
    renderQuestion(session);
    setStatus("In progress");
  } catch (error) {
    showError(error.message);
  } finally {
    state.busy = false;
  }
}

async function submitAnswer(answer) {
  if (state.busy || !state.sessionId) return;
  state.busy = true;
  setChoicesEnabled(false);

  try {
    const session = await api("/api/answer", {
      method: "POST",
      body: JSON.stringify({ sessionId: state.sessionId, answer }),
    });
    renderFeedback(session.lastResult);

    window.setTimeout(() => {
      if (session.checkpoint) {
        renderCheckpoint(session);
      } else if (session.done) {
        renderScores(session);
      } else {
        renderQuestion(session);
      }
      state.busy = false;
      setChoicesEnabled(true);
    }, 650);
  } catch (error) {
    showError(error.message);
    state.busy = false;
    setChoicesEnabled(true);
  }
}

async function continueQuiz() {
  if (state.busy || !state.sessionId) return;
  state.busy = true;
  setStatus("Continuing");

  try {
    const session = await api("/api/continue", {
      method: "POST",
      body: JSON.stringify({ sessionId: state.sessionId }),
    });
    if (session.done) {
      renderScores(session);
    } else {
      renderQuestion(session);
      setStatus("In progress");
    }
  } catch (error) {
    showError(error.message);
  } finally {
    state.busy = false;
  }
}

function renderQuestion(session) {
  els.emptyState.classList.add("hidden");
  els.scoreCard.classList.add("hidden");
  els.questionCard.classList.remove("hidden");
  clearFeedback();

  const question = session.question;
  const blockQuestionNumber = session.blockAnswered + 1;
  els.sessionMeta.textContent =
    `${session.blockTopic} block • ${blockQuestionNumber} of ${session.blockSize} • ${session.answered + 1} of ${session.total} total`;
  els.progressText.textContent = `${session.blockTopic}: ${blockQuestionNumber} of ${session.blockSize}`;
  els.topicBadge.textContent = question.topic;
  els.sourceText.textContent = question.page ? `${question.source} • page ${question.page}` : question.source;
  if (question.image) {
    els.questionImage.src = question.image;
    els.questionFigure.classList.remove("hidden");
  } else {
    els.questionImage.removeAttribute("src");
    els.questionFigure.classList.add("hidden");
  }
  els.promptText.textContent = question.prompt;
  els.choices.innerHTML = "";

  Object.keys(question.choices)
    .sort()
    .forEach((label) => {
      const button = document.createElement("button");
      button.className = "choice-button";
      button.type = "button";
      button.innerHTML = `
        <span class="choice-label">${label}</span>
        <span class="choice-text"></span>
      `;
      button.querySelector(".choice-text").textContent = question.choices[label];
      button.addEventListener("click", () => submitAnswer(label));
      els.choices.append(button);
    });
}

function renderCheckpoint(session) {
  const checkpoint = session.checkpoint;
  els.questionCard.classList.add("hidden");
  els.emptyState.classList.add("hidden");
  els.scoreCard.classList.remove("hidden");
  els.continueBtn.classList.toggle("hidden", !checkpoint.hasNext);
  els.scoreTitle.textContent = `${checkpoint.topic} Grade`;
  els.sessionMeta.textContent = `${checkpoint.topic} block complete • ${checkpoint.answered} questions`;
  setStatus(checkpoint.hasNext ? "Topic graded" : "Complete");
  renderScoreRows(checkpoint.scores);
  saveProgress(checkpoint.scores, `${checkpoint.topic} block`);
  renderPrepDashboard();
}

function renderFeedback(result) {
  els.feedback.classList.remove("hidden", "good", "bad", "warn");
  if (result.correct === null) {
    els.feedback.textContent = "Saved. This question has no answer key.";
    els.feedback.classList.add("warn");
  } else if (result.correct) {
    els.feedback.textContent = "Correct.";
    els.feedback.classList.add("good");
  } else {
    els.feedback.textContent = `Incorrect. Correct answer: ${result.correctAnswer}.`;
    els.feedback.classList.add("bad");
  }
}

function renderScores(session) {
  els.questionCard.classList.add("hidden");
  els.emptyState.classList.add("hidden");
  els.scoreCard.classList.remove("hidden");
  els.continueBtn.classList.add("hidden");
  els.scoreTitle.textContent = "Final Topic Scores";
  els.sessionMeta.textContent = `${session.answered} questions completed`;
  setStatus("Complete");
  renderScoreRows(session.scores);
  saveProgress(session.scores, "Final session");
  renderPrepDashboard();
}

function renderScoreRows(scores) {
  els.scoreList.innerHTML = "";
  scores.forEach((score) => {
    const percent = score.percent ?? 0;
    const row = document.createElement("article");
    row.className = "score-row";
    row.innerHTML = `
      <div>
        <div class="score-topic"></div>
        <div class="score-meta"></div>
      </div>
      <div class="score-meter"><span></span></div>
      <div class="score-grade"></div>
    `;
    row.querySelector(".score-topic").textContent = score.topic;
    row.querySelector(".score-meta").textContent =
      score.total > 0
        ? `${score.correct}/${score.total} correct • ${percent}%`
        : `${score.ungraded} ungraded`;
    row.querySelector(".score-meter span").style.width = `${percent}%`;
    row.querySelector(".score-grade").textContent = score.grade;
    els.scoreList.append(row);
  });
}

function resetHome() {
  state.sessionId = null;
  els.scoreCard.classList.add("hidden");
  els.continueBtn.classList.add("hidden");
  els.questionCard.classList.add("hidden");
  els.emptyState.classList.remove("hidden");
  els.sessionMeta.textContent = "Choose a topic and start a quiz.";
  setStatus("Ready");
}

function loadProgress() {
  try {
    return JSON.parse(localStorage.getItem(PROGRESS_KEY) || "[]");
  } catch {
    return [];
  }
}

function saveProgress(scores, label) {
  if (!scores || scores.length === 0) return;
  const history = loadProgress();
  history.unshift({
    label,
    at: new Date().toISOString(),
    scores,
  });
  localStorage.setItem(PROGRESS_KEY, JSON.stringify(history.slice(0, 80)));
}

function topicStats() {
  const stats = {};
  const summaryTopics = state.summary?.topics || [];
  summaryTopics.forEach((item) => {
    stats[item.topic] = { topic: item.topic, correct: 0, total: 0, available: item.questions };
  });

  loadProgress().forEach((session) => {
    (session.scores || []).forEach((score) => {
      const entry = stats[score.topic] || { topic: score.topic, correct: 0, total: 0, available: 0 };
      entry.correct += Number(score.correct || 0);
      entry.total += Number(score.total || 0);
      stats[score.topic] = entry;
    });
  });

  return Object.values(stats).sort((a, b) => a.topic.localeCompare(b.topic));
}

function renderPrepDashboard() {
  const stats = topicStats();
  const attempted = stats.reduce((sum, item) => sum + item.total, 0);
  const correct = stats.reduce((sum, item) => sum + item.correct, 0);
  const percent = attempted ? Math.round((correct / attempted) * 100) : null;
  const recommendation = nextRecommendedTopic(stats);

  state.recommendedTopic = recommendation || "";
  els.readinessScore.textContent = percent === null ? "--" : `${percent}%`;
  els.readinessMeta.textContent =
    percent === null ? "Complete a practice block to start tracking." : `${correct}/${attempted} correct across saved practice.`;
  els.answeredTotal.textContent = attempted;
  els.recommendedTopic.textContent = recommendation || "Start mixed";

  els.masteryList.innerHTML = "";
  stats.forEach((item) => {
    const itemPercent = item.total ? Math.round((item.correct / item.total) * 100) : 0;
    const row = document.createElement("article");
    row.className = "mastery-row";
    row.innerHTML = `
      <div>
        <div class="mastery-topic"></div>
        <div class="mastery-meta"></div>
      </div>
      <div class="mastery-bar"><span></span></div>
      <div class="mastery-score"></div>
    `;
    row.querySelector(".mastery-topic").textContent = item.topic;
    row.querySelector(".mastery-meta").textContent =
      item.total > 0 ? `${item.correct}/${item.total} correct • ${item.available} available` : `Not practiced • ${item.available} available`;
    row.querySelector(".mastery-bar span").style.width = `${itemPercent}%`;
    row.querySelector(".mastery-score").textContent = item.total > 0 ? `${itemPercent}%` : "--";
    els.masteryList.append(row);
  });
}

function nextRecommendedTopic(stats) {
  const unpracticed = stats.find((item) => item.available > 0 && item.total === 0);
  if (unpracticed) return unpracticed.topic;

  const practiced = stats.filter((item) => item.total > 0);
  practiced.sort((a, b) => a.correct / a.total - b.correct / b.total);
  return practiced[0]?.topic || "";
}

function practiceRecommended() {
  els.topicSelect.value = state.recommendedTopic || "";
  els.countInput.value = 20;
  els.allInput.checked = false;
  els.countInput.disabled = false;
  startQuiz();
}

function resetProgress() {
  localStorage.removeItem(PROGRESS_KEY);
  renderPrepDashboard();
  resetHome();
}

function setChoicesEnabled(enabled) {
  document.querySelectorAll(".choice-button").forEach((button) => {
    button.disabled = !enabled;
  });
}

function clearFeedback() {
  els.feedback.classList.add("hidden");
  els.feedback.textContent = "";
}

function showError(message) {
  els.feedback.classList.remove("hidden", "good", "bad");
  els.feedback.classList.add("warn");
  els.feedback.textContent = message;
  setStatus("Needs attention");
}

function setStatus(label) {
  els.statusDot.textContent = label;
}

els.startBtn.addEventListener("click", startQuiz);
els.reloadBtn.addEventListener("click", () => loadSummary(true).catch((error) => showError(error.message)));
els.newQuizBtn.addEventListener("click", resetHome);
els.continueBtn.addEventListener("click", continueQuiz);
els.practiceRecommendedBtn.addEventListener("click", practiceRecommended);
els.resetProgressBtn.addEventListener("click", resetProgress);
els.uploadForm.addEventListener("submit", (event) => event.preventDefault());
els.paperUpload.addEventListener("change", uploadPapers);
els.fetchOfficialBtn.addEventListener("click", fetchOfficialPapers);
els.allInput.addEventListener("change", () => {
  els.countInput.disabled = els.allInput.checked;
});

loadSummary().catch((error) => showError(error.message));
