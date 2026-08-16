let state = {
  batches: [],
  activeBatch: null,
  students: [],
  activeMonth: null,
  activeStudentId: null,
  activeStudentName: null,
};

const el = (id) => document.getElementById(id);

function toast(msg) {
  const t = el("toast");
  t.textContent = msg;
  t.hidden = false;
  clearTimeout(toast._timer);
  toast._timer = setTimeout(() => { t.hidden = true; }, 2600);
}

async function api(path, options = {}) {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.error || "Something went wrong");
  }
  return data;
}

// ---------------------------------------------------------------------
// Init
// ---------------------------------------------------------------------
async function init() {
  state.batches = await api("/api/batches");
  renderTabs();
  state.activeBatch = state.batches[0].key;
  await loadMonths();
  await loadStudents();

  el("monthPicker").addEventListener("change", async (e) => {
    state.activeMonth = e.target.value;
    await loadStudents();
  });

  el("studentSearch").addEventListener("input", renderStudentGrid);
  el("addStudentBtn").addEventListener("click", () => { el("addStudentModal").hidden = false; });
  el("closeAddStudentModal").addEventListener("click", () => { el("addStudentModal").hidden = true; });
  el("addStudentForm").addEventListener("submit", onAddStudent);

  el("closeModal").addEventListener("click", closeStudentModal);
  el("studentModal").addEventListener("click", (e) => { if (e.target.id === "studentModal") closeStudentModal(); });
  el("entryForm").addEventListener("submit", onSaveEntry);
  el("saveAttendanceBtn").addEventListener("click", onSaveAttendance);
  el("downloadBatchBtn").addEventListener("click", downloadBatchReport);
  el("downloadStudentBtn").addEventListener("click", downloadStudentReport);

  document.querySelectorAll('input[name="paperType"]').forEach((r) =>
    r.addEventListener("change", togglePaperTypeFields)
  );
  togglePaperTypeFields();

  el("entryDate").valueAsDate = new Date();
}

function renderTabs() {
  const nav = el("tabs");
  nav.innerHTML = "";
  state.batches.forEach((b) => {
    const btn = document.createElement("button");
    btn.className = "tab-btn" + (b.key === state.activeBatch ? " active" : "");
    btn.textContent = b.name;
    btn.dataset.key = b.key;
    btn.addEventListener("click", async () => {
      state.activeBatch = b.key;
      document.querySelectorAll(".tab-btn").forEach((x) => x.classList.remove("active"));
      btn.classList.add("active");
      await loadMonths();
      await loadStudents();
    });
    nav.appendChild(btn);
  });
}

async function loadMonths() {
  const months = await api(`/api/batches/${state.activeBatch}/months`);
  const picker = el("monthPicker");
  const prev = state.activeMonth;
  picker.innerHTML = "";
  months.forEach((m) => {
    const opt = document.createElement("option");
    opt.value = m.value;
    opt.textContent = m.label;
    picker.appendChild(opt);
  });
  state.activeMonth = months.some((m) => m.value === prev) ? prev : months[0].value;
  picker.value = state.activeMonth;
}

async function loadStudents() {
  const data = await api(`/api/batches/${state.activeBatch}/students`);
  state.students = data.students;
  // fetch entry counts for the active month in parallel
  await Promise.all(
    state.students.map(async (s) => {
      try {
        const d = await api(`/api/students/${s.id}/entries?month=${state.activeMonth}`);
        s.entryCount = d.entries.length;
      } catch {
        s.entryCount = 0;
      }
    })
  );
  renderStudentGrid();
}

function initials(name) {
  return name.split(" ").filter(Boolean).slice(0, 2).map((w) => w[0]).join("").toUpperCase();
}

function renderStudentGrid() {
  const grid = el("studentGrid");
  const q = el("studentSearch").value.trim().toLowerCase();
  const filtered = state.students.filter((s) => s.name.toLowerCase().includes(q));
  grid.innerHTML = "";
  el("emptyHint").hidden = state.students.length !== 0;

  filtered.forEach((s) => {
    const card = document.createElement("div");
    card.className = "student-card";
    card.innerHTML = `
      <button class="remove-btn" title="Remove student">&times;</button>
      <div class="initials">${initials(s.name)}</div>
      <div class="name">${s.name}</div>
      <div class="entry-count">${s.entryCount || 0} entr${s.entryCount === 1 ? "y" : "ies"} this month</div>
    `;
    card.addEventListener("click", () => openStudentModal(s));
    card.querySelector(".remove-btn").addEventListener("click", async (e) => {
      e.stopPropagation();
      if (!confirm(`Remove ${s.name} from this batch? This also deletes their saved entries.`)) return;
      await api(`/api/students/${s.id}`, { method: "DELETE" });
      toast(`${s.name} removed`);
      await loadStudents();
    });
    grid.appendChild(card);
  });
}

// ---------------------------------------------------------------------
// Add student
// ---------------------------------------------------------------------
async function onAddStudent(e) {
  e.preventDefault();
  const name = el("newStudentName").value.trim();
  if (!name) return;
  await api(`/api/batches/${state.activeBatch}/students`, {
    method: "POST",
    body: JSON.stringify({ name }),
  });
  el("newStudentName").value = "";
  el("addStudentModal").hidden = true;
  toast(`${name} added`);
  await loadStudents();
}

// ---------------------------------------------------------------------
// Student modal / entries
// ---------------------------------------------------------------------
async function openStudentModal(student) {
  state.activeStudentId = student.id;
  state.activeStudentName = student.name;
  el("modalStudentName").textContent = student.name;
  el("attMonthLabel").textContent = "";
  el("formMsg").textContent = "";
  el("entryForm").reset();
  togglePaperTypeFields();
  el("entryDate").valueAsDate = new Date();
  el("studentModal").hidden = false;
  await refreshEntries();
}

function closeStudentModal() {
  el("studentModal").hidden = true;
  state.activeStudentId = null;
}

async function refreshEntries() {
  const data = await api(`/api/students/${state.activeStudentId}/entries?month=${state.activeMonth}`);
  el("attMonthLabel").textContent = data.month_label;
  el("attendanceInput").value = data.attendance_percent ?? "";

  const tbody = el("entriesTbody");
  tbody.innerHTML = "";
  if (data.entries.length === 0) {
    tbody.innerHTML = `<tr class="no-entries-row"><td colspan="7">No entries yet for ${data.month_label}</td></tr>`;
  } else {
    data.entries.forEach((en) => {
      const tr = document.createElement("tr");
      const remarkOrPct = en.paper_type === "entrance" ? `%ile ${en.percentile}` : en.remark;
      tr.innerHTML = `
        <td>${en.entry_date}</td>
        <td>${en.topic}</td>
        <td>${en.paper_type}</td>
        <td>${en.marks_obtained || "-"}</td>
        <td>${en.paper_type === "entrance" ? (en.out_of || "-") : (en.out_of || "-")}</td>
        <td>${remarkOrPct || "-"}</td>
        <td><button class="del-entry-btn" title="Delete">&times;</button></td>
      `;
      tr.querySelector(".del-entry-btn").addEventListener("click", async () => {
        await api(`/api/entries/${en.id}`, { method: "DELETE" });
        toast("Entry deleted");
        await refreshEntries();
        await loadStudents();
      });
      tbody.appendChild(tr);
    });
  }
}

function togglePaperTypeFields() {
  const type = document.querySelector('input[name="paperType"]:checked').value;
  el("remarkWrap").hidden = type !== "theory";
  el("percentileWrap").hidden = type !== "entrance";
  el("remarkInput").required = type === "theory";
  el("percentileInput").required = type === "entrance";
}

async function onSaveEntry(e) {
  e.preventDefault();
  const type = document.querySelector('input[name="paperType"]:checked').value;
  const payload = {
    date: el("entryDate").value,
    topic: el("entryTopic").value.trim(),
    paper_type: type,
    marks_obtained: el("marksObtained").value.trim(),
    out_of: el("outOf").value.trim(),
    remark: type === "theory" ? el("remarkInput").value.trim() : "",
    percentile: type === "entrance" ? el("percentileInput").value.trim() : "",
  };

  const msg = el("formMsg");
  try {
    await api(`/api/students/${state.activeStudentId}/entries`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
    msg.textContent = "Entry saved ✓";
    msg.className = "form-msg success";
    el("entryForm").reset();
    togglePaperTypeFields();
    el("entryDate").valueAsDate = new Date();
    await refreshEntries();
    await loadStudents();
  } catch (err) {
    msg.textContent = err.message;
    msg.className = "form-msg error";
  }
}

async function onSaveAttendance() {
  const val = el("attendanceInput").value;
  if (val === "") return;
  await api(`/api/students/${state.activeStudentId}/attendance`, {
    method: "PUT",
    body: JSON.stringify({ month: state.activeMonth, attendance_percent: val }),
  });
  toast("Attendance saved");
}

// ---------------------------------------------------------------------
// Downloads
// ---------------------------------------------------------------------
function downloadBatchReport() {
  window.location.href = `/api/batches/${state.activeBatch}/report?month=${state.activeMonth}`;
}

function downloadStudentReport() {
  if (!state.activeStudentId) return;
  window.location.href = `/api/students/${state.activeStudentId}/report?month=${state.activeMonth}`;
}

init();
