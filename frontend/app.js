const state = {
  profile: null,
  geminiConfigured: false,
  jsonMode: false,
  currentApp: null,
  applications: [],
  trackerFilter: "all",
  trackerSearch: "",
  discoveryConfig: null,
  feedJobs: [],
  feedRegion: "all",
  feedTrack: "all",
  feedStatus: "active",
  feedSearch: "",
  activeModalJobId: null,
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
      } else if (btn.dataset.tab === "feed") {
        loadDiscoveryJobs();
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

  // --- Stage 2: Job Feed events ---
  $("btn-toggle-sources").addEventListener("click", () => {
    $("feed-sources-panel").classList.toggle("hidden");
  });

  $("btn-save-sources").addEventListener("click", saveDiscoveryConfig);

  $("btn-add-wl").addEventListener("click", () => {
    if (!state.discoveryConfig) return;
    const provider = $("wl-provider").value;
    const name = $("wl-name").value.trim();
    const slug = $("wl-slug").value.trim().toLowerCase();
    const region_hint = $("wl-region").value.trim();
    if (!name || !slug) {
      showToast("Enter both company name and ATS board slug.", true);
      return;
    }
    state.discoveryConfig.watchlist.push({ provider, name, slug, region_hint, enabled: true });
    $("wl-name").value = "";
    $("wl-slug").value = "";
    $("wl-region").value = "";
    renderWatchlistChips();
    showToast(`Added ${name} — click Save Sources & Watchlist to keep it.`);
  });

  $("btn-add-gh-repo").addEventListener("click", () => {
    if (!state.discoveryConfig) return;
    const name = $("gh-repo-name").value.trim();
    const raw_url = $("gh-repo-url").value.trim();
    const region_hint = $("gh-repo-region").value.trim();
    if (!name || !raw_url.startsWith("http")) {
      showToast("Enter a repo name and valid raw README.md URL.", true);
      return;
    }
    const id = name.toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_|_$/g, "").slice(0, 40) || "custom_repo";
    state.discoveryConfig.github_repos = state.discoveryConfig.github_repos || [];
    state.discoveryConfig.github_repos.push({ id, name, raw_url, region_hint, default_track: "", enabled: true });
    $("gh-repo-name").value = "";
    $("gh-repo-url").value = "";
    $("gh-repo-region").value = "";
    renderGithubRepoChips();
    showToast(`Added ${name} — click Save Sources & Watchlist to keep it.`);
  });

  $("btn-sync-feed").addEventListener("click", syncFeed);
  $("btn-verify-links").addEventListener("click", verifyFeedLinks);
  $("btn-deep-score").addEventListener("click", deepScoreFeed);

  $("btn-close-job-modal").addEventListener("click", closeJobDetailModal);
  $("job-detail-modal").addEventListener("click", (e) => {
    if (e.target === $("job-detail-modal")) closeJobDetailModal();
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && !$("job-detail-modal").classList.contains("hidden")) {
      closeJobDetailModal();
    }
  });
  $("btn-modal-fetch-jd").addEventListener("click", fetchModalJobDetails);

  $("feed-search").addEventListener("input", (e) => {
    state.feedSearch = e.target.value;
    loadDiscoveryJobs();
  });

  $("feed-track").addEventListener("change", (e) => {
    state.feedTrack = e.target.value;
    loadDiscoveryJobs();
  });

  $("feed-region-filters").addEventListener("click", (e) => {
    const btn = e.target.closest(".pill-btn");
    if (!btn) return;
    state.feedRegion = btn.dataset.region;
    document.querySelectorAll("#feed-region-filters .pill-btn").forEach((el) => {
      el.classList.toggle("active", el === btn);
    });
    loadDiscoveryJobs();
  });

  $("feed-status-filters").addEventListener("click", (e) => {
    const btn = e.target.closest(".pill-btn");
    if (!btn) return;
    state.feedStatus = btn.dataset.status;
    document.querySelectorAll("#feed-status-filters .pill-btn").forEach((el) => {
      el.classList.toggle("active", el === btn);
    });
    loadDiscoveryJobs();
  });
}

// --- Stage 2: Discovery Feed Logic ---

async function loadDiscoveryConfig() {
  const cfg = await apiFetch("/api/discovery/config");
  state.discoveryConfig = cfg;
  $("cfg-simplify").checked = Boolean(cfg.enable_simplify);
  $("cfg-remotive").checked = Boolean(cfg.enable_remotive);
  $("cfg-arbeitnow").checked = Boolean(cfg.enable_arbeitnow);
  $("cfg-watchlist").checked = Boolean(cfg.enable_watchlist);
  $("cfg-github-repos").checked = cfg.enable_github_repos !== false;
  $("cfg-include-all").checked = Boolean(cfg.include_all_regions);
  $("cfg-intern-only").checked = Boolean(cfg.internship_only);
  renderWatchlistChips();
  renderGithubRepoChips();
}

function renderGithubRepoChips() {
  const root = $("gh-repo-list");
  root.innerHTML = "";
  const list = state.discoveryConfig?.github_repos || [];
  list.forEach((repo, idx) => {
    const chip = document.createElement("div");
    chip.className = "wl-chip";
    const toggle = document.createElement("input");
    toggle.type = "checkbox";
    toggle.checked = repo.enabled !== false;
    toggle.onchange = () => (repo.enabled = toggle.checked);
    const label = document.createElement("span");
    label.textContent = `${repo.name}${repo.region_hint ? " · " + repo.region_hint : ""}`;
    const rm = document.createElement("button");
    rm.type = "button";
    rm.textContent = "×";
    rm.title = "Remove repo feed";
    rm.onclick = () => {
      state.discoveryConfig.github_repos.splice(idx, 1);
      renderGithubRepoChips();
    };
    chip.append(toggle, label, rm);
    root.appendChild(chip);
  });
}

function renderWatchlistChips() {
  const root = $("wl-list");
  root.innerHTML = "";
  const list = state.discoveryConfig?.watchlist || [];
  list.forEach((item, idx) => {
    const chip = document.createElement("div");
    chip.className = "wl-chip";
    const toggle = document.createElement("input");
    toggle.type = "checkbox";
    toggle.checked = item.enabled !== false;
    toggle.onchange = () => (item.enabled = toggle.checked);
    const label = document.createElement("span");
    label.textContent = `${item.name} (${item.provider}:${item.slug})${item.region_hint ? " · " + item.region_hint : ""}`;
    const rm = document.createElement("button");
    rm.type = "button";
    rm.textContent = "×";
    rm.title = "Remove company";
    rm.onclick = () => {
      state.discoveryConfig.watchlist.splice(idx, 1);
      renderWatchlistChips();
    };
    chip.append(toggle, label, rm);
    root.appendChild(chip);
  });
}

async function saveDiscoveryConfig() {
  if (!state.discoveryConfig) return;
  const payload = {
    ...state.discoveryConfig,
    enable_simplify: $("cfg-simplify").checked,
    enable_remotive: $("cfg-remotive").checked,
    enable_arbeitnow: $("cfg-arbeitnow").checked,
    enable_watchlist: $("cfg-watchlist").checked,
    enable_github_repos: $("cfg-github-repos").checked,
    include_all_regions: $("cfg-include-all").checked,
    internship_only: $("cfg-intern-only").checked,
  };
  try {
    const saved = await apiFetch("/api/discovery/config", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    state.discoveryConfig = saved;
    renderWatchlistChips();
    renderGithubRepoChips();
    showToast("Saved discovery sources & watchlist!");
  } catch (err) {
    showToast(err.message, true);
  }
}

async function syncFeed() {
  const btn = $("btn-sync-feed");
  btn.disabled = true;
  btn.textContent = "Syncing Sources...";
  try {
    const summary = await apiFetch("/api/discovery/sync", { method: "POST" });
    const bar = $("feed-sync-summary");
    bar.innerHTML = "";
    const head = document.createElement("strong");
    head.style.color = "#e5e7eb";
    head.textContent = `Synced ${summary.total_kept} matching internships (${summary.new_jobs} new, ${summary.updated_jobs} updated) from ${summary.total_fetched} scanned`;
    bar.appendChild(head);
    const activeSources = (summary.sources || []).filter((s) => s.kept > 0 || s.error);
    activeSources.slice(0, 14).forEach((s) => {
      const pill = document.createElement("span");
      pill.className = s.error ? "region-pill" : "region-pill region-remote";
      pill.textContent = s.error ? `${s.source}: err` : `${s.source}: ${s.kept}`;
      bar.appendChild(pill);
    });
    bar.classList.remove("hidden");
    await loadDiscoveryJobs();
    showToast(`Feed updated — ${summary.new_jobs} new internships found!`);
  } catch (err) {
    showToast(err.message, true);
  } finally {
    btn.disabled = false;
    btn.textContent = "Refresh Feed";
  }
}

async function deepScoreFeed() {
  const btn = $("btn-deep-score");
  btn.disabled = true;
  btn.textContent = "Deep Scoring...";
  try {
    const demoMode = !state.geminiConfigured || $("input-demo-mode").checked;
    const updated = await apiFetch("/api/discovery/deep-score", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ top_n: 8, demo_mode: demoMode }),
    });
    await loadDiscoveryJobs();
    showToast(`AI deep-scored ${updated.length} internships!`);
  } catch (err) {
    showToast(err.message, true);
  } finally {
    btn.disabled = false;
    btn.textContent = "AI Deep Score Top 8";
  }
}

async function loadDiscoveryJobs() {
  const params = new URLSearchParams();
  if (state.feedRegion !== "all") params.set("region", state.feedRegion);
  if (state.feedTrack !== "all") params.set("track", state.feedTrack);
  if (state.feedStatus) params.set("status", state.feedStatus);
  if (state.feedSearch.trim()) params.set("q", state.feedSearch.trim());
  const data = await apiFetch(`/api/discovery/jobs?${params.toString()}`);
  state.feedJobs = data.jobs || [];
  const counts = data.counts || {};
  $("feed-count-pill").textContent = String(counts.active ?? state.feedJobs.length);
  renderFeedJobs(state.feedJobs);
}

function formatSourceLabel(source) {
  const map = {
    simplify2027: "Simplify 2027",
    remotive: "Remotive",
    arbeitnow: "Arbeitnow",
    "github:jobright_swe": "Jobright SWE",
    "github:jobright_data_ai": "Jobright Data/AI",
    "github:egypt_guide": "Egypt Guide",
    "github:speedyapply_ai_intl": "SpeedyApply AI (Intl)",
    "github:speedyapply_swe_intl": "SpeedyApply SWE (Intl)",
    "github:speedyapply_ai_us": "SpeedyApply AI (US)",
    "github:speedyapply_swe_us": "SpeedyApply SWE (US)",
    "github:vanshb03_2027": "Vansh 2027",
  };
  if (map[source]) return map[source];
  if (source && source.includes(":")) {
    const [prefix, slug] = source.split(":", 2);
    return `${prefix.charAt(0).toUpperCase() + prefix.slice(1)} · ${slug}`;
  }
  return source || "Unknown";
}

function formatDateOrFallback(isoStr) {
  if (!isoStr) return "Date unlisted";
  const d = new Date(isoStr);
  if (Number.isNaN(d.getTime())) return isoStr;
  return d.toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" });
}

function buildLinkStatusBadge(linkStatus) {
  const span = document.createElement("span");
  if (linkStatus === "live") {
    span.className = "link-pill link-pill-live";
    span.textContent = "Live ✓";
  } else if (linkStatus === "closed") {
    span.className = "link-pill link-pill-closed";
    span.textContent = "Expired ✕";
  } else if (linkStatus === "unknown") {
    span.className = "link-pill link-pill-unknown";
    span.textContent = "Unverified";
  } else {
    span.className = "link-pill";
    span.textContent = "Unchecked";
  }
  return span;
}

function getScoreBadgeInfo(job) {
  const hasAi = job.ai_score !== null && job.ai_score !== undefined;
  if (job.feed_status === "tailored" && hasAi) {
    return { value: job.ai_score, label: "Tailored", isAi: true, title: "Synced from your tailored CV match score" };
  }
  if (hasAi) {
    return { value: job.ai_score, label: "AI Fit", isAi: true, title: "Scored by Gemini against your Master Profile" };
  }
  return {
    value: job.local_score,
    label: "Est.",
    isAi: false,
    title: "Quick local heuristic estimate (click AI Deep Score or Tailor for exact score)",
  };
}

async function verifyFeedLinks() {
  const btn = $("btn-verify-links");
  btn.disabled = true;
  btn.textContent = "Checking Links...";
  try {
    const res = await apiFetch("/api/discovery/verify-links", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ limit: 25 }),
    });
    await loadDiscoveryJobs();
    showToast(`Checked ${res.checked} links: ${res.live} live, ${res.closed} expired hidden, ${res.unknown} unverified.`);
  } catch (err) {
    showToast(err.message, true);
  } finally {
    btn.disabled = false;
    btn.textContent = "Verify Links";
  }
}

function openJobDetailModal(job) {
  state.activeModalJobId = job.id;
  $("modal-job-company").textContent = job.company;
  $("modal-job-title").textContent = job.role_title;

  const meta = $("modal-job-meta");
  meta.innerHTML = "";
  const srcBadge = document.createElement("span");
  srcBadge.className = "source-badge";
  srcBadge.textContent = formatSourceLabel(job.source);
  meta.appendChild(srcBadge);

  const locSpan = document.createElement("span");
  locSpan.textContent = `📍 ${job.location || "Unspecified"}`;
  meta.appendChild(locSpan);

  const dateSpan = document.createElement("span");
  dateSpan.textContent = `🗓 Posted: ${formatDateOrFallback(job.posted_at)}`;
  meta.appendChild(dateSpan);

  if (job.sponsorship) {
    const sp = document.createElement("span");
    sp.className = "region-pill";
    sp.textContent = job.sponsorship;
    meta.appendChild(sp);
  }
  meta.appendChild(buildLinkStatusBadge(job.link_status));

  const scoreInfo = getScoreBadgeInfo(job);
  $("modal-job-score-val").textContent = `${scoreInfo.value}%`;
  $("modal-job-score-lbl").textContent = scoreInfo.label;
  $("modal-job-score-badge").className = scoreInfo.isAi ? "job-score-badge ai-scored" : "job-score-badge";
  $("modal-job-score-badge").title = scoreInfo.title;
  $("modal-job-verdict").textContent =
    job.ai_verdict ||
    "Quick local estimate based on title and cached description. Click 'Fetch Full JD & Check Link' or 'AI Deep Score Top 8' for deeper analysis.";

  const matchedEl = $("modal-job-matched");
  matchedEl.innerHTML = "";
  (job.matched_skills?.length ? job.matched_skills : ["None extracted yet"]).forEach((s) => {
    const p = document.createElement("span");
    p.className = "skill-pill pill-match";
    p.textContent = s;
    matchedEl.appendChild(p);
  });

  const missingEl = $("modal-job-missing");
  missingEl.innerHTML = "";
  (job.missing_skills?.length ? job.missing_skills : ["No gaps extracted yet"]).forEach((s) => {
    const p = document.createElement("span");
    p.className = "skill-pill pill-miss";
    p.textContent = s;
    missingEl.appendChild(p);
  });

  $("modal-job-desc").textContent =
    job.description || "No description cached yet. Click 'Fetch Full JD & Check Link' above.";

  const urlEl = $("modal-job-url");
  urlEl.href = job.job_url || "#";
  urlEl.textContent = job.job_url || "No URL";

  const openEl = $("btn-modal-open");
  openEl.href = job.job_url || "#";
  openEl.classList.toggle("hidden", !job.job_url);

  $("btn-modal-tailor").onclick = async () => {
    closeJobDetailModal();
    await triggerOneClickTailor(job);
  };
  $("btn-modal-load-form").onclick = () => {
    closeJobDetailModal();
    loadJobIntoTailorForm(job);
  };
  const isSaved = job.feed_status === "saved";
  $("btn-modal-save").textContent = isSaved ? "Saved ★" : "Save ☆";
  $("btn-modal-save").onclick = async () => {
    const updated = await apiFetch(`/api/discovery/jobs/${job.id}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ feed_status: isSaved ? "new" : "saved" }),
    });
    await loadDiscoveryJobs();
    openJobDetailModal(updated);
  };
  $("btn-modal-dismiss").onclick = async () => {
    await apiFetch(`/api/discovery/jobs/${job.id}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ feed_status: "dismissed" }),
    });
    closeJobDetailModal();
    await loadDiscoveryJobs();
  };

  $("job-detail-modal").classList.remove("hidden");
}

function closeJobDetailModal() {
  state.activeModalJobId = null;
  $("job-detail-modal").classList.add("hidden");
}

async function fetchModalJobDetails() {
  if (!state.activeModalJobId) return;
  const btn = $("btn-modal-fetch-jd");
  btn.disabled = true;
  btn.textContent = "Fetching...";
  try {
    const updated = await apiFetch(`/api/discovery/jobs/${state.activeModalJobId}/fetch-details`, {
      method: "POST",
    });
    await loadDiscoveryJobs();
    openJobDetailModal(updated);
    if (updated.link_status === "closed") {
      showToast("This posting appears closed/expired and is now hidden from the active feed.", true);
    } else if (updated.link_status === "live") {
      showToast("Verified live link & updated full job description!");
    } else {
      showToast("Site blocked automated check — click Open Posting to inspect in browser.", true);
    }
  } catch (err) {
    showToast(err.message, true);
  } finally {
    btn.disabled = false;
    btn.textContent = "Fetch Full JD & Check Link";
  }
}

async function triggerOneClickTailor(job, btnEl = null) {
  if (btnEl) {
    btnEl.disabled = true;
    btnEl.textContent = "Tailoring...";
  }
  try {
    const demoMode = !state.geminiConfigured || $("input-demo-mode").checked;
    const record = await apiFetch(`/api/discovery/jobs/${job.id}/tailor`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ track: "auto", demo_mode: demoMode }),
    });
    renderTailorResult(record);
    await Promise.all([loadDiscoveryJobs(), loadApplications(), refreshStats()]);
    switchTab("tailor");
    showToast(`Tailored resume ready for ${job.company}! (${record.match_score}% match)`);
  } catch (err) {
    showToast(err.message, true);
  } finally {
    if (btnEl) {
      btnEl.disabled = false;
      btnEl.textContent = job.feed_status === "tailored" ? "Tailor Again" : "1-Click Tailor";
    }
  }
}

function loadJobIntoTailorForm(job) {
  $("input-company").value = job.company;
  $("input-role").value = job.role_title;
  $("input-url").value = job.job_url || "";
  $("input-jd").value = job.description || `${job.company} — ${job.role_title} (${job.location})`;
  $("input-track").value =
    job.track === "AI / ML / Data Science" || job.track === "Backend SWE" ? job.track : "auto";
  switchTab("tailor");
  showToast(`Loaded ${job.company} into Tailor form`);
}

function renderFeedJobs(jobs) {
  const root = $("feed-jobs-list");
  root.innerHTML = "";
  if (!jobs.length) {
    const empty = document.createElement("div");
    empty.className = "empty-state";
    empty.style.gridColumn = "1 / -1";
    empty.innerHTML =
      `<div class="empty-icon">⌕</div>` +
      `<h3>No internships match this view yet</h3>` +
      `<p>Click <strong>Refresh Feed</strong> to pull fresh Remote &amp; Egypt internships from SimplifyJobs, Jobright, SpeedyApply, Egypt Guide, Remotive, Arbeitnow, and your ATS watchlist.</p>`;
    root.appendChild(empty);
    return;
  }

  jobs.forEach((job) => {
    const card = document.createElement("article");
    card.className = "job-card";

    const top = document.createElement("div");
    top.className = "job-card-top";

    const info = document.createElement("div");
    const comp = document.createElement("div");
    comp.className = "job-company";
    comp.textContent = job.company;

    const title = document.createElement("h3");
    title.className = "job-title";
    title.textContent = job.role_title;

    const meta = document.createElement("div");
    meta.className = "job-meta";
    meta.textContent = `${job.location || "Unspecified"} · ${job.track}`;

    const metaRow = document.createElement("div");
    metaRow.className = "job-meta-row";
    const srcBadge = document.createElement("span");
    srcBadge.className = "source-badge";
    srcBadge.textContent = formatSourceLabel(job.source);
    const dateSpan = document.createElement("span");
    dateSpan.textContent = `Posted: ${formatDateOrFallback(job.posted_at)}`;
    metaRow.append(srcBadge, dateSpan, buildLinkStatusBadge(job.link_status));
    if (job.sponsorship) {
      const sp = document.createElement("span");
      sp.className = "region-pill";
      sp.textContent = job.sponsorship;
      metaRow.appendChild(sp);
    }

    info.append(comp, title, meta, metaRow);

    const scoreInfo = getScoreBadgeInfo(job);
    const scoreBox = document.createElement("div");
    scoreBox.className = scoreInfo.isAi ? "job-score-badge ai-scored" : "job-score-badge";
    scoreBox.title = scoreInfo.title;
    const scoreVal = document.createElement("strong");
    scoreVal.textContent = `${scoreInfo.value}%`;
    const scoreLbl = document.createElement("span");
    scoreLbl.textContent = scoreInfo.label;
    scoreBox.append(scoreVal, scoreLbl);

    top.append(info, scoreBox);

    const pills = document.createElement("div");
    pills.className = "pill-wrap";
    (job.region_tags || []).forEach((tag) => {
      const rp = document.createElement("span");
      rp.className =
        tag === "egypt" || tag === "mena"
          ? "region-pill region-egypt"
          : tag === "remote"
          ? "region-pill region-remote"
          : "region-pill";
      rp.textContent = tag.toUpperCase();
      pills.appendChild(rp);
    });
    (job.matched_skills || []).slice(0, 4).forEach((s) => {
      const sp = document.createElement("span");
      sp.className = "skill-pill pill-match";
      sp.textContent = s;
      pills.appendChild(sp);
    });
    (job.missing_skills || []).slice(0, 3).forEach((s) => {
      const mp = document.createElement("span");
      mp.className = "skill-pill pill-miss";
      mp.textContent = `- ${s}`;
      pills.appendChild(mp);
    });

    card.append(top, pills);

    if (job.description) {
      const snippet = document.createElement("p");
      snippet.className = "job-desc-snippet";
      snippet.textContent = job.description;
      card.appendChild(snippet);
    }

    if (job.ai_verdict) {
      const verdict = document.createElement("div");
      verdict.className = "job-verdict";
      verdict.textContent = job.ai_verdict;
      card.appendChild(verdict);
    }

    const actions = document.createElement("div");
    actions.className = "job-actions";

    const detailsBtn = document.createElement("button");
    detailsBtn.type = "button";
    detailsBtn.className = "btn btn-secondary btn-sm";
    detailsBtn.textContent = "Details";
    detailsBtn.onclick = () => openJobDetailModal(job);

    const tailorBtn = document.createElement("button");
    tailorBtn.type = "button";
    tailorBtn.className = "btn btn-primary btn-sm";
    tailorBtn.textContent = job.feed_status === "tailored" ? "Tailor Again" : "1-Click Tailor";
    tailorBtn.onclick = () => triggerOneClickTailor(job, tailorBtn);

    const loadFormBtn = document.createElement("button");
    loadFormBtn.type = "button";
    loadFormBtn.className = "btn btn-ghost btn-sm";
    loadFormBtn.textContent = "Load in Form";
    loadFormBtn.onclick = () => loadJobIntoTailorForm(job);

    actions.append(detailsBtn, tailorBtn, loadFormBtn);

    if (job.job_url) {
      const openLink = document.createElement("a");
      openLink.className = "btn btn-ghost btn-sm";
      openLink.href = job.job_url;
      openLink.target = "_blank";
      openLink.rel = "noopener";
      openLink.textContent = "Open ↗";
      actions.appendChild(openLink);
    }

    const saveBtn = document.createElement("button");
    saveBtn.type = "button";
    saveBtn.className = "btn btn-ghost btn-sm";
    const isSaved = job.feed_status === "saved";
    saveBtn.textContent = isSaved ? "Saved ★" : "Save ☆";
    saveBtn.onclick = async () => {
      await apiFetch(`/api/discovery/jobs/${job.id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ feed_status: isSaved ? "new" : "saved" }),
      });
      await loadDiscoveryJobs();
    };
    actions.appendChild(saveBtn);

    if (job.feed_status !== "dismissed") {
      const dismissBtn = document.createElement("button");
      dismissBtn.type = "button";
      dismissBtn.className = "btn btn-danger btn-sm";
      dismissBtn.textContent = "Dismiss";
      dismissBtn.onclick = async () => {
        await apiFetch(`/api/discovery/jobs/${job.id}`, {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ feed_status: "dismissed" }),
        });
        await loadDiscoveryJobs();
      };
      actions.appendChild(dismissBtn);
    }

    card.appendChild(actions);
    root.appendChild(card);
  });
}

async function init() {
  wireEvents();
  try {
    await Promise.all([
      loadProfile(),
      loadApplications(),
      refreshStats(),
      loadDiscoveryConfig(),
      loadDiscoveryJobs(),
    ]);
  } catch (err) {
    showToast(err.message, true);
  }
}

init();
