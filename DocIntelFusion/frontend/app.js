const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => document.querySelectorAll(sel);

let selectedFile = null;
let lastResult = null;

const dropzone = $("#dropzone");
const fileInput = $("#file-input");
const fileName = $("#file-name");
const btnBrowse = $("#btn-browse");
const btnPlan = $("#btn-plan");
const btnConvert = $("#btn-convert");
const btnDownloadJson = $("#btn-download-json");
const btnDownloadJsonTab = $("#btn-download-json-tab");
const btnFeatures = $("#btn-features");
const loading = $("#loading");
const loadingText = $("#loading-text");
const resultsPanel = $("#results-panel");
const planCard = $("#plan-card");
const planContent = $("#plan-content");
const apiStatus = $("#api-status");
const modal = $("#modal");
const modalClose = $("#modal-close");

async function checkHealth(retries = 5) {
  for (let attempt = 0; attempt < retries; attempt++) {
    try {
      const res = await fetch("/health", { cache: "no-store" });
      const data = await res.json();
      if (res.ok) {
        apiStatus.textContent = `API online · ${data.pipeline || "v1"}`;
        apiStatus.className = "badge badge-ok";
        return;
      }
    } catch {
      /* retry */
    }
    if (attempt < retries - 1) {
      await new Promise((r) => setTimeout(r, 800 * (attempt + 1)));
    }
  }
  apiStatus.textContent = "API offline — start: docintel serve --port 8080";
  apiStatus.className = "badge badge-err";
}

function setFile(file) {
  if (!file) return;
  selectedFile = file;
  fileName.textContent = `${file.name} (${formatSize(file.size)})`;
  btnPlan.disabled = false;
  btnConvert.disabled = false;
  setJsonDownloadEnabled(false);
}

function jsonDownloadFilename() {
  const base = (selectedFile?.name || "document").replace(/\.[^.]+$/, "");
  const safe = base.replace(/[^\w.\-]+/g, "_").replace(/_+/g, "_").replace(/^_|_$/g, "");
  return `${safe || "document"}.json`;
}

function downloadJsonFile(data) {
  const payload = data?.json_export || data;
  if (!payload) {
    alert("No JSON export available. Run conversion first.");
    return;
  }
  const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = jsonDownloadFilename();
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

function setJsonDownloadEnabled(enabled) {
  if (btnDownloadJson) btnDownloadJson.disabled = !enabled;
  if (btnDownloadJsonTab) btnDownloadJsonTab.disabled = !enabled;
}

function formatSize(bytes) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function showLoading(text) {
  loadingText.textContent = text;
  loading.classList.remove("hidden");
}
function hideLoading() {
  loading.classList.add("hidden");
}

async function upload(endpoint) {
  if (!selectedFile) return null;
  const form = new FormData();
  form.append("file", selectedFile);
  const useStack = $("#use-stack")?.checked !== false;
  const url = useStack ? `${endpoint}?stack=true` : `${endpoint}?heuristic=true`;
  const res = await fetch(url, { method: "POST", body: form });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "Request failed");
  }
  return res.json();
}

function renderPlan(data) {
  const plan = data.plan;
  const id = plan.classification?.signals || {};
  planCard.classList.remove("hidden");
  const route = plan.route;
  const stages = route.enabled_stages
    .map((s, i) => `<div class="plan-stage"><span class="plan-stage-num">${i + 1}.</span><span>${s}</span></div>`)
    .join("");
  const origin = id.content_origin || "—";
  planContent.innerHTML = `
    <p><strong>Content origin:</strong> ${origin}</p>
    <p><strong>Document type:</strong> ${plan.classification.document_type}</p>
    <p><strong>Processing mode:</strong> <code>${route.mode}</code></p>
    <p><strong>Skip OCR:</strong> ${route.skip_ocr ? "Yes — digital fast path" : "No — vision OCR needed"}</p>
    <p><strong>Reason:</strong> ${route.reason}</p>
    ${id.page_breakdown ? `<p><strong>Pages:</strong> ${id.pages_digital || 0} digital, ${id.pages_needing_ocr || 0} need OCR</p>` : ""}
    <h4 style="margin:14px 0 8px;font-size:13px;color:var(--muted)">Enabled stages</h4>
    ${stages}
  `;
}

function statusClass(status) {
  return `status-${status}`;
}

function renderFeatureTable(features, target) {
  const rows = features.map((f) => `
    <tr>
      <td><strong>${f.stage}</strong></td>
      <td>${f.blueprint}</td>
      <td>${f.implementation}</td>
      <td class="${statusClass(f.status)}"><strong>${f.status_label}</strong></td>
    </tr>
  `).join("");
  target.innerHTML = `
    <table class="data-table">
      <thead>
        <tr>
          <th>Stage</th>
          <th>Blueprint (synthesis)</th>
          <th>v0.1 implementation</th>
          <th>Status</th>
        </tr>
      </thead>
      <tbody>${rows}</tbody>
    </table>
  `;
}

function tableTitle(table, idx) {
  const page = table.page != null ? table.page + 1 : null;
  return page ? `Table ${idx + 1} (page ${page})` : `Table ${idx + 1}`;
}

function renderStructuredPreview(data) {
    let html = `<p class="hint">Mode: <strong>${data.mode}</strong> · Layout: <strong>${data.layout_type || "prose"}</strong>`;
    if (data.summary?.columns >= 2 && data.layout_type === "tabular") {
      html += ` · ${data.summary.columns} columns (column-split)`;
    }
    html += "</p>";
    (data.tables || []).forEach((table, idx) => {
        html += `<h3 style="color:#3b82f6;margin-top:16px">${tableTitle(table, idx)}</h3>`;
        html += renderTableHtml(table);
    });
    return html;
}

function renderTableHtml(table) {
    const grid = {};
    for (const cell of table.cells) grid[`${cell.row},${cell.col}`] = cell.text;
    const rows = Object.keys(grid).map(k => +k.split(",")[0]);
    const cols = Object.keys(grid).map(k => +k.split(",")[1]);
    const maxRow = Math.max(...rows), maxCol = Math.max(...cols);
    let html = '<table class="data-table"><tbody>';
    for (let r = 0; r <= maxRow; r++) {
        html += "<tr>";
        let c = 0;
        while (c <= maxCol) {
            const text = grid[`${r},${c}`] || "";
            const tag = r === 0 ? "th" : "td";
            if (text && c < maxCol) {
                let span = 1;
                while (c + span <= maxCol && !(grid[`${r},${c + span}`] || "").trim()) {
                    span++;
                }
                if (span > 1) {
                    html += `<${tag} colspan="${span}">${escapeHtml(text)}</${tag}>`;
                    c += span;
                    continue;
                }
            }
            html += `<${tag}>${escapeHtml(text)}</${tag}>`;
            c++;
        }
        html += "</tr>";
    }
    return html + "</tbody></table>";
}

function proseMarkdownOnly(md) {
  if (!md) return "";
  const cut = md.search(/\n## Table \d+/);
  return cut >= 0 ? md.slice(0, cut).trim() : md;
}

function simpleMarkdown(md) {
  let html = md
    .replace(/^### (.+)$/gm, "<h4 class=\"side-heading\">$1</h4>")
    .replace(/^## (.+)$/gm, "<h2 class=\"page-heading\">$1</h2>")
    .replace(/^# (.+)$/gm, "<h1 class=\"doc-heading\">$1</h1>")
    .replace(/^> (.+)$/gm, "<blockquote>$1</blockquote>")
    .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
    .replace(/`([^`]+)`/g, "<code>$1</code>");
  const lines = html.split("\n");
  const out = [];
  let inTable = false;
  let inList = false;
  for (const line of lines) {
    if (line.startsWith("| ")) {
      if (inList) { out.push("</ul>"); inList = false; }
      if (!inTable) { out.push("<table>"); inTable = true; }
      const cells = line.split("|").slice(1, -1).map((c) => c.trim());
      if (cells.every((c) => /^-+$/.test(c.replace(/ /g, "")))) continue;
      const tag = inTable && out[out.length - 1] === "<table>" ? "th" : "td";
      out.push("<tr>" + cells.map((c) => `<${tag}>${c}</${tag}>`).join("") + "</tr>");
      continue;
    }
    if (inTable) { out.push("</table>"); inTable = false; }
    const bulletMatch = line.match(/^- (.+)$/);
    if (bulletMatch) {
      if (!inList) { out.push("<ul class=\"prose-list\">"); inList = true; }
      out.push(`<li>${bulletMatch[1]}</li>`);
      continue;
    }
    if (inList) { out.push("</ul>"); inList = false; }
    if (line.trim() && !line.startsWith("<")) out.push(`<p>${line}</p>`);
    else out.push(line);
  }
  if (inTable) out.push("</table>");
  if (inList) out.push("</ul>");
  return out.join("\n");
}

function renderTables(tables, layoutType) {
  const el = $("#tables-content");
  if (!tables.length) {
    el.innerHTML = layoutType === "tabular"
      ? "<p class='hint'>No tables detected in this document.</p>"
      : "<p class='hint'>No tables detected — prose-only document.</p>";
    return;
  }
  el.innerHTML = tables.map((t, idx) => {
    const title = tableTitle(t, idx);
    return `
      <div class="table-card">
        <h4>${title} — ${t.rows} rows, ${t.confidence?.label || "extracted"}</h4>
        ${renderTableHtml(t)}
      </div>
    `;
  }).join("");
}

function renderValidations(validations) {
  const el = $("#validations-content");
  if (!validations.length) {
    el.innerHTML = "<p class='hint'>No semantic validations triggered.</p>";
    return;
  }
  const rows = validations.slice(0, 80).map((v) => `
    <tr>
      <td>${v.entity_type}</td>
      <td><code>${escapeHtml(v.extracted_value)}</code></td>
      <td class="${v.passed ? "validation-pass" : "validation-fail"}">${v.passed ? "PASS" : "FAIL"}</td>
      <td>${(v.score * 100).toFixed(0)}%</td>
    </tr>
  `).join("");
  el.innerHTML = `
    <table class="data-table">
      <thead><tr><th>Type</th><th>Value</th><th>Result</th><th>Score</th></tr></thead>
      <tbody>${rows}</tbody>
    </table>
  `;
}

function renderStackStages(stages) {
  const el = $("#stages-content");
  const rows = stages.map((s) => `
    <tr>
      <td><strong>${escapeHtml(s.stage)}</strong></td>
      <td>${escapeHtml(s.source)}</td>
      <td>${escapeHtml(s.component)}</td>
      <td class="stage-${s.status === "ok" ? "executed" : s.status}">${escapeHtml(s.status)}</td>
      <td>${escapeHtml(s.detail || "")}</td>
    </tr>
  `).join("");
  el.innerHTML = `
    <p class="hint">Real DL stack stages (direct framework invocation)</p>
    <table class="data-table">
      <thead><tr><th>Stage</th><th>Framework</th><th>Component</th><th>Status</th><th>Detail</th></tr></thead>
      <tbody>${rows}</tbody>
    </table>
  `;
}

function renderStages(stages) {
  const el = $("#stages-content");
  const rows = stages.map((s) => `
    <tr>
      <td><code>${s.stage}</code></td>
      <td class="stage-${s.state}">${s.state.replace(/_/g, " ")}</td>
      <td><pre style="margin:0;font-size:11px">${escapeHtml(JSON.stringify(s.detail, null, 0))}</pre></td>
    </tr>
  `).join("");
  el.innerHTML = `
    <table class="data-table">
      <thead><tr><th>Stage</th><th>State</th><th>Detail</th></tr></thead>
      <tbody>${rows}</tbody>
    </table>
  `;
}

function escapeHtml(text) {
  return String(text)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
}

function renderArchitectureFlow(flow) {
  if (!flow || !flow.nodes || !flow.nodes.length) return "";
  const nodeMap = Object.fromEntries(flow.nodes.map((n) => [n.id, n.label]));
  let html = '<div class="arch-flow">';
  for (const node of flow.nodes) {
    html += `<div class="arch-node"><strong>${escapeHtml(node.label)}</strong></div>`;
    const edge = (flow.edges || []).find((e) => e.from === node.id);
    if (edge) {
      html += `<div class="arch-edge">→ ${escapeHtml(edge.label || "flow")}</div>`;
    }
  }
  html += "</div>";
  return html;
}

function renderFigures(figures) {
  const el = $("#figures-content");
  if (!figures || !figures.length) {
    el.innerHTML = "<p class='hint'>No figures or diagrams detected.</p>";
    return;
  }
  el.innerHTML = figures.map((fig, idx) => {
    const title = fig.caption || `Figure ${idx + 1}`;
    const img = fig.image_base64
      ? `<img class="figure-img" alt="${escapeHtml(title)}" src="data:${fig.image_mime || "image/png"};base64,${fig.image_base64}" />`
      : `<p class="hint">No image data — re-run conversion with real DL stacks enabled.</p>`;
    const flow = fig.figure_type === "architecture_diagram" && fig.flow
      ? renderArchitectureFlow(fig.flow)
      : "";
    return `
      <div class="figure-card">
        <h4>${escapeHtml(title)} <span class="hint">(page ${fig.page + 1} · ${fig.figure_type || "figure"})</span></h4>
        ${img}
        ${flow}
      </div>
    `;
  }).join("");
}

function renderFigureBlocks(figures) {
  if (!figures || !figures.length) return "";
  return figures.map((fig, idx) => {
    const title = fig.caption || `Figure ${idx + 1}`;
    const img = fig.image_base64
      ? `<img class="figure-img" alt="${escapeHtml(title)}" src="data:${fig.image_mime || "image/png"};base64,${fig.image_base64}" style="max-width:100%;margin:12px 0;border-radius:8px;border:1px solid var(--border)" />`
      : `<p class="hint">Image not extracted${fig.crop_error ? `: ${escapeHtml(fig.crop_error)}` : ""}</p>`;
    const flow = fig.figure_type === "architecture_diagram" && fig.flow
      ? renderArchitectureFlow(fig.flow)
      : "";
    return `<h3 style="color:#3b82f6;margin-top:20px">${escapeHtml(title)} <span class="hint">(page ${(fig.page ?? 0) + 1})</span></h3>${img}${flow}`;
  }).join("");
}

function hasTypedProseBlocks(data) {
  return (data.blocks || []).some(
    (b) => b.block_type === "side_heading" || b.block_type === "title"
  );
}

function renderTypedProseBlocks(data) {
  const figureCaptions = new Set(
    (data.figures || []).map((f) => (f.caption || "").trim().toLowerCase()).filter(Boolean)
  );
  const blocks = (data.blocks || []).filter((b) => {
    if (!b.text || !b.text.trim() || b.block_type === "figure") return false;
    const t = b.text.trim().toLowerCase();
    if (figureCaptions.has(t) && b.block_type === "title") return false;
    return true;
  });
  let html = "";
  for (const block of blocks) {
    if (block.block_type === "side_heading") {
      html += `<h4 class="side-heading">${escapeHtml(block.text)}</h4>`;
      continue;
    }
    if (block.block_type === "title") {
      html += `<h2 class="doc-heading">${escapeHtml(block.text)}</h2>`;
      continue;
    }
    if (block.text && block.text.includes("\n- ")) {
      html += simpleMarkdown(block.text);
      continue;
    }
    const tag = block.block_type === "title" ? "h2" : "p";
    html += `<${tag} class="prose-block">${escapeHtml(block.text)}</${tag}>`;
  }
  return html;
}

function renderProsePreview(data) {
  const layout = data.layout_type || "prose";
  const tableCount = (data.tables || []).length;
  const figureCount = (data.figures || []).length;
  let hint = `Layout: <strong>${layout}</strong>`;
  if (tableCount) {
    hint += ` — text paragraphs + <strong>${tableCount}</strong> embedded table(s)`;
  } else {
    hint += " — extracted as text paragraphs";
  }
  if (figureCount) {
    hint += ` + <strong>${figureCount}</strong> figure(s)`;
  }
  let html = `<p class="hint">${hint}</p>`;

  // Stack mode: prefer typed blocks (side headings) over flat markdown
  if (data.stack_mode && hasTypedProseBlocks(data)) {
    html += renderTypedProseBlocks(data);
    if (data.tables && data.tables.length) {
      (data.tables || []).forEach((table, idx) => {
        html += `<h3 style="color:#3b82f6;margin-top:16px">${tableTitle(table, idx)}</h3>`;
        html += renderTableHtml(table);
      });
    }
    html += renderFigureBlocks(data.figures || []);
    return html;
  }

  // Stack mode: prose in markdown, tables rendered once below
  if (data.stack_mode && data.markdown) {
    html += simpleMarkdown(proseMarkdownOnly(data.markdown));
    if (data.tables && data.tables.length) {
      (data.tables || []).forEach((table, idx) => {
        html += `<h3 style="color:#3b82f6;margin-top:16px">${tableTitle(table, idx)}</h3>`;
        html += renderTableHtml(table);
      });
    }
    html += renderFigureBlocks(data.figures || []);
    return html;
  }

  const figureCaptions = new Set(
    (data.figures || []).map((f) => (f.caption || "").trim().toLowerCase()).filter(Boolean)
  );
  const blocks = (data.blocks || []).filter((b) => {
    if (!b.text || !b.text.trim() || b.block_type === "figure") return false;
    const t = b.text.trim().toLowerCase();
    if (figureCaptions.has(t) && b.block_type === "title") return false;
    return true;
  });
  if (!blocks.length) {
    html += simpleMarkdown(data.markdown || "");
  } else {
    html += renderTypedProseBlocks({ ...data, blocks });
  }
  if (tableCount) {
    (data.tables || []).forEach((table, idx) => {
      html += `<h3 style="color:#3b82f6;margin-top:16px">${tableTitle(table, idx)}</h3>`;
      html += renderTableHtml(table);
    });
  }
  html += renderFigureBlocks(data.figures || []);
  return html;
}

function renderIdentification(id) {
  const el = $("#identify-content");
  if (!id) {
    el.innerHTML = "<p class='hint'>Run conversion to see document identification.</p>";
    return;
  }
  const originLabels = {
    digital_text: "Digital PDF (native text layer)",
    scanned_image: "Scanned PDF / image (needs OCR)",
    mixed: "Mixed PDF (digital + scanned pages)",
    image_file: "Image file (PNG/JPG/TIFF)",
    office_native: "Office document (DOCX/XLSX)",
    text_file: "Plain text file",
  };
  const rows = [
    ["Content origin", originLabels[id.content_origin] || id.content_origin],
    ["Document type", id.document_type],
    ["Processing mode", id.processing_mode],
    ["Layout type", id.layout_type || "—"],
    ["Pipeline", id.pipeline_reason],
    ["OCR skipped", id.skip_ocr ? "Yes (fast path)" : "No (vision OCR)"],
    ["OCR engine", id.ocr_engine || (id.skip_ocr ? "native text" : "pending")],
    ["Probe confidence", id.probe_confidence ? `${(id.probe_confidence * 100).toFixed(0)}%` : "—"],
    ["Digital pages", id.pages_digital],
    ["Scanned pages", id.pages_needing_ocr],
    ["Pages rasterized", id.pages_rasterized],
  ];
  let html = `<table class="data-table"><tbody>`;
  for (const [k, v] of rows) {
    html += `<tr><th style="width:200px">${k}</th><td>${escapeHtml(String(v ?? "—"))}</td></tr>`;
  }
  html += `</tbody></table>`;
  if (id.page_breakdown && id.page_breakdown.length) {
    html += `<h4 style="margin:16px 0 8px;color:var(--muted)">Per-page breakdown (MinerU-style)</h4>`;
    html += `<table class="data-table"><thead><tr><th>Page</th><th>Type</th><th>Text chars</th><th>Images</th><th>Needs OCR</th></tr></thead><tbody>`;
    for (const p of id.page_breakdown) {
      const badge = p.needs_ocr ? '<span class="badge badge-warn">OCR</span>' : '<span class="badge badge-ok">Native</span>';
      html += `<tr><td>${p.page}</td><td>${p.type}</td><td>${p.text_chars}</td><td>${p.images}</td><td>${badge}</td></tr>`;
    }
    html += `</tbody></table>`;
  }
  if (id.warnings && id.warnings.length) {
    html += `<div class="card" style="margin-top:12px;border-color:var(--warning)"><strong>Warnings</strong><ul>`;
    for (const w of id.warnings) html += `<li>${escapeHtml(w)}</li>`;
    html += `</ul></div>`;
  }
  el.innerHTML = html;
}

function renderResult(data) {
  lastResult = data;
  resultsPanel.classList.remove("hidden");
  setJsonDownloadEnabled(true);

  const s = data.summary;
  const id = data.identification || {};
  const modeLabel = data.pipeline_mode === "real_dl_stacks" ? "Real DL stacks" : (data.mode || "heuristic");
  $("#summary-chips").innerHTML = `
    <span class="chip">Mode: <strong>${modeLabel}</strong></span>
    <span class="chip">${s.pages} page(s)</span>
    <span class="chip">${s.blocks} blocks</span>
    <span class="chip">${s.tables} table(s)</span>
    <span class="chip">${s.figures || 0} figure(s)</span>
    <span class="chip">${s.validations_passed}/${s.validations_total} validations</span>
    ${data.skip_ocr ? '<span class="chip">⚡ Fast path (OCR skipped)</span>' : ""}
    ${data.layout_type === "tabular" && s.columns >= 2 ? `<span class="chip">${s.columns} columns · column-split</span>` : ""}
    ${(data.layout_type === "prose" || data.layout_type === "prose_with_tables") && s.tables === 0 ? '<span class="chip">📝 Prose</span>' : ""}
    ${(data.layout_type === "prose" || data.layout_type === "prose_with_tables") && s.tables > 0 ? `<span class="chip">📝 Prose + ${s.tables} table(s)</span>` : ""}
    ${id.content_origin === "scanned_image" || id.content_origin === "image_file" ? '<span class="chip">📷 Scanned / Image</span>' : ""}
    ${id.content_origin === "digital_text" ? '<span class="chip">📄 Digital PDF</span>' : ""}
    ${id.content_origin === "mixed" ? '<span class="chip">🔀 Mixed PDF</span>' : ""}
  `;

  renderIdentification(data.identification);

  if (data.tables && data.tables.length > 0 && data.layout_type === "tabular") {
    $("#markdown-preview").innerHTML = renderStructuredPreview(data);
  } else {
    $("#markdown-preview").innerHTML = renderProsePreview(data);
  }
  renderTables(data.tables || [], data.layout_type);
  renderFigures(data.figures || []);
  renderValidations(data.validations || []);
  renderStages(data.stages || []);
  if (data.stack_stages && data.stack_stages.length) {
    renderStackStages(data.stack_stages);
  }
  renderFeatureTable(data.feature_verification || [], $("#features-content"));
  $("#json-content").textContent = JSON.stringify(data.json_export || data, null, 2);
  $("#graph-content").textContent = JSON.stringify(data.document_graph || {}, null, 2);
}

// Events
btnBrowse.addEventListener("click", () => fileInput.click());
fileInput.addEventListener("change", (e) => setFile(e.target.files[0]));

dropzone.addEventListener("click", (e) => {
  if (e.target !== btnBrowse) fileInput.click();
});
dropzone.addEventListener("dragover", (e) => {
  e.preventDefault();
  dropzone.classList.add("dragover");
});
dropzone.addEventListener("dragleave", () => dropzone.classList.remove("dragover"));
dropzone.addEventListener("drop", (e) => {
  e.preventDefault();
  dropzone.classList.remove("dragover");
  if (e.dataTransfer.files[0]) setFile(e.dataTransfer.files[0]);
});

btnPlan.addEventListener("click", async () => {
  showLoading("Building pipeline plan…");
  try {
    const data = await upload("/api/plan");
    renderPlan(data);
  } catch (err) {
    alert(`Plan failed: ${err.message}`);
  } finally {
    hideLoading();
  }
});

btnConvert.addEventListener("click", async () => {
  const useStack = $("#use-stack")?.checked !== false;
  showLoading(useStack ? "Running real DL stacks (may take several minutes)…" : "Running heuristic pipeline…");
  try {
    const data = await upload("/api/convert");
    renderResult(data);
  } catch (err) {
    alert(`Convert failed: ${err.message}`);
  } finally {
    hideLoading();
  }
});

function onDownloadJsonClick() {
  if (!lastResult) {
    alert("Run conversion first.");
    return;
  }
  downloadJsonFile(lastResult);
}

btnDownloadJson?.addEventListener("click", onDownloadJsonClick);
btnDownloadJsonTab?.addEventListener("click", onDownloadJsonClick);

btnFeatures.addEventListener("click", async () => {
  modal.classList.remove("hidden");
  const target = $("#modal-features");
  if (lastResult?.feature_verification) {
    renderFeatureTable(lastResult.feature_verification, target);
    return;
  }
  try {
    const res = await fetch("/api/features");
    const data = await res.json();
    renderFeatureTable(data.features, target);
  } catch {
    target.innerHTML = "<p>Could not load feature matrix.</p>";
  }
});

modalClose.addEventListener("click", () => modal.classList.add("hidden"));
$(".modal-backdrop").addEventListener("click", () => modal.classList.add("hidden"));

$$(".tab").forEach((tab) => {
  tab.addEventListener("click", () => {
    $$(".tab").forEach((t) => t.classList.remove("active"));
    $$(".tab-panel").forEach((p) => p.classList.remove("active"));
    tab.classList.add("active");
    $(`#tab-${tab.dataset.tab}`).classList.add("active");
  });
});

document.addEventListener("DOMContentLoaded", () => {
  checkHealth();
});
