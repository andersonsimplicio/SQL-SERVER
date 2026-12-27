/* Simulado Técnico — Frontend Controller (Vanilla JS, zero dependencies) */

const state = {
  quiz: {
    questions: [],
    index: 0,
    answers: {},
    mode: "study",
    category: "all",
    startedAt: null,
    timerId: null,
    submitted: false,
  },
  sqlChallenges: [],
  activeSqlChallenge: null,
  arenaChallenges: [],
  activeArenaChallenge: null,
  arenaConceptsLibrary: [],
  activeArenaConceptId: null,
  apiMissions: [],
  activeApiMission: null,
  flashcards: [],
  studyGuides: [],
  activeStudyGuide: null,
};

// -------------------- Helpers --------------------
function esc(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function fmtInline(text) {
  return esc(text)
    .replace(/`?\[(?:🎧\s*)?(\d{1,2}):(\d{2})\]`?/g, (_, mm, ss) => {
      const total = Number(mm) * 60 + Number(ss);
      const label = `${String(mm).padStart(2, "0")}:${ss}`;
      return `<button type="button" class="ts-jump" data-seconds="${total}" title="Pular o podcast para ${label}">▶ ${label}</button>`;
    })
    .replace(/`([^`]+)`/g, "<code>$1</code>")
    .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
    .replace(/\*([^*]+)\*/g, "<em>$1</em>");
}

function renderMarkdown(md) {
  const lines = String(md || "").replace(/\r\n/g, "\n").split("\n");
  const out = [];
  let i = 0;

  while (i < lines.length) {
    const line = lines[i];
    const trimmed = line.trim();

    if (!trimmed) { i++; continue; }

    // Fenced code block
    if (trimmed.startsWith("```")) {
      const codeLines = [];
      i++;
      while (i < lines.length && !lines[i].trim().startsWith("```")) {
        codeLines.push(lines[i]);
        i++;
      }
      i++;
      out.push(`<pre><code>${esc(codeLines.join("\n"))}</code></pre>`);
      continue;
    }

    // Horizontal rule
    if (/^---+$/.test(trimmed)) { out.push("<hr/>"); i++; continue; }

    // Standalone Markdown image: ![alt](src)
    const imgMatch = trimmed.match(/^!\[([^\]]*)\]\(([^)]+)\)$/);
    if (imgMatch) {
      const alt = imgMatch[1];
      let src = imgMatch[2].trim();
      if (src.startsWith("./img/")) src = `/estudo/img/${src.slice(6)}`;
      else if (src.startsWith("img/")) src = `/estudo/img/${src.slice(4)}`;
      out.push(
        `<figure class="study-figure">` +
          `<a href="${esc(src)}" target="_blank" rel="noopener" title="Abrir imagem em tamanho completo">` +
          `<img src="${esc(src)}" alt="${esc(alt)}" loading="lazy" />` +
          `</a>` +
          (alt ? `<figcaption>${esc(alt)}</figcaption>` : "") +
        `</figure>`
      );
      i++;
      continue;
    }

    // Headings
    const h = trimmed.match(/^(#{1,3})\s+(.*)$/);
    if (h) {
      const lvl = h[1].length;
      out.push(`<h${lvl}>${fmtInline(h[2])}</h${lvl}>`);
      i++;
      continue;
    }

    // Blockquote
    if (trimmed.startsWith("> ")) {
      const bq = [];
      while (i < lines.length && lines[i].trim().startsWith("> ")) {
        bq.push(fmtInline(lines[i].trim().slice(2)));
        i++;
      }
      out.push(`<blockquote>${bq.join("<br/>")}</blockquote>`);
      continue;
    }

    // Pipe table
    if (trimmed.startsWith("|") && i + 1 < lines.length && /^\|[\s:|-]+\|$/.test(lines[i + 1].trim())) {
      const parseRow = (r) => r.trim().replace(/^\|/, "").replace(/\|$/, "").split("|").map((c) => c.trim());
      const headers = parseRow(lines[i]);
      i += 2;
      const bodyRows = [];
      while (i < lines.length && lines[i].trim().startsWith("|")) {
        bodyRows.push(parseRow(lines[i]));
        i++;
      }
      const ths = headers.map((c) => `<th>${fmtInline(c)}</th>`).join("");
      const trs = bodyRows.map((r) => `<tr>${r.map((c) => `<td>${fmtInline(c)}</td>`).join("")}</tr>`).join("");
      out.push(`<div class="table-wrap"><table><thead><tr>${ths}</tr></thead><tbody>${trs}</tbody></table></div>`);
      continue;
    }

    // Unordered list
    if (/^[-*]\s+/.test(trimmed)) {
      const items = [];
      while (i < lines.length && /^\s*[-*]\s+/.test(lines[i])) {
        items.push(`<li>${fmtInline(lines[i].trim().replace(/^[-*]\s+/, ""))}</li>`);
        i++;
      }
      out.push(`<ul>${items.join("")}</ul>`);
      continue;
    }

    // Ordered list
    if (/^\d+\.\s+/.test(trimmed)) {
      const items = [];
      while (i < lines.length && /^\s*\d+\.\s+/.test(lines[i])) {
        items.push(`<li>${fmtInline(lines[i].trim().replace(/^\d+\.\s+/, ""))}</li>`);
        i++;
      }
      out.push(`<ol>${items.join("")}</ol>`);
      continue;
    }

    // Paragraph
    const para = [];
    while (
      i < lines.length &&
      lines[i].trim() &&
      !lines[i].trim().startsWith("```") &&
      !lines[i].trim().startsWith("#") &&
      !lines[i].trim().startsWith("> ") &&
      !lines[i].trim().startsWith("|") &&
      !/^!\[[^\]]*\]\([^)]+\)$/.test(lines[i].trim()) &&
      !/^[-*]\s+/.test(lines[i].trim()) &&
      !/^\d+\.\s+/.test(lines[i].trim()) &&
      !/^---+$/.test(lines[i].trim())
    ) {
      para.push(fmtInline(lines[i].trim()));
      i++;
    }
    out.push(`<p>${para.join(" ")}</p>`);
  }

  return out.join("\n");
}

async function apiFetch(url, options = {}) {
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  return res.json();
}

function statusClass(code) {
  if (code >= 200 && code < 300) return "s2";
  if (code >= 400 && code < 500) return "s4";
  return "s5";
}

// -------------------- Navigation --------------------
function switchTab(target) {
  document.querySelectorAll(".tab-btn").forEach((b) => b.classList.toggle("active", b.dataset.tab === target));
  document.querySelectorAll(".tab-panel").forEach((p) => p.classList.toggle("active", p.id === `tab-${target}`));
  if (target === "study" && state.studyGuides.length === 0) initStudyGuides();
  if (target === "progress") loadProgress();
  if (target === "sql-lab" && state.sqlChallenges.length === 0) initSqlLab();
  if (target === "sql-arena" && state.arenaChallenges.length === 0) initSqlArena();
  if (target === "api-lab" && state.apiMissions.length === 0) initApiLab();
  if (target === "flashcards" && state.flashcards.length === 0) initFlashcards();
}

document.querySelectorAll(".tab-btn").forEach((btn) => {
  btn.addEventListener("click", () => switchTab(btn.dataset.tab));
});

document.querySelectorAll("[data-jump]").forEach((btn) => {
  btn.addEventListener("click", () => switchTab(btn.dataset.jump));
});

const warmupQuizBtn = document.getElementById("btn-jump-warmup-quiz");
if (warmupQuizBtn) {
  warmupQuizBtn.addEventListener("click", () => {
    document.getElementById("quiz-category").value = "sql_basics";
    document.getElementById("quiz-mode").value = "study";
    switchTab("quiz");
    startQuiz();
  });
}

// ==================== 0. STUDY GUIDES ====================
async function initStudyGuides(preserveCurrentId = null) {
  const data = await apiFetch("/api/study-guides");
  state.studyGuides = data.guides || [];
  renderStudyGuidesList();
  const targetId = preserveCurrentId || (state.activeStudyGuide ? state.activeStudyGuide.id : null);
  const found = targetId ? state.studyGuides.find((x) => x.id === targetId) : null;
  if (found) {
    selectStudyGuide(found);
  } else if (state.studyGuides.length > 0) {
    selectStudyGuide(state.studyGuides[0]);
  }
}

function renderStudyGuidesList() {
  const el = document.getElementById("study-guides-list");
  if (!el) return;
  el.innerHTML = state.studyGuides
    .map((g) => {
      const active = state.activeStudyGuide && state.activeStudyGuide.id === g.id;
      const badge = g.audio_url ? '<span class="audio-badge" title="Podcast disponível">MP3</span>' : "";
      return `<button class="list-item ${active ? "active" : ""}" data-gid="${esc(g.id)}"><span>${esc(g.title)}</span>${badge}</button>`;
    })
    .join("");
  el.querySelectorAll(".list-item").forEach((btn) => {
    btn.addEventListener("click", () => {
      const guide = state.studyGuides.find((x) => x.id === btn.dataset.gid);
      if (guide) selectStudyGuide(guide);
    });
  });
}

function audioMimeFor(filename) {
  const low = String(filename || "").toLowerCase();
  if (low.endsWith(".mp3")) return "audio/mpeg";
  if (low.endsWith(".m4a")) return "audio/mp4";
  if (low.endsWith(".wav")) return "audio/wav";
  if (low.endsWith(".ogg")) return "audio/ogg";
  return "";
}

function renderPodcastBar(guide) {
  const bar = document.getElementById("study-podcast-bar");
  if (!bar) return;

  if (guide.audio_url) {
    bar.classList.remove("missing");
    const mime = audioMimeFor(guide.audio_filename);
    const typeAttr = mime ? ` type="${mime}"` : "";
    bar.innerHTML = `
      <div class="podcast-top">
        <div class="podcast-title">
          <span class="badge solved">Podcast do Módulo</span>
          <span>${esc(guide.audio_filename)}</span>
        </div>
        <div class="podcast-controls">
          <button id="btn-audio-back" class="btn small ghost" type="button">-15s</button>
          <button id="btn-audio-fwd" class="btn small ghost" type="button">+15s</button>
          <select id="sel-audio-speed" class="podcast-speed" aria-label="Velocidade do áudio">
            <option value="1">1.0x</option>
            <option value="1.25">1.25x</option>
            <option value="1.5">1.5x</option>
            <option value="1.75">1.75x</option>
            <option value="2">2.0x</option>
          </select>
          <button id="btn-audio-refresh" class="btn small ghost" type="button">Atualizar</button>
        </div>
      </div>
      <audio id="study-audio-el" class="podcast-audio" controls preload="metadata">
        <source src="${esc(guide.audio_url)}"${typeAttr} />
        Seu navegador não suporta reprodução de áudio HTML5.
      </audio>
      <div id="study-audio-status" class="muted small-text hidden" style="margin-top:6px"></div>
    `;
    const audioEl = document.getElementById("study-audio-el");
    const statusEl = document.getElementById("study-audio-status");
    audioEl.addEventListener("error", () => {
      statusEl.classList.remove("hidden");
      statusEl.innerHTML =
        `Não foi possível carregar o áudio pelo player. Verifique se reiniciou o servidor (<code>python3 app.py</code>) ou ` +
        `<a href="${esc(guide.audio_url)}" target="_blank" rel="noopener" style="color:#93c5fd">abra o arquivo diretamente</a>.`;
    });
    document.getElementById("btn-audio-back").addEventListener("click", () => {
      audioEl.currentTime = Math.max(0, (audioEl.currentTime || 0) - 15);
    });
    document.getElementById("btn-audio-fwd").addEventListener("click", () => {
      audioEl.currentTime = (audioEl.currentTime || 0) + 15;
    });
    document.getElementById("sel-audio-speed").addEventListener("change", (e) => {
      audioEl.playbackRate = Number(e.target.value) || 1;
    });
  } else {
    bar.classList.add("missing");
    bar.innerHTML = `
      <div class="podcast-top" style="margin-bottom:0">
        <div>
          <div class="podcast-title">
            <span class="badge subtle">Podcast (NotebookLM)</span>
            <span class="muted small-text">Aguardando arquivo de áudio para este módulo</span>
          </div>
          <p class="muted small-text" style="margin:6px 0 0">
            Salve o arquivo como <code>${esc(guide.expected_audio)}</code> e clique em verificar para liberar o player aqui.
          </p>
        </div>
        <button id="btn-audio-refresh" class="btn small secondary" type="button">Verificar Áudios</button>
      </div>
    `;
  }

  const refreshBtn = document.getElementById("btn-audio-refresh");
  if (refreshBtn) {
    refreshBtn.addEventListener("click", () => initStudyGuides(guide.id));
  }
}

function selectStudyGuide(guide) {
  state.activeStudyGuide = guide;
  renderPodcastBar(guide);
  const contentEl = document.getElementById("study-guide-content");
  contentEl.innerHTML = renderMarkdown(guide.markdown);
  contentEl.querySelectorAll(".ts-jump").forEach((btn) => {
    btn.addEventListener("click", () => {
      const audioEl = document.getElementById("study-audio-el");
      if (!audioEl) return;
      const secs = Number(btn.dataset.seconds) || 0;
      const seekAndPlay = () => {
        audioEl.currentTime = secs;
        audioEl.play().catch(() => {});
      };
      if (audioEl.readyState >= 1) {
        seekAndPlay();
      } else {
        audioEl.addEventListener("loadedmetadata", seekAndPlay, { once: true });
        audioEl.load();
      }
      audioEl.scrollIntoView({ behavior: "smooth", block: "nearest" });
    });
  });
  renderStudyGuidesList();
}

// ==================== 1. QUIZ ENGINE ====================
function stopQuizTimer() {
  if (state.quiz.timerId) {
    clearInterval(state.quiz.timerId);
    state.quiz.timerId = null;
  }
}

function formatTime(sec) {
  const m = String(Math.floor(sec / 60)).padStart(2, "0");
  const s = String(sec % 60).padStart(2, "0");
  return `${m}:${s}`;
}

async function startQuiz() {
  stopQuizTimer();
  const category = document.getElementById("quiz-category").value;
  const mode = document.getElementById("quiz-mode").value;
  const data = await apiFetch(`/api/quiz/questions?category=${encodeURIComponent(category)}`);

  state.quiz = {
    questions: data.questions,
    index: 0,
    answers: {},
    mode,
    category,
    startedAt: Date.now(),
    timerId: null,
    submitted: false,
  };

  const timerEl = document.getElementById("quiz-timer");
  timerEl.classList.remove("hidden");
  timerEl.textContent = "00:00";
  state.quiz.timerId = setInterval(() => {
    const elapsed = Math.floor((Date.now() - state.quiz.startedAt) / 1000);
    timerEl.textContent = formatTime(elapsed);
  }, 1000);

  renderQuizQuestion();
}

function renderQuizQuestion() {
  const stage = document.getElementById("quiz-stage");
  const qList = state.quiz.questions;
  const q = qList[state.quiz.index];
  if (!q) return;

  const chosen = state.quiz.answers[q.id];
  const answered = chosen !== undefined;
  const reveal = state.quiz.mode === "study" && answered;
  const pct = Math.round(((state.quiz.index + 1) / qList.length) * 100);

  const optionsHtml = q.options
    .map((opt, idx) => {
      let cls = "option-btn";
      if (reveal) {
        if (idx === q.correct) cls += " correct";
        else if (idx === chosen) cls += " wrong";
      } else if (idx === chosen) {
        cls += " selected";
      }
      const letter = String.fromCharCode(65 + idx);
      return `<button class="${cls}" data-opt="${idx}" ${reveal ? "disabled" : ""}><strong>${letter})</strong> ${fmtInline(opt)}</button>`;
    })
    .join("");

  let feedbackHtml = "";
  if (reveal) {
    const isRight = chosen === q.correct;
    feedbackHtml = `
      <div class="callout ${isRight ? "success" : "error"}">
        <strong>${isRight ? "Correto!" : "Resposta incorreta."}</strong>
        <p style="margin:6px 0">${fmtInline(q.explanation)}</p>
        <p style="margin:6px 0 0"><strong>Dica de Entrevista:</strong> ${fmtInline(q.interview_tip)}</p>
      </div>`;
  }

  const isLast = state.quiz.index === qList.length - 1;
  const answeredCount = Object.keys(state.quiz.answers).length;

  stage.innerHTML = `
    <div class="quiz-header">
      <div>
        <span class="badge">${esc(q.topic)}</span>
        <span class="badge subtle">${esc(q.difficulty)}</span>
      </div>
      <span class="muted small-text">Questão ${state.quiz.index + 1} de ${qList.length} (${answeredCount} respondidas)</span>
    </div>
    <div class="progress-bar"><div class="progress-fill" style="width:${pct}%"></div></div>
    <h2>${fmtInline(q.question)}</h2>
    ${q.code ? `<pre class="quiz-code">${esc(q.code)}</pre>` : ""}
    <div class="options-list">${optionsHtml}</div>
    ${feedbackHtml}
    <div class="quiz-footer">
      <button id="btn-q-prev" class="btn ghost" ${state.quiz.index === 0 ? "disabled" : ""}>Anterior</button>
      <div style="display:flex;gap:8px">
        ${!isLast ? `<button id="btn-q-next" class="btn secondary">Próxima</button>` : ""}
        <button id="btn-q-finish" class="btn primary">${isLast ? "Finalizar & Ver Resultado" : "Encerrar Agora"}</button>
      </div>
    </div>
  `;

  stage.querySelectorAll(".option-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.quiz.answers[q.id] = Number(btn.dataset.opt);
      renderQuizQuestion();
    });
  });
  const prevBtn = document.getElementById("btn-q-prev");
  if (prevBtn) prevBtn.addEventListener("click", () => { state.quiz.index--; renderQuizQuestion(); });
  const nextBtn = document.getElementById("btn-q-next");
  if (nextBtn) nextBtn.addEventListener("click", () => { state.quiz.index++; renderQuizQuestion(); });
  document.getElementById("btn-q-finish").addEventListener("click", finishQuiz);
}

async function finishQuiz() {
  stopQuizTimer();
  const durationSec = Math.floor((Date.now() - state.quiz.startedAt) / 1000);
  const res = await apiFetch("/api/quiz/submit", {
    method: "POST",
    body: JSON.stringify({
      mode: state.quiz.mode,
      category: state.quiz.category,
      duration_sec: durationSec,
      answers: state.quiz.answers,
    }),
  });

  const stage = document.getElementById("quiz-stage");
  const reviewHtml = state.quiz.questions
    .map((q, idx) => {
      const chosen = state.quiz.answers[q.id];
      const isRight = chosen === q.correct;
      const statusLabel = chosen === undefined ? "Não respondida" : isRight ? "Acertou" : "Errou";
      const cls = isRight ? "success" : "error";
      return `
        <div class="callout ${cls}">
          <strong>#${idx + 1} [${esc(q.topic)}] — ${statusLabel}</strong>
          <p style="margin:5px 0">${fmtInline(q.question)}</p>
          <p style="margin:4px 0" class="small-text">
            <strong>Correta:</strong> ${fmtInline(q.options[q.correct])}
            ${chosen !== undefined && !isRight ? `<br/><strong>Sua escolha:</strong> ${fmtInline(q.options[chosen])}` : ""}
          </p>
          <p style="margin:4px 0 0" class="small-text">${fmtInline(q.explanation)}</p>
        </div>`;
    })
    .join("");

  stage.innerHTML = `
    <div style="text-align:center;margin-bottom:16px">
      <h2>Resultado do Simulado: ${res.score_pct}%</h2>
      <p class="muted">${res.correct} de ${res.total} questões respondidas corretas — Tempo: ${formatTime(durationSec)}</p>
      <button id="btn-retry-quiz" class="btn primary">Fazer Novo Simulado</button>
    </div>
    <h3>Revisão Completa</h3>
    ${reviewHtml}
  `;
  document.getElementById("btn-retry-quiz").addEventListener("click", startQuiz);
  refreshQuickStats();
}

document.getElementById("btn-start-quiz").addEventListener("click", startQuiz);

// ==================== 2. SQL SERVER LAB ====================
async function initSqlLab() {
  await Promise.all([loadSqlSchema(), loadSqlChallenges()]);
}

function renderSchemaTreeInto(schema, labelId, treeId) {
  const labelEl = document.getElementById(labelId);
  const treeEl = document.getElementById(treeId);
  if (!labelEl || !treeEl) return;
  labelEl.textContent = schema.database ? `${schema.engine} • DB: ${schema.database}` : schema.engine;
  const tablesHtml = (schema.tables || [])
    .map((t) => {
      const cols = t.columns
        .map((c) => `<li>${esc(c.name)} <span class="muted">${esc(c.type)}${c.pk ? " PK" : ""}${c.notnull ? "" : " NULL"}</span></li>`)
        .join("");
      const idxs = t.indexes
        .map((ix) => {
          const inc = ix.included && ix.included.length ? ` INCLUDE (${ix.included.join(", ")})` : "";
          const kind = ix.type ? `[${ix.type}] ` : "";
          return `<div class="schema-idx">${esc(kind)}${esc(ix.name)} (${esc(ix.columns.join(", "))})${esc(inc)}</div>`;
        })
        .join("");
      return `
        <details class="schema-table">
          <summary>${esc(t.name)} <span class="muted">(${t.row_count} linhas)</span></summary>
          <ul class="schema-cols">${cols}</ul>
          ${idxs}
        </details>`;
    })
    .join("");

  const objs = schema.objects || [];
  const objsHtml = objs.length
    ? `<details class="schema-table" open>
        <summary>Objetos Programáveis <span class="muted">(${objs.length})</span></summary>
        <ul class="schema-cols">
          ${objs.map((o) => `<li>${esc(o.name)} <span class="muted">${esc(o.type)}</span></li>`).join("")}
        </ul>
      </details>`
    : "";

  treeEl.innerHTML = tablesHtml + objsHtml;
}

async function loadSqlSchema() {
  const schema = await apiFetch("/api/sql/schema");
  renderSchemaTreeInto(schema, "sql-engine-label", "sql-schema-tree");
  renderSchemaTreeInto(schema, "arena-engine-label", "arena-schema-tree");
}

async function loadSqlChallenges() {
  const data = await apiFetch("/api/sql/challenges");
  state.sqlChallenges = data.challenges;
  renderSqlChallengesList();
  if (!state.activeSqlChallenge && state.sqlChallenges.length > 0) {
    selectSqlChallenge(state.sqlChallenges[0]);
  }
}

function renderSqlChallengesList() {
  const el = document.getElementById("sql-challenges-list");
  const warmup = state.sqlChallenges.filter((c) => c.track === "aquecimento");
  const interview = state.sqlChallenges.filter((c) => c.track !== "aquecimento");

  const renderItem = (c) => {
    const active = state.activeSqlChallenge && state.activeSqlChallenge.id === c.id;
    return `
      <button class="list-item ${active ? "active" : ""}" data-cid="${c.id}">
        <span>${esc(c.title)}</span>
        ${c.solved ? '<span class="check-dot" title="Resolvido">✓</span>' : ""}
      </button>`;
  };

  el.innerHTML = `
    <div class="track-heading">Trilha 1: Aquecimento SQL (${warmup.length})</div>
    ${warmup.map(renderItem).join("")}
    <div class="track-heading advanced">Trilha 2: Entrevista / Avançado (${interview.length})</div>
    ${interview.map(renderItem).join("")}
  `;
  el.querySelectorAll(".list-item").forEach((btn) => {
    btn.addEventListener("click", () => {
      const ch = state.sqlChallenges.find((x) => x.id === btn.dataset.cid);
      if (ch) selectSqlChallenge(ch);
    });
  });
}

function selectSqlChallenge(ch) {
  state.activeSqlChallenge = ch;
  document.getElementById("sql-ch-cat").textContent = ch ? ch.category : "Modo Livre";
  document.getElementById("sql-ch-diff").textContent = ch ? ch.difficulty : "SQL Server 2022 Real";
  document.getElementById("sql-ch-title").textContent = ch ? ch.title : "Console SQL Server 2022 Livre";
  document.getElementById("sql-ch-desc").innerHTML = ch
    ? fmtInline(ch.description)
    : "SQL Server 2022 real: execute um ou vários lotes T-SQL com `GO` e `;` (`SELECT`, `CREATE TABLE/INDEX/VIEW/PROCEDURE/TRIGGER`, constraints `CHECK`/`FK`, `DECLARE @var`, `BEGIN TRAN`/`ROLLBACK`, `#TempTable`, `SET STATISTICS IO ON`, `GRANT`/`DENY`, comentários `--` e `/* */`). Use **Resetar DB** para restaurar `SimuladoLab`.";
  document.getElementById("sql-editor").value = ch ? ch.starter_sql : "/* Teste livre: selecione um trecho ou execute vários comandos (Ctrl+Enter ou F5) */\nSELECT TOP 5 PedidoId, ClienteId, DataPedido, ValorTotal\nFROM Pedidos\nWHERE DataPedido >= '2026-01-01' AND DataPedido < '2027-01-01'\nORDER BY ValorTotal DESC;";

  document.getElementById("btn-sql-hint").classList.toggle("hidden", !ch);
  document.getElementById("btn-sql-solution").classList.toggle("hidden", !ch);
  document.getElementById("btn-sql-check").classList.toggle("hidden", !ch);
  document.getElementById("sql-ch-hint-box").classList.add("hidden");
  document.getElementById("sql-feedback").classList.add("hidden");
  syncRunButtonLabel("sql-editor", "btn-sql-run");
  renderSqlChallengesList();
}

function getEditorSqlToExecute(editorId) {
  const el = document.getElementById(editorId);
  if (!el) return { sql: "", isSelection: false };
  const start = el.selectionStart;
  const end = el.selectionEnd;
  if (typeof start === "number" && typeof end === "number" && end > start) {
    const selected = el.value.slice(start, end);
    if (selected.trim()) {
      return { sql: selected, isSelection: true };
    }
  }
  return { sql: el.value, isSelection: false };
}

function syncRunButtonLabel(editorId, buttonId) {
  const btn = document.getElementById(buttonId);
  if (!btn) return;
  const { isSelection } = getEditorSqlToExecute(editorId);
  btn.textContent = isSelection ? "Executar Seleção" : "Executar Query";
}

function renderResultTableHtml(columns, rows, emptyText) {
  if (!rows || rows.length === 0) {
    return `<p class="muted" style="margin:6px 0">${esc(emptyText || "Consulta executada com sucesso, mas retornou 0 linhas.")}</p>`;
  }
  const thead = columns.map((c) => `<th>${esc(c)}</th>`).join("");
  const tbody = rows
    .map(
      (r) =>
        `<tr>${r
          .map((cell) => (cell === null ? `<td class="null-cell">NULL</td>` : `<td>${esc(cell)}</td>`))
          .join("")}</tr>`
    )
    .join("");
  return `<table><thead><tr>${thead}</tr></thead><tbody>${tbody}</tbody></table>`;
}

function formatStmtPreview(sql) {
  const singleLine = String(sql || "").replace(/\s+/g, " ").trim();
  return singleLine.length > 90 ? `${singleLine.slice(0, 87)}...` : singleLine;
}

function renderSingleResultContent(item) {
  if (item.kind === "query") {
    const truncNote = item.truncated
      ? `<p class="muted small-text" style="margin:6px 0 0">Exibindo as primeiras ${item.row_count} linhas (limite do laboratório).</p>`
      : "";
    return renderResultTableHtml(item.columns, item.rows) + truncNote;
  }
  if (item.kind === "message") {
    return `<div class="callout info small-text" style="margin:4px 0">${esc(item.message)}</div>`;
  }
  if (item.kind === "directive") {
    return `<div class="callout info small-text" style="margin:4px 0">${fmtInline(item.message)}</div>`;
  }
  return `<div class="callout success small-text" style="margin:4px 0">${fmtInline(item.message || "Comando executado com sucesso.")}</div>`;
}

function renderPlanNodesHtml(planList) {
  return (planList || [])
    .map(
      (p) => `
      <div class="plan-node ${esc(p.severity)}">
        <div class="plan-op">${esc(p.sql_server_op)} <span class="muted small-text">— ${esc(p.cost_hint)}</span></div>
        <div class="plan-detail">${esc(p.sqlite_detail)}</div>
      </div>`
    )
    .join("");
}

function renderFindingsHtml(findingsList) {
  return (findingsList || [])
    .map(
      (f) => `
      <div class="callout ${esc(f.level)} small-text">
        <strong>${esc(f.topic)}:</strong> ${fmtInline(f.message)}
      </div>`
    )
    .join("");
}

function renderSqlExecutionInto(res, ids, opts = {}) {
  const tableDiv = document.getElementById(ids.table);
  const planDiv = document.getElementById(ids.plan);
  const findingsDiv = document.getElementById(ids.findings);
  const compatDiv = document.getElementById(ids.compat);
  const meta = document.getElementById(ids.meta);
  const selPrefix = opts.isSelection ? "Trecho selecionado • " : "";

  compatDiv.innerHTML = (res.compat_notes || [])
    .map((n) => `<div class="callout info small-text" style="margin:0 0 10px">${fmtInline(n)}</div>`)
    .join("");

  if (!res.ok) {
    meta.textContent = `${selPrefix}Erro`;
    const prevResults = Array.isArray(res.results) ? res.results : [];
    const prevHtml = prevResults.length
      ? prevResults
          .map(
            (item) => `
            <div class="sql-result-block">
              <div class="sql-result-block-header">
                <span class="badge subtle">Comando ${item.index}</span>
                <code class="sql-stmt-preview">${esc(formatStmtPreview(item.sql))}</code>
                <span class="muted small-text">${item.elapsed_ms} ms</span>
              </div>
              ${renderSingleResultContent(item)}
            </div>`
          )
          .join("")
      : "";
    tableDiv.innerHTML = `<div class="callout error" style="margin-top:0">${fmtInline(res.error)}</div>${prevHtml}`;
    planDiv.innerHTML = `<p class="muted">Corrija a consulta para gerar o plano de execução.</p>`;
    findingsDiv.innerHTML = "";
    return;
  }

  const results = Array.isArray(res.results) && res.results.length > 0 ? res.results : null;

  if (!results || results.length === 1) {
    const item = results ? results[0] : null;
    if (!item || item.kind === "query") {
      meta.textContent = `${selPrefix}${res.row_count} linha(s) em ${res.elapsed_ms} ms`;
      tableDiv.innerHTML = renderResultTableHtml(res.columns, res.rows);
    } else {
      const suffix = item.kind === "dml" ? `${item.rows_affected} linha(s) afetada(s)` : "Concluído";
      meta.textContent = `${selPrefix}${suffix} em ${res.elapsed_ms} ms`;
      tableDiv.innerHTML = renderSingleResultContent(item);
    }

    const planList = res.execution_plan || [];
    if (planList.length > 0) {
      planDiv.innerHTML = renderPlanNodesHtml(planList);
    } else {
      planDiv.innerHTML = `<p class="muted small-text">Sem plano de execução para este tipo de comando.</p>`;
    }
    findingsDiv.innerHTML = renderFindingsHtml(res.findings || []);
  } else {
    meta.textContent = `${selPrefix}${results.length} comandos em ${res.elapsed_ms} ms`;
    tableDiv.innerHTML = results
      .map((item) => {
        const badgeText =
          item.kind === "query"
            ? `${item.row_count} linha(s)`
            : item.kind === "dml"
            ? `${item.rows_affected} afetada(s)`
            : item.kind.toUpperCase();
        return `
          <div class="sql-result-block">
            <div class="sql-result-block-header">
              <div class="sql-result-block-title">
                <span class="badge">Comando ${item.index}</span>
                <code class="sql-stmt-preview">${esc(formatStmtPreview(item.sql))}</code>
              </div>
              <span class="muted small-text">${esc(badgeText)} • ${item.elapsed_ms} ms</span>
            </div>
            <div class="table-wrap">${renderSingleResultContent(item)}</div>
          </div>`;
      })
      .join("");

    const planBlocks = results
      .filter((item) => item.execution_plan && item.execution_plan.length > 0)
      .map(
        (item) => `
        <div class="sql-plan-group">
          <div class="sql-plan-group-title">Comando ${item.index}: <code>${esc(formatStmtPreview(item.sql))}</code></div>
          ${renderPlanNodesHtml(item.execution_plan)}
        </div>`
      )
      .join("");
    planDiv.innerHTML = planBlocks || `<p class="muted small-text">Nenhum plano de execução gerado para estes comandos.</p>`;

    const findingBlocks = results
      .filter((item) => item.findings && item.findings.length > 0)
      .map(
        (item) => `
        <div class="sql-plan-group">
          <div class="sql-plan-group-title">Dicas — Comando ${item.index}</div>
          ${renderFindingsHtml(item.findings)}
        </div>`
      )
      .join("");
    findingsDiv.innerHTML = findingBlocks;
  }
}

function renderSqlExecution(res, opts = {}) {
  renderSqlExecutionInto(res, {
    table: "sql-result-table",
    plan: "sql-plan-view",
    findings: "sql-findings-view",
    compat: "sql-compat-notes",
    meta: "sql-meta",
  }, opts);
}

async function runSql() {
  const { sql, isSelection } = getEditorSqlToExecute("sql-editor");
  document.getElementById("sql-feedback").classList.add("hidden");
  const res = await apiFetch("/api/sql/execute", { method: "POST", body: JSON.stringify({ sql }) });
  renderSqlExecution(res, { isSelection });
  if (res.schema_changed) {
    loadSqlSchema();
  }
}

async function checkSql() {
  if (!state.activeSqlChallenge) return;
  const sql = document.getElementById("sql-editor").value;
  const res = await apiFetch("/api/sql/challenge/check", {
    method: "POST",
    body: JSON.stringify({ challenge_id: state.activeSqlChallenge.id, sql }),
  });
  if (res.execution) renderSqlExecution(res.execution);

  const fb = document.getElementById("sql-feedback");
  fb.classList.remove("hidden");
  fb.innerHTML = `
    <div class="callout ${res.passed ? "success" : "warning"}" style="margin-bottom:14px">
      <strong>${res.passed ? "Desafio Aprovado!" : "Ajuste necessário:"}</strong> ${fmtInline(res.feedback || res.error)}
      ${res.explanation ? `<p style="margin:6px 0 0" class="small-text">${fmtInline(res.explanation)}</p>` : ""}
    </div>`;

  if (res.passed) {
    state.activeSqlChallenge.solved = true;
    renderSqlChallengesList();
    refreshQuickStats();
  }
}

const btnSqlRun = document.getElementById("btn-sql-run");
btnSqlRun.addEventListener("mousedown", (e) => e.preventDefault());
btnSqlRun.addEventListener("click", runSql);
document.getElementById("btn-sql-check").addEventListener("click", checkSql);
document.getElementById("btn-sql-free").addEventListener("click", () => selectSqlChallenge(null));
document.getElementById("btn-sql-hint").addEventListener("click", () => {
  if (!state.activeSqlChallenge) return;
  const box = document.getElementById("sql-ch-hint-box");
  box.innerHTML = `<strong>Dica:</strong> ${fmtInline(state.activeSqlChallenge.hint)}`;
  box.classList.toggle("hidden");
});
document.getElementById("btn-sql-solution").addEventListener("click", () => {
  if (!state.activeSqlChallenge) return;
  document.getElementById("sql-editor").value = state.activeSqlChallenge.solution_sql;
  syncRunButtonLabel("sql-editor", "btn-sql-run");
});
document.getElementById("btn-sql-reset").addEventListener("click", async () => {
  await apiFetch("/api/sql/reset", { method: "POST" });
  await loadSqlSchema();
});
const sqlEditorEl = document.getElementById("sql-editor");
sqlEditorEl.addEventListener("keydown", (e) => {
  if (((e.ctrlKey || e.metaKey) && e.key === "Enter") || e.key === "F5") {
    e.preventDefault();
    runSql();
  }
});
["select", "keyup", "mouseup", "input"].forEach((ev) => {
  sqlEditorEl.addEventListener(ev, () => syncRunButtonLabel("sql-editor", "btn-sql-run"));
});

// ==================== 2B. SQL ARENA (SEM DICAS + CONCEITO RETRÁTIL) ====================
async function initSqlArena() {
  await Promise.all([loadSqlSchema(), loadArenaChallenges()]);
}

async function loadArenaChallenges() {
  const data = await apiFetch("/api/sql-arena/challenges");
  state.arenaChallenges = data.challenges || [];
  state.arenaConceptsLibrary = data.concepts_library || [];
  if (!state.activeArenaConceptId && state.arenaConceptsLibrary.length > 0) {
    state.activeArenaConceptId = state.arenaConceptsLibrary[0].id;
  }
  renderArenaChallengesList();
  if (!state.activeArenaChallenge && state.arenaChallenges.length > 0) {
    selectArenaChallenge(state.arenaChallenges[0]);
  }
}

function renderArenaChallengesList() {
  const el = document.getElementById("arena-challenges-list");
  if (!el) return;

  const solvedCount = state.arenaChallenges.filter((c) => c.solved).length;
  const counterEl = document.getElementById("arena-solved-counter");
  if (counterEl) counterEl.textContent = `(${solvedCount}/${state.arenaChallenges.length})`;

  const basico = state.arenaChallenges.filter((c) => c.track === "basico");
  const inter = state.arenaChallenges.filter((c) => c.track === "intermediario");
  const avancado = state.arenaChallenges.filter((c) => c.track === "avancado");

  const renderItem = (c) => {
    const active = state.activeArenaChallenge && state.activeArenaChallenge.id === c.id;
    return `
      <button class="list-item ${active ? "active" : ""}" data-aid="${esc(c.id)}">
        <span>${esc(c.title)}</span>
        ${c.solved ? '<span class="check-dot" title="Resolvido">✓</span>' : ""}
      </button>`;
  };

  el.innerHTML = `
    <div class="track-heading">Nível 1: Básico — SELECT & NULL (${basico.length})</div>
    ${basico.map(renderItem).join("")}
    <div class="track-heading mid">Nível 2: Intermediário — GROUP BY & JOINs (${inter.length})</div>
    ${inter.map(renderItem).join("")}
    <div class="track-heading advanced">Nível 3: Avançado — CTEs, Window & SARG (${avancado.length})</div>
    ${avancado.map(renderItem).join("")}
  `;
  el.querySelectorAll(".list-item").forEach((btn) => {
    btn.addEventListener("click", () => {
      const ch = state.arenaChallenges.find((x) => x.id === btn.dataset.aid);
      if (ch) selectArenaChallenge(ch);
    });
  });
}

function setArenaConceptOpen(open) {
  const drawer = document.getElementById("arena-concept-drawer");
  const body = document.getElementById("arena-concept-body");
  const btn = document.getElementById("btn-arena-concept-toggle");
  const textEl = document.getElementById("arena-concept-toggle-text");
  if (!drawer || !body || !btn) return;
  drawer.classList.toggle("collapsed", !open);
  body.classList.toggle("hidden", !open);
  btn.setAttribute("aria-expanded", String(open));
  if (textEl) textEl.textContent = open ? "Recolher conceito" : "Abrir conceito";
}

function renderConceptDetailHtml(concept) {
  if (!concept) return '<p class="muted small-text">Selecione um conceito para consultar.</p>';
  const checks = (concept.checklist || []).map((item) => `<li>${fmtInline(item)}</li>`).join("");
  return `
    <p class="concept-summary">${fmtInline(concept.summary)}</p>
    <div class="field-label">Modelo genérico de sintaxe (para relembrar e testar):</div>
    <pre class="concept-code">${esc(concept.syntax)}</pre>
    ${checks ? `<ul class="concept-checklist">${checks}</ul>` : ""}
    ${concept.watch_out ? `<div class="callout warning small-text" style="margin:0"><strong>Atenção:</strong> ${fmtInline(concept.watch_out)}</div>` : ""}
  `;
}

function renderArenaConceptDrawer() {
  const titleEl = document.getElementById("arena-concept-toggle-title");
  const bodyEl = document.getElementById("arena-concept-body");
  if (!titleEl || !bodyEl) return;

  const ch = state.activeArenaChallenge;
  if (ch && ch.concept) {
    titleEl.textContent = `Conceito para Testar: ${ch.concept.title}`;
    bodyEl.innerHTML = renderConceptDetailHtml(ch.concept);
    return;
  }

  // Modo Livre: biblioteca interativa de conceitos (do SELECT básico ao avançado)
  titleEl.textContent = "Conceitos T-SQL para Testar (Básico → Avançado)";
  const lib = state.arenaConceptsLibrary || [];
  const active = lib.find((c) => c.id === state.activeArenaConceptId) || lib[0];
  const pills = lib
    .map(
      (c) =>
        `<button type="button" class="concept-tab-pill ${active && active.id === c.id ? "active" : ""}" data-concept-id="${esc(c.id)}">${esc(c.label)}</button>`
    )
    .join("");
  bodyEl.innerHTML = `
    <div class="concept-tabs">${pills}</div>
    ${renderConceptDetailHtml(active)}
  `;
  bodyEl.querySelectorAll(".concept-tab-pill").forEach((pill) => {
    pill.addEventListener("click", () => {
      state.activeArenaConceptId = pill.dataset.conceptId;
      renderArenaConceptDrawer();
    });
  });
}

function selectArenaChallenge(ch) {
  state.activeArenaChallenge = ch;
  document.getElementById("arena-ch-cat").textContent = ch ? ch.category : "Modo Livre";
  document.getElementById("arena-ch-diff").textContent = ch ? ch.difficulty : "Básico ao Avançado";
  document.getElementById("arena-ch-title").textContent = ch ? ch.title : "Console SQL Sem Dicas (Modo Livre)";
  document.getElementById("arena-ch-desc").innerHTML = ch
    ? fmtInline(ch.description)
    : "Pratique livremente escrevendo consultas T-SQL do zero (do `SELECT` básico até CTEs, Window Functions e SARGability). Use a aba retrátil abaixo se quiser revisar algum conceito.";

  // Sempre começa com editor 100% limpo (sem dicas/código pré-preenchido!)
  document.getElementById("arena-editor").value = "";
  document.getElementById("btn-arena-check").classList.toggle("hidden", !ch);
  document.getElementById("arena-feedback").classList.add("hidden");
  syncRunButtonLabel("arena-editor", "btn-arena-run");

  // Aba de conceito começa retraída em cada novo desafio
  renderArenaConceptDrawer();
  setArenaConceptOpen(false);
  renderArenaChallengesList();
}

function renderArenaExecution(res, opts = {}) {
  renderSqlExecutionInto(res, {
    table: "arena-result-table",
    plan: "arena-plan-view",
    findings: "arena-findings-view",
    compat: "arena-compat-notes",
    meta: "arena-meta",
  }, opts);
}

async function runArenaSql() {
  const { sql, isSelection } = getEditorSqlToExecute("arena-editor");
  document.getElementById("arena-feedback").classList.add("hidden");
  const res = await apiFetch("/api/sql/execute", { method: "POST", body: JSON.stringify({ sql }) });
  renderArenaExecution(res, { isSelection });
  if (res.schema_changed) {
    loadSqlSchema();
  }
}

async function checkArenaSql() {
  if (!state.activeArenaChallenge) return;
  const sql = document.getElementById("arena-editor").value;
  const res = await apiFetch("/api/sql-arena/challenge/check", {
    method: "POST",
    body: JSON.stringify({ challenge_id: state.activeArenaChallenge.id, sql }),
  });
  if (res.execution) renderArenaExecution(res.execution);

  const fb = document.getElementById("arena-feedback");
  fb.classList.remove("hidden");
  fb.innerHTML = `
    <div class="callout ${res.passed ? "success" : "warning"}" style="margin-bottom:14px">
      <strong>${res.passed ? "Desafio Aprovado!" : "Ajuste necessário:"}</strong> ${fmtInline(res.feedback || res.error)}
      ${res.explanation ? `<p style="margin:6px 0 0" class="small-text">${fmtInline(res.explanation)}</p>` : ""}
    </div>`;

  if (res.passed) {
    state.activeArenaChallenge.solved = true;
    renderArenaChallengesList();
    refreshQuickStats();
  }
}

document.getElementById("btn-arena-concept-toggle").addEventListener("click", () => {
  const drawer = document.getElementById("arena-concept-drawer");
  setArenaConceptOpen(drawer.classList.contains("collapsed"));
});
const btnArenaRun = document.getElementById("btn-arena-run");
btnArenaRun.addEventListener("mousedown", (e) => e.preventDefault());
btnArenaRun.addEventListener("click", runArenaSql);
document.getElementById("btn-arena-check").addEventListener("click", checkArenaSql);
document.getElementById("btn-arena-free").addEventListener("click", () => selectArenaChallenge(null));
document.getElementById("btn-arena-clear").addEventListener("click", () => {
  document.getElementById("arena-editor").value = "";
  syncRunButtonLabel("arena-editor", "btn-arena-run");
  document.getElementById("arena-editor").focus();
});
document.getElementById("btn-arena-reset").addEventListener("click", async () => {
  await apiFetch("/api/sql/reset", { method: "POST" });
  await loadSqlSchema();
});
const arenaEditorEl = document.getElementById("arena-editor");
arenaEditorEl.addEventListener("keydown", (e) => {
  if (((e.ctrlKey || e.metaKey) && e.key === "Enter") || e.key === "F5") {
    e.preventDefault();
    runArenaSql();
  }
});
["select", "keyup", "mouseup", "input"].forEach((ev) => {
  arenaEditorEl.addEventListener(ev, () => syncRunButtonLabel("arena-editor", "btn-arena-run"));
});

// ==================== 3. API INTEGRATION LAB ====================
async function initApiLab() {
  const data = await apiFetch("/api/missions");
  state.apiMissions = data.missions;
  renderApiMissionsList();
  if (!state.activeApiMission && state.apiMissions.length > 0) {
    selectApiMission(state.apiMissions[0]);
  }
}

function renderApiMissionsList() {
  const el = document.getElementById("api-missions-list");
  el.innerHTML = state.apiMissions
    .map((m) => {
      const active = state.activeApiMission && state.activeApiMission.id === m.id;
      return `
        <button class="list-item ${active ? "active" : ""}" data-mid="${m.id}">
          <span>${esc(m.title)}</span>
          ${m.solved ? '<span class="check-dot" title="Concluída">✓</span>' : ""}
        </button>`;
    })
    .join("");
  el.querySelectorAll(".list-item").forEach((btn) => {
    btn.addEventListener("click", () => {
      const ms = state.apiMissions.find((x) => x.id === btn.dataset.mid);
      if (ms) selectApiMission(ms);
    });
  });
}

function selectApiMission(ms) {
  state.activeApiMission = ms;
  document.getElementById("api-ms-topic").textContent = ms.topic;
  document.getElementById("api-ms-diff").textContent = ms.difficulty;
  document.getElementById("api-ms-title").textContent = ms.title;
  document.getElementById("api-ms-scenario").innerHTML = fmtInline(ms.scenario);
  document.getElementById("api-method").value = ms.preset.method;
  document.getElementById("api-path").value = ms.preset.path;
  document.getElementById("api-headers").value = JSON.stringify(ms.preset.headers, null, 2);
  document.getElementById("api-body").value = ms.preset.body || "";
  document.getElementById("btn-api-hint").classList.remove("hidden");
  document.getElementById("api-ms-hint-box").classList.add("hidden");
  document.getElementById("api-mission-feedback").classList.add("hidden");
  renderApiMissionsList();
}

async function sendApiRequest() {
  const method = document.getElementById("api-method").value;
  const path = document.getElementById("api-path").value.trim();
  const body = document.getElementById("api-body").value;
  let headers = {};
  try {
    const rawH = document.getElementById("api-headers").value.trim();
    headers = rawH ? JSON.parse(rawH) : {};
  } catch {
    alert("Headers HTTP precisam ser um JSON válido (ex.: {\"Authorization\": \"Bearer tok-admin-2026\"}).");
    return;
  }

  const t0 = performance.now();
  const res = await apiFetch("/api/missions/proxy", {
    method: "POST",
    body: JSON.stringify({
      method,
      path,
      headers,
      body,
      mission_id: state.activeApiMission ? state.activeApiMission.id : null,
    }),
  });
  const ms = Math.round(performance.now() - t0);

  if (res.error) {
    document.getElementById("api-resp-meta").innerHTML = `<span class="status-pill s4">Erro</span>`;
    document.getElementById("api-resp-body").textContent = res.message || res.error;
    return;
  }

  document.getElementById("api-resp-meta").innerHTML = `
    <span class="status-pill ${statusClass(res.status)}">HTTP ${res.status}</span>
    <span class="muted small-text" style="margin-left:8px">${ms} ms</span>`;
  document.getElementById("api-resp-headers").textContent = Object.entries(res.headers || {})
    .map(([k, v]) => `${k}: ${v}`)
    .join("\n");
  document.getElementById("api-resp-body").textContent = res.body || "(204 No Content — corpo vazio)";

  if (res.mission_result) {
    const mr = res.mission_result;
    const fb = document.getElementById("api-mission-feedback");
    fb.classList.remove("hidden");
    fb.innerHTML = `
      <div class="callout ${mr.passed ? "success" : "info"}" style="margin-bottom:14px">
        <strong>${mr.passed ? "Missão Concluída!" : "Progresso da Missão:"}</strong> ${fmtInline(mr.feedback)}
      </div>`;
    if (mr.passed && state.activeApiMission) {
      state.activeApiMission.solved = true;
      renderApiMissionsList();
      refreshQuickStats();
    }
  }
}

document.getElementById("btn-api-send").addEventListener("click", sendApiRequest);
document.getElementById("btn-api-hint").addEventListener("click", () => {
  if (!state.activeApiMission) return;
  const box = document.getElementById("api-ms-hint-box");
  box.innerHTML = `<strong>Dica:</strong> ${fmtInline(state.activeApiMission.hint)}`;
  box.classList.toggle("hidden");
});
document.getElementById("btn-api-reset").addEventListener("click", async () => {
  await apiFetch("/api/mock-api/reset", { method: "POST" });
  document.getElementById("api-mission-feedback").classList.add("hidden");
});

// ==================== 4. FLASHCARDS ====================
async function initFlashcards() {
  const data = await apiFetch("/api/flashcards");
  state.flashcards = data.flashcards;
  renderFlashcards();
}

function renderFlashcards() {
  const cat = document.getElementById("fc-category").value;
  const filtered = cat === "all" ? state.flashcards : state.flashcards.filter((f) => f.category === cat);
  const grid = document.getElementById("flashcards-grid");
  grid.innerHTML = filtered
    .map(
      (f, idx) => `
      <article class="flashcard" data-idx="${idx}">
        <span class="badge">${esc(f.category)}</span>
        <h3>${fmtInline(f.question)}</h3>
        <p class="muted small-text fc-prompt">Clique para revelar resposta...</p>
        <div class="flashcard-answer hidden">
          <p style="margin:0 0 8px">${fmtInline(f.answer)}</p>
          <p class="muted small-text" style="margin:0"><strong>Dica:</strong> ${fmtInline(f.tip)}</p>
        </div>
      </article>`
    )
    .join("");
  grid.querySelectorAll(".flashcard").forEach((card) => {
    card.addEventListener("click", () => {
      card.querySelector(".flashcard-answer").classList.toggle("hidden");
      card.querySelector(".fc-prompt").classList.toggle("hidden");
    });
  });
}

document.getElementById("fc-category").addEventListener("change", renderFlashcards);

// ==================== 5. PROGRESS ====================
async function refreshQuickStats() {
  const p = await apiFetch("/api/progress");
  const qs = document.getElementById("home-quick-stats");
  if (qs) {
    qs.innerHTML = `
      <div class="stat-chip"><strong>${p.quiz_avg_score}%</strong><span>Média nos Simulados</span></div>
      <div class="stat-chip"><strong>${p.sql_solved_count} / ${p.sql_total}</strong><span>Lab SQL Guiado</span></div>
      <div class="stat-chip"><strong>${p.arena_solved_count || 0} / ${p.arena_total || 15}</strong><span>Lab SQL Sem Dicas</span></div>
      <div class="stat-chip"><strong>${p.api_solved_count} / ${p.api_total}</strong><span>Missões API Concluídas</span></div>`;
  }
}

async function loadProgress() {
  const p = await apiFetch("/api/progress");
  document.getElementById("progress-cards").innerHTML = `
    <div class="stat-card"><div class="big">${p.quiz_attempts_count}</div><div class="label">Simulados realizados</div></div>
    <div class="stat-card"><div class="big">${p.quiz_avg_score}%</div><div class="label">Média geral no Quiz</div></div>
    <div class="stat-card"><div class="big">${p.sql_solved_count} / ${p.sql_total}</div><div class="label">Lab SQL Guiado</div></div>
    <div class="stat-card"><div class="big">${p.arena_solved_count || 0} / ${p.arena_total || 15}</div><div class="label">Lab SQL Sem Dicas</div></div>
    <div class="stat-card"><div class="big">${p.api_solved_count} / ${p.api_total}</div><div class="label">Missões de API</div></div>
  `;

  const hist = document.getElementById("progress-history");
  if (!p.recent_quizzes.length) {
    hist.innerHTML = `<p class="muted">Nenhum simulado concluído ainda. Inicie um simulado na primeira aba!</p>`;
  } else {
    const rows = p.recent_quizzes
      .map(
        (r) => `
        <tr>
          <td>${esc(r.created_at)}</td>
          <td>${esc(r.mode)}</td>
          <td>${esc(r.category)}</td>
          <td>${r.correct_answers} / ${r.total_questions}</td>
          <td><strong>${r.score_pct}%</strong></td>
          <td>${formatTime(r.duration_sec)}</td>
        </tr>`
      )
      .join("");
    hist.innerHTML = `
      <table>
        <thead><tr><th>Data</th><th>Modo</th><th>Tema</th><th>Acertos</th><th>Nota</th><th>Tempo</th></tr></thead>
        <tbody>${rows}</tbody>
      </table>`;
  }
}

document.getElementById("btn-progress-reset").addEventListener("click", async () => {
  if (!confirm("Deseja zerar todo o seu histórico de progresso?")) return;
  await apiFetch("/api/progress/reset", { method: "POST" });
  loadProgress();
  refreshQuickStats();
});

// -------------------- Collapsible Sidebars --------------------
const SIDEBAR_STORAGE_KEY = "simulado_sidebars_collapsed_v1";

function loadSidebarPrefs() {
  try {
    const raw = localStorage.getItem(SIDEBAR_STORAGE_KEY);
    const parsed = raw ? JSON.parse(raw) : {};
    return parsed && typeof parsed === "object" ? parsed : {};
  } catch {
    return {};
  }
}

function saveSidebarPrefs(prefs) {
  try {
    localStorage.setItem(SIDEBAR_STORAGE_KEY, JSON.stringify(prefs));
  } catch {
    // Ignore storage errors (e.g., private browsing quota)
  }
}

function applySidebarState(layout, collapsed) {
  layout.classList.toggle("sidebar-collapsed", collapsed);
  const btn = layout.querySelector(".sidebar-toggle-btn");
  if (!btn) return;
  btn.setAttribute("aria-expanded", String(!collapsed));
  btn.title = collapsed
    ? "Expandir painel lateral (Ctrl+B)"
    : "Recolher painel lateral (Ctrl+B)";
  const textEl = btn.querySelector(".sidebar-toggle-text");
  if (textEl) {
    textEl.textContent = collapsed ? "Expandir" : "Recolher";
  }
}

function toggleSidebar(sidebarId) {
  const layout = document.querySelector(`.lab-layout[data-sidebar-id="${sidebarId}"]`);
  if (!layout) return;
  const nextCollapsed = !layout.classList.contains("sidebar-collapsed");
  applySidebarState(layout, nextCollapsed);
  const prefs = loadSidebarPrefs();
  prefs[sidebarId] = nextCollapsed;
  saveSidebarPrefs(prefs);
}

function initCollapsibleSidebars() {
  const prefs = loadSidebarPrefs();
  document.querySelectorAll(".lab-layout[data-sidebar-id]").forEach((layout) => {
    const id = layout.dataset.sidebarId;
    applySidebarState(layout, Boolean(prefs[id]));
    const btn = layout.querySelector(".sidebar-toggle-btn");
    if (btn) {
      btn.addEventListener("click", () => toggleSidebar(id));
    }
  });

  document.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && !e.altKey && !e.shiftKey && e.key.toLowerCase() === "b") {
      const activeLayout = document.querySelector(".tab-panel.active .lab-layout[data-sidebar-id]");
      if (!activeLayout) return;
      e.preventDefault();
      toggleSidebar(activeLayout.dataset.sidebarId);
    }
  });
}

async function loadEnvironmentBanner() {
  try {
    const env = await apiFetch("/api/environment");
    const sub = document.getElementById("env-subtitle");
    if (sub && env.engine) {
      const distroTxt = env.distro && env.distro.pretty_name ? ` • ${env.distro.pretty_name}` : "";
      const rtTxt = env.distro && env.distro.container_engine ? ` (${env.distro.container_engine})` : "";
      sub.textContent = `${env.engine}${distroTxt}${rtTxt}`;
    }
  } catch {
    // Ignore non-critical banner error
  }
}

// Initial load
initCollapsibleSidebars();
loadEnvironmentBanner();
initStudyGuides();
refreshQuickStats();
