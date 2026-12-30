(() => {
  const SAMPLE_V1 = `Tolong review kode ini supaya jadi lebih bagus dan keren dll.
Jelaskan secara singkat tapi juga sangat detail.
def add(a, b): return a + b`;

  const SAMPLE_V2 = `Kamu adalah Senior Software Engineer yang teliti.

Tugas:
Review potongan kode di dalam tag <code> di bawah ini.

Aturan:
- Fokus pada bug nyata, edge case, dan keterbacaan.
- Maksimal 5 temuan utama agar ringkas.
- Jangan memberikan komentar kosmetik tanpa dampak.

Format output (Markdown):
1. **Ringkasan** (maksimal 2 kalimat)
2. **Temuan** (tabel: Prioritas | Masalah | Rekomendasi)

<code>
def add(a, b):
    return a + b
</code>`;

  const $ = (id) => document.getElementById(id);

  let analyzeTimer = null;
  let cachedTemplates = [];

  function showToast(msg) {
    const toast = $("toast");
    toast.textContent = msg;
    toast.classList.add("show");
    clearTimeout(showToast._timer);
    showToast._timer = setTimeout(() => toast.classList.remove("show"), 2000);
  }

  function escapeHtml(str) {
    return String(str)
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;");
  }

  function fmtUsd(value, digits = 6) {
    return `$${Number(value || 0).toFixed(digits)}`;
  }

  // Tab navigation
  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const target = btn.dataset.tab;
      document.querySelectorAll(".tab-btn").forEach((b) => {
        const active = b === btn;
        b.classList.toggle("active", active);
        b.setAttribute("aria-selected", String(active));
      });
      document.querySelectorAll(".panel").forEach((panel) => {
        panel.classList.toggle("active", panel.id === `panel-${target}`);
      });
    });
  });

  async function apiPost(url, payload) {
    const res = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Permintaan gagal");
    return data;
  }

  function renderAnalysis(data) {
    const { stats, lint, models } = data;

    $("live-counts").textContent =
      `${stats.words.toLocaleString("id-ID")} kata · ${stats.lines.toLocaleString("id-ID")} baris · ${stats.characters.toLocaleString("id-ID")} karakter`;

    $("lint-score").textContent = lint.score;
    const gradeEl = $("lint-grade");
    gradeEl.textContent = lint.grade;
    gradeEl.className = "grade-chip " + (lint.score >= 75 ? "good" : lint.score >= 50 ? "warn" : "bad");

    $("token-count").textContent = stats.tokens.toLocaleString("id-ID");
    $("token-range").textContent =
      `rentang ${stats.token_range.low.toLocaleString("id-ID")}–${stats.token_range.high.toLocaleString("id-ID")}`;

    document.querySelectorAll("#signals-grid .signal").forEach((el) => {
      const key = el.dataset.signal;
      el.classList.toggle("ok", Boolean(lint.signals[key]));
    });

    const { errors, warnings, infos } = lint.summary;
    $("issues-summary").textContent = `${errors} error · ${warnings} warning · ${infos} info`;

    const listEl = $("issues-list");
    if (!lint.issues.length) {
      listEl.innerHTML = `<p class="empty-note">Tidak ada masalah ditemukan. Struktur prompt sudah sangat baik.</p>`;
    } else {
      listEl.innerHTML = lint.issues
        .map(
          (i) => `
        <div class="issue-item ${escapeHtml(i.severity)}">
          <div class="issue-head">
            <span class="badge ${escapeHtml(i.severity)}">${escapeHtml(i.severity)}</span>
            <span>${escapeHtml(i.code)} — ${escapeHtml(i.title)}</span>
          </div>
          <p class="issue-msg">${escapeHtml(i.message)}</p>
          <p class="issue-tip"><strong>Saran:</strong> ${escapeHtml(i.suggestion)}</p>
        </div>`
        )
        .join("");
    }

    const tbody = $("models-tbody");
    tbody.innerHTML = models
      .map((m) => {
        const pct = Math.min(100, m.context_usage_pct);
        const overClass = m.fits_context ? "" : "over";
        return `
        <tr>
          <td><strong>${escapeHtml(m.name)}</strong></td>
          <td class="muted">${escapeHtml(m.provider)}</td>
          <td class="num">${fmtUsd(m.total_cost_usd, 6)}</td>
          <td class="num">${fmtUsd(m.per_1k_requests_usd, 4)}</td>
          <td class="num">${fmtUsd(m.per_100k_requests_usd, 2)}</td>
          <td class="num">
            <span class="ctx-bar ${overClass}"><span style="width:${pct}%"></span></span>
            ${m.context_usage_pct.toFixed(2)}%
          </td>
        </tr>`;
      })
      .join("");
  }

  async function runAnalyze() {
    const text = $("prompt-input").value;
    const outputTokens = Math.max(0, Number($("output-tokens-input").value) || 0);
    if (!text.trim()) {
      $("live-counts").textContent = "0 kata · 0 baris · 0 karakter";
      $("lint-score").textContent = "—";
      $("lint-grade").textContent = "—";
      $("lint-grade").className = "grade-chip";
      $("token-count").textContent = "0";
      $("token-range").textContent = "rentang 0–0";
      $("issues-summary").textContent = "Belum ada analisis";
      $("issues-list").innerHTML = `<p class="empty-note">Ketik atau muat contoh prompt untuk melihat saran perbaikan.</p>`;
      $("models-tbody").innerHTML = `<tr><td colspan="6" class="empty-cell">Menunggu input prompt…</td></tr>`;
      document.querySelectorAll("#signals-grid .signal").forEach((el) => el.classList.remove("ok"));
      return;
    }

    try {
      const data = await apiPost("/api/analyze", { text, output_tokens: outputTokens });
      renderAnalysis(data);
    } catch (err) {
      showToast(err.message);
    }
  }

  function scheduleAnalyze() {
    clearTimeout(analyzeTimer);
    analyzeTimer = setTimeout(runAnalyze, 180);
  }

  $("prompt-input").addEventListener("input", scheduleAnalyze);
  $("output-tokens-input").addEventListener("input", scheduleAnalyze);

  $("btn-optimize-prompt").addEventListener("click", async () => {
    const text = $("prompt-input").value;
    if (!text.trim()) {
      showToast("Isi prompt terlebih dahulu");
      return;
    }
    try {
      const outputTokens = Math.max(0, Number($("output-tokens-input").value) || 500);
      const data = await apiPost("/api/optimize", { text, output_tokens: outputTokens });
      if (!data.changes.length) {
        showToast("Prompt sudah terstruktur dengan baik");
        return;
      }
      $("diff-before").value = data.original;
      $("diff-after").value = data.optimized;
      $("prompt-input").value = data.optimized;
      await runAnalyze();
      const scoreDelta = data.comparison.delta.score;
      showToast(`Dioptimalkan (${data.changes.length} perbaikan, skor ${scoreDelta >= 0 ? "+" : ""}${scoreDelta})`);
    } catch (err) {
      showToast(err.message);
    }
  });

  $("btn-load-sample").addEventListener("click", () => {
    $("prompt-input").value = SAMPLE_V2;
    runAnalyze();
    showToast("Contoh prompt dimuat");
  });

  $("btn-clear-prompt").addEventListener("click", () => {
    $("prompt-input").value = "";
    runAnalyze();
  });

  // Diff
  async function runDiff() {
    const before = $("diff-before").value;
    const after = $("diff-after").value;
    const model = $("diff-model-select").value || "gpt-4o";
    const outputTokens = Math.max(0, Number($("output-tokens-input").value) || 500);
    try {
      const data = await apiPost("/api/diff", { before, after, model, output_tokens: outputTokens });
      const d = data.delta;

      const tokEl = $("delta-tokens");
      tokEl.textContent = `${d.tokens >= 0 ? "+" : ""}${d.tokens} (${d.tokens_pct >= 0 ? "+" : ""}${d.tokens_pct}%)`;
      tokEl.className = d.tokens <= 0 ? "delta-pos" : "";

      const scoreEl = $("delta-score");
      scoreEl.textContent = `${d.score >= 0 ? "+" : ""}${d.score} poin`;
      scoreEl.className = d.score > 0 ? "delta-pos" : d.score < 0 ? "delta-neg" : "";

      const costEl = $("delta-cost");
      costEl.textContent = `${d.cost_usd >= 0 ? "+" : ""}$${d.cost_usd.toFixed(6)}`;
      costEl.className = d.cost_usd <= 0 ? "delta-pos" : "";

      const out = $("diff-output");
      if (!data.diff_lines.length) {
        out.innerHTML = `<p class="empty-note">Kedua versi prompt identik.</p>`;
      } else {
        out.innerHTML = data.diff_lines
          .map((line) => `<div class="diff-line ${escapeHtml(line.kind)}">${escapeHtml(line.text)}</div>`)
          .join("");
      }
    } catch (err) {
      showToast(err.message);
    }
  }

  $("btn-run-diff").addEventListener("click", runDiff);

  // Context Packer
  async function runPack() {
    const btn = $("btn-run-pack");
    btn.disabled = true;
    $("pack-status").textContent = "Memindai dan mengemas file proyek…";
    try {
      const data = await apiPost("/api/pack", {
        directory: $("pack-dir").value.trim(),
        format: $("pack-format").value,
        max_tokens: Number($("pack-max-tokens").value) || 32000,
        include_exts: $("pack-exts").value.trim(),
      });
      $("pack-output").value = data.content;
      $("btn-copy-pack").disabled = !data.content;
      $("pack-status").textContent =
        `Berhasil mengemas ${data.included_count} file (~${data.estimated_tokens.toLocaleString("id-ID")} token). ${data.skipped_count} file dilewati.`;
    } catch (err) {
      $("pack-status").textContent = `Gagal: ${err.message}`;
    } finally {
      btn.disabled = false;
    }
  }

  $("btn-run-pack").addEventListener("click", runPack);
  $("btn-copy-pack").addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText($("pack-output").value);
      showToast("Hasil context packing disalin");
    } catch {
      showToast("Gagal menyalin ke clipboard");
    }
  });

  // Templates
  function renderTemplates(list) {
    cachedTemplates = list;
    $("templates-grid").innerHTML = list
      .map(
        (tpl) => `
      <article class="template-card">
        <span class="template-cat">${escapeHtml(tpl.category)}</span>
        <h3>${escapeHtml(tpl.title)}</h3>
        <p>${escapeHtml(tpl.description)}</p>
        <div class="template-actions">
          <button class="btn btn-primary" type="button" data-use-tpl="${escapeHtml(tpl.id)}">Gunakan</button>
          <button class="btn btn-ghost" type="button" data-copy-tpl="${escapeHtml(tpl.id)}">Salin</button>
        </div>
      </article>`
      )
      .join("");

    document.querySelectorAll("[data-use-tpl]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const tpl = cachedTemplates.find((t) => t.id === btn.dataset.useTpl);
        if (!tpl) return;
        $("prompt-input").value = tpl.prompt;
        $("tab-analyze").click();
        runAnalyze();
        showToast(`Template "${tpl.title}" dimuat`);
      });
    });

    document.querySelectorAll("[data-copy-tpl]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const tpl = cachedTemplates.find((t) => t.id === btn.dataset.copyTpl);
        if (!tpl) return;
        try {
          await navigator.clipboard.writeText(tpl.prompt);
          showToast("Template disalin");
        } catch {
          showToast("Gagal menyalin template");
        }
      });
    });
  }

  // Bootstrap
  async function init() {
    $("diff-before").value = SAMPLE_V1;
    $("diff-after").value = SAMPLE_V2;
    $("prompt-input").value = SAMPLE_V2;

    try {
      const [modelsRes, tplRes] = await Promise.all([
        fetch("/api/models").then((r) => r.json()),
        fetch("/api/templates").then((r) => r.json()),
      ]);
      $("diff-model-select").innerHTML = modelsRes.models
        .map((m) => `<option value="${escapeHtml(m.id)}">${escapeHtml(m.name)}</option>`)
        .join("");
      renderTemplates(tplRes.templates || []);
    } catch {
      showToast("Gagal memuat katalog awal");
    }

    runAnalyze();
  }

  init();
})();
