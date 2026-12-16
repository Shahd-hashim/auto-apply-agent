const state = {
  profile: null,
  geminiConfigured: false,
  jsonMode: false,
  currentApp: null,
  applications: [],
  trackerFilter: "all",
  trackerSearch: "",
};

const SAMPLE_JD = `Stripe — Machine Learning & Backend Engineering Intern (Summer 2027)

About the Team:
Our Risk & ML Infrastructure team builds real-time fraud detection pipelines and low-latency backend services processing thousands of events per second.

Responsibilities:
- Design and train supervised ML models (PyTorch, scikit-learn, XGBoost) for anomaly detection.
- Build reliable Python/FastAPI or Go microservices and feature pipelines backed by PostgreSQL, Redis, and Kafka.
- Evaluate model precision/recall tradeoffs and deploy containerized inference endpoints using Docker and Kubernetes.

Qualifications:
- Pursuing a B.S. or M.S. in Computer Science, Data Science, or related field.
- Strong Python and SQL skills; familiarity with Go or C++ is a plus.
- Experience with ML frameworks (PyTorch or scikit-learn) and REST/gRPC APIs.`;

function $(id) {
  return document.getElementById(id);
}

function showToast(message, isError = false) {
  const toast = $("toast");
  toast.textContent = message;
  toast.classList.toggle("error", isError);
  toast.classList.remove("hidden");
  clearTimeout(showToast._timer);
  showToast._timer = setTimeout(() => toast.classList.add("hidden"), 3800);
}

async function apiFetch(url, options = {}) {
  const response = await fetch(url, options);
  const contentType = response.headers.get("content-type") || "";
  const body = contentType.includes("application/json")
    ? await response.json()
    : await response.text();
  if (!response.ok) {
    const detail = typeof body === "object" && body.detail ? body.detail : String(body);
    throw new Error(detail || `Request failed (${response.status})`);
  }
  return body;
}

function switchTab(tabName) {
  document.querySelectorAll(".tab-btn").forEach((btn) => {
    const active = btn.dataset.tab === tabName;
    btn.classList.toggle("active", active);
    btn.setAttribute("aria-selected", String(active));
  });
  document.querySelectorAll(".tab-panel").forEach((panel) => {
    panel.classList.toggle("active", panel.id === `tab-${tabName}`);
  });
}

function updateApiBadge(geminiConfigured) {
  state.geminiConfigured = geminiConfigured;
  const badge = $("api-status-badge");
  if (geminiConfigured) {
    badge.textContent = "Gemini Connected";
    badge.className = "status-badge status-ok";
  } else {
    badge.textContent = "Demo Mode Ready (Add GEMINI_API_KEY in .env)";
    badge.className = "status-badge status-warn";
    $("input-demo-mode").checked = true;
  }
}

async function loadProfile() {
  const data = await apiFetch("/api/profile");
  state.profile = data.profile;
  updateApiBadge(data.gemini_configured);
  $("sample-profile-alert").classList.toggle("hidden", !data.is_sample);
  renderProfileForm();
}

function renderProfileForm() {
  const p = state.profile;
  if (!p) return;

  $("prof-name").value = p.full_name || "";
  $("prof-email").value = p.email || "";
  $("prof-phone").value = p.phone || "";
  $("prof-location").value = p.location || "";
  $("prof-linkedin").value = p.linkedin || "";
  $("prof-github").value = p.github || "";
  $("prof-portfolio").value = p.portfolio || "";
  $("prof-tracks").value = (p.target_tracks || []).join(", ");
  $("prof-summary").value = p.summary || "";
  $("prof-json-textarea").value = JSON.stringify(p, null, 2);

  renderEducationList();
  renderSkillsList();
  renderExperienceList();
  renderProjectsList();
}

function makeField(label, value, onInput, multiline = false) {
  const wrap = document.createElement("label");
  wrap.className = "field";
  const span = document.createElement("span");
  span.textContent = label;
  const input = document.createElement(multiline ? "textarea" : "input");
  if (!multiline) input.type = "text";
  else input.rows = 3;
  input.value = value || "";
  input.addEventListener("input", (e) => onInput(e.target.value));
  wrap.append(span, input);
  return wrap;
}

function renderEducationList() {
  const root = $("edu-list");
  root.innerHTML = "";
  (state.profile.education || []).forEach((edu, idx) => {
    const card = document.createElement("div");
    card.className = "item-card";

    const row = document.createElement("div");
    row.className = "three-col";
    row.append(
      makeField("Institution", edu.institution, (v) => (edu.institution = v)),
      makeField("Degree", edu.degree, (v) => (edu.degree = v)),
      makeField("Graduation", edu.graduation, (v) => (edu.graduation = v))
    );

    const row2 = document.createElement("div");
    row2.className = "three-col";
    row2.append(
      makeField("Location", edu.location, (v) => (edu.location = v)),
      makeField("GPA", edu.gpa, (v) => (edu.gpa = v)),
      makeField("Coursework (comma-separated)", (edu.coursework || []).join(", "), (v) => {
        edu.coursework = v.split(",").map((s) => s.trim()).filter(Boolean);
      })
    );

    const removeBtn = document.createElement("button");
    removeBtn.type = "button";
    removeBtn.className = "btn btn-danger btn-sm";
    removeBtn.textContent = "Remove";
    removeBtn.style.alignSelf = "flex-end";
    removeBtn.onclick = () => {
      state.profile.education.splice(idx, 1);
      renderEducationList();
    };

    card.append(row, row2, removeBtn);
    root.appendChild(card);
  });
}

function renderSkillsList() {
  const root = $("skills-list");
  root.innerHTML = "";
  (state.profile.skills || []).forEach((cat, idx) => {
    const card = document.createElement("div");
    card.className = "item-card";
    const row = document.createElement("div");
    row.className = "two-col";
    row.append(
      makeField("Category", cat.category, (v) => (cat.category = v)),
      makeField("Skills (comma-separated)", (cat.items || []).join(", "), (v) => {
        cat.items = v.split(",").map((s) => s.trim()).filter(Boolean);
      })
    );
    const removeBtn = document.createElement("button");
    removeBtn.type = "button";
    removeBtn.className = "btn btn-danger btn-sm";
    removeBtn.textContent = "Remove";
    removeBtn.style.alignSelf = "flex-end";
    removeBtn.onclick = () => {
      state.profile.skills.splice(idx, 1);
      renderSkillsList();
    };
    card.append(row, removeBtn);
    root.appendChild(card);
  });
}

function renderExperienceList() {
  const root = $("exp-list");
  root.innerHTML = "";
  (state.profile.experience || []).forEach((exp, idx) => {
    const card = document.createElement("div");
    card.className = "item-card";
    const row = document.createElement("div");
    row.className = "two-col";
    row.append(
      makeField("Company", exp.company, (v) => (exp.company = v)),
      makeField("Role", exp.role, (v) => (exp.role = v)),
      makeField("Dates", exp.dates, (v) => (exp.dates = v)),
      makeField("Location", exp.location, (v) => (exp.location = v))
    );
    const bulletsField = makeField(
      "Bullets (one per line)",
      (exp.bullets || []).join("\n"),
      (v) => {
        exp.bullets = v.split("\n").map((s) => s.trim()).filter(Boolean);
      },
      true
    );
    const removeBtn = document.createElement("button");
    removeBtn.type = "button";
    removeBtn.className = "btn btn-danger btn-sm";
    removeBtn.textContent = "Remove";
    removeBtn.style.alignSelf = "flex-end";
    removeBtn.onclick = () => {
      state.profile.experience.splice(idx, 1);
      renderExperienceList();
    };
    card.append(row, bulletsField, removeBtn);
    root.appendChild(card);
  });
}

function renderProjectsList() {
  const root = $("proj-list");
  root.innerHTML = "";
  (state.profile.projects || []).forEach((proj, idx) => {
    const card = document.createElement("div");
    card.className = "item-card";
    const row = document.createElement("div");
    row.className = "two-col";
    row.append(
      makeField("Project Name", proj.name, (v) => (proj.name = v)),
      makeField("Tech Stack (comma-separated)", (proj.tech_stack || []).join(", "), (v) => {
        proj.tech_stack = v.split(",").map((s) => s.trim()).filter(Boolean);
      }),
      makeField("Dates", proj.dates, (v) => (proj.dates = v)),
      makeField("Link", proj.link, (v) => (proj.link = v))
    );
    const bulletsField = makeField(
      "Bullets (one per line)",
      (proj.bullets || []).join("\n"),
      (v) => {
        proj.bullets = v.split("\n").map((s) => s.trim()).filter(Boolean);
      },
      true
    );
    const removeBtn = document.createElement("button");
    removeBtn.type = "button";
    removeBtn.className = "btn btn-danger btn-sm";
    removeBtn.textContent = "Remove";
    removeBtn.style.alignSelf = "flex-end";
    removeBtn.onclick = () => {
      state.profile.projects.splice(idx, 1);
      renderProjectsList();
    };
    card.append(row, bulletsField, removeBtn);
    root.appendChild(card);
  });
}

function collectProfileFromForm() {
  if (state.jsonMode) {
    return JSON.parse($("prof-json-textarea").value);
  }
  const p = { ...state.profile };
  p.full_name = $("prof-name").value.trim();
  p.email = $("prof-email").value.trim();
  p.phone = $("prof-phone").value.trim();
  p.location = $("prof-location").value.trim();
  p.linkedin = $("prof-linkedin").value.trim();
  p.github = $("prof-github").value.trim();
  p.portfolio = $("prof-portfolio").value.trim();
  p.target_tracks = $("prof-tracks").value.split(",").map((s) => s.trim()).filter(Boolean);
  p.summary = $("prof-summary").value.trim();
  return p;
}

async function saveProfile() {
  try {
    const payload = collectProfileFromForm();
    const res = await apiFetch("/api/profile", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    state.profile = res.profile;
    $("sample-profile-alert").classList.add("hidden");
    renderProfileForm();
    showToast("Master Profile saved!");
  } catch (err) {
    showToast(err.message, true);
  }
}

function renderTailorResult(app) {
  state.currentApp = app;
  $("result-empty").classList.add("hidden");
  $("result-content").classList.remove("hidden");

  $("res-track-badge").textContent = app.role_track_detected || app.track;
  $("res-title").textContent = `${app.company} — ${app.role_title}`;
  $("res-reasoning").textContent = app.summary_reasoning || "";
  $("res-score").textContent = `${app.match_score}%`;
  $("res-score-bar").style.width = `${app.match_score}%`;

  $("btn-download-pdf").href = `/api/applications/${app.id}/pdf`;
  $("btn-mark-applied").textContent = app.status === "applied" ? "Applied ✓" : "Mark as Applied";
  $("btn-mark-applied").disabled = app.status === "applied";

  const matchedEl = $("res-matched-skills");
  matchedEl.innerHTML = "";
  (app.matched_skills.length ? app.matched_skills : ["None highlighted"]).forEach((s) => {
    const pill = document.createElement("span");
    pill.className = "skill-pill pill-match";
    pill.textContent = s;
    matchedEl.appendChild(pill);
  });

  const missingEl = $("res-missing-skills");
  missingEl.innerHTML = "";
  (app.missing_skills.length ? app.missing_skills : ["No major gaps detected"]).forEach((s) => {
    const pill = document.createElement("span");
    pill.className = "skill-pill pill-miss";
    pill.textContent = s;
    missingEl.appendChild(pill);
  });

  const notesEl = $("res-notes");
  notesEl.innerHTML = "";
  (app.tailoring_notes || []).forEach((n) => {
    const li = document.createElement("li");
    li.textContent = n;
    notesEl.appendChild(li);
  });

  $("resume-preview-frame").src = `/api/applications/${app.id}/preview?t=${Date.now()}`;
  $("res-cover-note").textContent = app.cover_note || "";

  const qaRoot = $("res-qa-list");
  qaRoot.innerHTML = "";
  (app.screening_answers || []).forEach((qa) => {
    const item = document.createElement("div");
    item.className = "qa-item";
    const head = document.createElement("div");
    head.className = "qa-item-head";
    const q = document.createElement("div");
    q.className = "qa-question";
    q.textContent = qa.question;
    const copyBtn = document.createElement("button");
    copyBtn.type = "button";
    copyBtn.className = "btn btn-ghost btn-sm";
    copyBtn.textContent = "Copy";
    copyBtn.onclick = async () => {
      await navigator.clipboard.writeText(qa.answer);
      showToast("Answer copied!");
    };
    head.append(q, copyBtn);
    const a = document.createElement("p");
    a.className = "qa-answer";
    a.textContent = qa.answer;
    item.append(head, a);
    qaRoot.appendChild(item);
  });
}

async function loadApplications() {
  const params = new URLSearchParams();
  if (state.trackerFilter !== "all") params.set("status", state.trackerFilter);
  if (state.trackerSearch.trim()) params.set("q", state.trackerSearch.trim());
  const apps = await apiFetch(`/api/applications?${params.toString()}`);
  state.applications = apps;
  renderTracker(apps);
}

async function refreshStats() {
  const allApps = await apiFetch("/api/applications");
  $("tracker-count-pill").textContent = String(allApps.length);
  $("stat-total").textContent = String(allApps.length);
  $("stat-draft").textContent = String(allApps.filter((a) => a.status === "draft").length);
  $("stat-applied").textContent = String(allApps.filter((a) => a.status === "applied").length);
  $("stat-interview").textContent = String(allApps.filter((a) => a.status === "interview").length);
  if (allApps.length) {
    const avg = Math.round(allApps.reduce((acc, a) => acc + a.match_score, 0) / allApps.length);
    $("stat-avg").textContent = `${avg}%`;
  } else {
    $("stat-avg").textContent = "--%";
  }
}

function renderTracker(apps) {
  const tbody = $("tracker-tbody");
  tbody.innerHTML = "";
  if (!apps.length) {
    const tr = document.createElement("tr");
    const td = document.createElement("td");
    td.colSpan = 7;
    td.className = "muted";
    td.textContent = "No tailored applications yet. Tailor your first internship on the Tailor & Apply tab!";
    tr.appendChild(td);
    tbody.appendChild(tr);
    return;
  }

  apps.forEach((app) => {
    const tr = document.createElement("tr");

    const tdCompany = document.createElement("td");
    tdCompany.textContent = app.company;
    tdCompany.style.fontWeight = "600";

    const tdRole = document.createElement("td");
    tdRole.textContent = app.role_title;

    const tdTrack = document.createElement("td");
    tdTrack.textContent = app.role_track_detected || app.track;

    const tdScore = document.createElement("td");
    tdScore.textContent = `${app.match_score}%`;
    tdScore.style.fontWeight = "700";

    const tdStatus = document.createElement("td");
    const sel = document.createElement("select");
    sel.className = "status-select";
    ["draft", "applied", "interview", "offer", "rejected"].forEach((st) => {
      const opt = document.createElement("option");
      opt.value = st;
      opt.textContent = st.charAt(0).toUpperCase() + st.slice(1);
      opt.selected = app.status === st;
      sel.appendChild(opt);
    });
    sel.onchange = async () => {
      try {
        await apiFetch(`/api/applications/${app.id}`, {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ status: sel.value }),
        });
        await refreshStats();
        showToast(`Updated ${app.company} to ${sel.value}`);
      } catch (err) {
        showToast(err.message, true);
      }
    };
    tdStatus.appendChild(sel);

    const tdDate = document.createElement("td");
    tdDate.textContent = new Date(app.created_at).toLocaleDateString();

    const tdActions = document.createElement("td");
    const actWrap = document.createElement("div");
    actWrap.className = "actions-row";

    const viewBtn = document.createElement("button");
    viewBtn.type = "button";
    viewBtn.className = "btn btn-secondary btn-sm";
    viewBtn.textContent = "View";
    viewBtn.onclick = () => {
      renderTailorResult(app);
      switchTab("tailor");
    };

    const pdfLink = document.createElement("a");
    pdfLink.className = "btn btn-ghost btn-sm";
    pdfLink.textContent = "PDF";
    pdfLink.href = `/api/applications/${app.id}/pdf`;
    pdfLink.target = "_blank";

    const delBtn = document.createElement("button");
    delBtn.type = "button";
    delBtn.className = "btn btn-danger btn-sm";
    delBtn.textContent = "Delete";
    delBtn.onclick = async () => {
      await apiFetch(`/api/applications/${app.id}`, { method: "DELETE" });
      await Promise.all([loadApplications(), refreshStats()]);
      showToast(`Deleted ${app.company}`);
    };

    actWrap.append(viewBtn, pdfLink, delBtn);
    tdActions.appendChild(actWrap);

    tr.append(tdCompany, tdRole, tdTrack, tdScore, tdStatus, tdDate, tdActions);
    tbody.appendChild(tr);
  });
}

function wireEvents() {
  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      switchTab(btn.dataset.tab);
      if (btn.dataset.tab === "tracker") {
        loadApplications();
        refreshStats();
      }
    });
  });

  $("btn-load-sample-jd").addEventListener("click", () => {
    $("input-company").value = "Stripe";
    $("input-role").value = "Machine Learning & Backend Engineering Intern";
    $("input-track").value = "auto";
    $("input-jd").value = SAMPLE_JD;
  });

  $("btn-fetch-jd").addEventListener("click", async () => {
    const url = $("input-url").value.trim();
    if (!url) {
      showToast("Enter a job posting URL first.", true);
      return;
    }
    const btn = $("btn-fetch-jd");
    btn.disabled = true;
    btn.textContent = "Fetching...";
    try {
      const data = await apiFetch("/api/fetch-job", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ url }),
      });
      $("input-jd").value = data.job_description;
      showToast("Fetched job description text!");
    } catch (err) {
      showToast(err.message, true);
    } finally {
      btn.disabled = false;
      btn.textContent = "Fetch JD";
    }
  });

  $("tailor-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const btn = $("btn-tailor");
    btn.disabled = true;
    btn.textContent = "Tailoring & Compiling PDF...";
    try {
      const payload = {
        company: $("input-company").value.trim(),
        role_title: $("input-role").value.trim(),
        job_url: $("input-url").value.trim(),
        job_description: $("input-jd").value.trim(),
        track: $("input-track").value,
        demo_mode: $("input-demo-mode").checked,
      };
      const record = await apiFetch("/api/tailor", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      renderTailorResult(record);
      await Promise.all([loadApplications(), refreshStats()]);
      if (record.notes && record.notes.includes("PDF generation warning")) {
        showToast("Tailored! (PDF warning — check Notes/browser setup)", true);
      } else {
        showToast(`Tailored resume ready for ${record.company}!`);
      }
    } catch (err) {
      showToast(err.message, true);
    } finally {
      btn.disabled = false;
      btn.textContent = "Tailor Resume & Generate PDF";
    }
  });

  $("btn-mark-applied").addEventListener("click", async () => {
    if (!state.currentApp) return;
    try {
      const updated = await apiFetch(`/api/applications/${state.currentApp.id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ status: "applied" }),
      });
      renderTailorResult(updated);
      await Promise.all([loadApplications(), refreshStats()]);
      showToast(`Marked ${updated.company} as Applied!`);
    } catch (err) {
      showToast(err.message, true);
    }
  });

  $("btn-open-preview-tab").addEventListener("click", () => {
    if (!state.currentApp) return;
    window.open(`/api/applications/${state.currentApp.id}/preview`, "_blank", "noopener");
  });

  $("btn-copy-cover").addEventListener("click", async () => {
    const text = $("res-cover-note").textContent;
    if (!text) return;
    await navigator.clipboard.writeText(text);
    showToast("Cover note copied!");
  });

  $("cv-file-input").addEventListener("change", async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const formData = new FormData();
    formData.append("file", file);
    showToast("Parsing CV with Gemini...");
    try {
      const res = await apiFetch("/api/profile/import-cv", {
        method: "POST",
        body: formData,
      });
      state.profile = res.profile;
      $("sample-profile-alert").classList.add("hidden");
      renderProfileForm();
      showToast("CV imported into Master Profile!");
    } catch (err) {
      showToast(err.message, true);
    } finally {
      e.target.value = "";
    }
  });

  $("btn-toggle-json").addEventListener("click", () => {
    state.jsonMode = !state.jsonMode;
    $("profile-form-view").classList.toggle("hidden", state.jsonMode);
    $("profile-json-view").classList.toggle("hidden", !state.jsonMode);
    $("btn-toggle-json").textContent = state.jsonMode
      ? "Switch to Form Editor"
      : "Switch to JSON Editor";
    if (state.jsonMode) {
      $("prof-json-textarea").value = JSON.stringify(collectProfileFromFormSafe(), null, 2);
    }
  });

  function collectProfileFromFormSafe() {
    const prev = state.jsonMode;
    state.jsonMode = false;
    const val = collectProfileFromForm();
    state.jsonMode = prev;
    return val;
  }

  $("btn-save-profile").addEventListener("click", saveProfile);

  $("btn-add-edu").addEventListener("click", () => {
    state.profile.education.push({
      institution: "",
      degree: "",
      location: "",
      graduation: "",
      gpa: "",
      coursework: [],
    });
    renderEducationList();
  });

  $("btn-add-skill").addEventListener("click", () => {
    state.profile.skills.push({ category: "", items: [] });
    renderSkillsList();
  });

  $("btn-add-exp").addEventListener("click", () => {
    state.profile.experience.push({
      company: "",
      role: "",
      location: "",
      dates: "",
      bullets: [],
    });
    renderExperienceList();
  });

  $("btn-add-proj").addEventListener("click", () => {
    state.profile.projects.push({
      name: "",
      tech_stack: [],
      dates: "",
      link: "",
      bullets: [],
    });
    renderProjectsList();
  });

  $("tracker-search").addEventListener("input", (e) => {
    state.trackerSearch = e.target.value;
    loadApplications();
  });

  $("tracker-filters").addEventListener("click", (e) => {
    const btn = e.target.closest(".pill-btn");
    if (!btn) return;
    state.trackerFilter = btn.dataset.status;
    document.querySelectorAll("#tracker-filters .pill-btn").forEach((el) => {
      el.classList.toggle("active", el === btn);
    });
    loadApplications();
  });
}

async function init() {
  wireEvents();
  try {
    await Promise.all([loadProfile(), loadApplications(), refreshStats()]);
  } catch (err) {
    showToast(err.message, true);
  }
}

init();
