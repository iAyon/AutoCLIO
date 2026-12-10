// AutoClioDS Application Controller (CLIO Data / AI CoP Architecture)

let currentRole = 'user';
let currentComputeMode = 'Cloud LLM (OpenAI GPT-4 / AWS Bedrock)';
let graphSimulation = null;
const resultsRegistry = new Map();

function escapeHtml(value) {
  return String(value ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

document.addEventListener('DOMContentLoaded', () => {
  fetchStats();
  loadGraphVisualization();
  setupEventListeners();
  loadAdminData();
});

// Setup Form Listeners
function setupEventListeners() {
  const searchForm = document.getElementById('search-form');
  if (searchForm) {
    searchForm.addEventListener('submit', (e) => {
      e.preventDefault();
      executeSearch();
    });
  }
}

// Role Switching Logic
function switchRole(role) {
  currentRole = role;
  document.getElementById('role-user-btn').classList.toggle('active', role === 'user');
  document.getElementById('role-admin-btn').classList.toggle('active', role === 'admin');

  document.getElementById('user-view').classList.toggle('active', role === 'user');
  document.getElementById('admin-view').classList.toggle('active', role === 'admin');

  if (role === 'admin') {
    loadAdminData();
  }
}

// Compute Engine Switcher (AI CoP Feature)
async function switchComputeMode(mode) {
  currentComputeMode = mode;
  try {
    await fetch('/api/compute', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ mode })
    });
    console.log(`Switched compute engine to: ${mode}`);
  } catch (err) {
    console.error("Failed to switch compute mode", err);
  }
}

// Admin Tab Switching
function switchAdminTab(tabId, btnEl) {
  document.querySelectorAll('.admin-tabs .tab-btn').forEach(btn => btn.classList.remove('active'));
  document.querySelectorAll('.tab-content').forEach(tab => tab.classList.remove('active'));

  if (btnEl) {
    btnEl.classList.add('active');
  }
  document.getElementById(tabId).classList.add('active');
}

// Set Query from Chip Suggestions
function setQuery(text) {
  document.getElementById('search-input').value = text;
  executeSearch();
}

// Fetch Overview Stats
async function fetchStats() {
  try {
    const res = await fetch('/api/stats');
    const data = await res.json();
    document.getElementById('stat-datasets').innerText = data.total_datasets || 0;
    document.getElementById('stat-libguides').innerText = data.total_libguides || 0;
    document.getElementById('stat-restricted').innerText = data.restricted_datasets || 0;
    if (data.compute_mode) {
      document.getElementById('compute-select').value = data.compute_mode;
    }
  } catch (err) {
    console.error("Failed to fetch stats", err);
  }
}

// Execute GraphRAG Search Query
async function executeSearch() {
  const query = document.getElementById('search-input').value.trim();
  const language = document.getElementById('search-language').value;
  if (!query) return;

  const container = document.getElementById('results-container');
  const statusEl = document.getElementById('search-status');
  statusEl.innerText = `Searching (${language})...`;
  statusEl.style.color = "#06b6d4";

  container.innerHTML = `
    <div class="placeholder-state">
      <i class="fa-solid fa-spinner fa-spin"></i>
      <p>Executing vector search, ${language} multilingual processing, and AWS Neptune graph traversal...</p>
    </div>
  `;

  try {
    const res = await fetch('/api/search', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ query, language })
    });

    const data = await res.json();
    statusEl.innerText = `Completed [${data.compute_mode || 'AI Eng'}]`;
    statusEl.style.color = "#10b981";

    renderSearchResults(data);
  } catch (err) {
    console.error("Search error", err);
    statusEl.innerText = "Error";
    statusEl.style.color = "#ef4444";
    container.innerHTML = `<div class="agent-alert restricted">Failed to execute discovery search. Server error.</div>`;
  }
}

// User Feedback Loop Handler (RLHF Upvote / Downvote)
async function sendFeedback(itemId, voteType) {
  try {
    const res = await fetch('/api/feedback', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ id: itemId, vote: voteType })
    });
    const data = await res.json();

    const upBtn = document.getElementById(`upvote-btn-${itemId}`);
    if (upBtn && data.upvotes !== undefined) {
      upBtn.innerHTML = `<i class="fa-solid fa-thumbs-up" style="color: var(--success-emerald);"></i> Helpful (${data.upvotes})`;
    }
    const downBtn = document.getElementById(`downvote-btn-${itemId}`);
    if (downBtn && data.downvotes !== undefined && voteType === 'downvote') {
      downBtn.innerHTML = `<i class="fa-solid fa-thumbs-down" style="color: #ef4444;"></i> (${data.downvotes})`;
    }
  } catch (err) {
    console.error("Feedback error", err);
  }
}

// AI Summary Modal Opener (lookup from registry avoids HTML attribute quote breakage)
function openAISummaryById(itemId) {
  const item = resultsRegistry.get(itemId);
  if (item) {
    openAISummary(item.title || '', item.description || '');
  }
}

// AI Summary Modal Opener (AI CoP Feature)
async function openAISummary(title, description) {
  const modal = document.getElementById('ai-summary-modal');
  const query = document.getElementById('search-input').value;

  document.getElementById('ai-summary-title').innerText = title;
  document.getElementById('ai-summary-engine').innerText = `Generated via: ${currentComputeMode}`;
  document.getElementById('ai-summary-text').innerText = "Generating AI synthesis and usage recommendations...";

  modal.classList.add('active');

  try {
    const res = await fetch('/api/summarize', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ title, description, query })
    });

    const data = await res.json();
    document.getElementById('ai-summary-text').innerText = data.ai_summary;
    
    const list = document.getElementById('ai-recommendations-list');
    list.innerHTML = '';
    (data.usage_recommendations || []).forEach(rec => {
      const li = document.createElement('li');
      li.textContent = rec;
      list.appendChild(li);
    });
  } catch (err) {
    document.getElementById('ai-summary-text').innerText = "Failed to generate AI synthesis.";
  }
}

function closeAISummary() {
  document.getElementById('ai-summary-modal').classList.remove('active');
}

// Render Search Results Cards
function renderSearchResults(data) {
  const container = document.getElementById('results-container');
  container.innerHTML = '';

  const topMatch = data.top_match;
  if (!topMatch) {
    container.innerHTML = `<div class="placeholder-state"><p>No relevant resources matched your query.</p></div>`;
    return;
  }

  const isDataset = topMatch.type === 'Dataset';
  const isRestricted = topMatch.access_level === 'Restricted';
  const isLowConfidence = data.confidence_status === 'low_confidence';

  if (isLowConfidence && data.recommended_referral) {
    const ref = data.recommended_referral;
    container.insertAdjacentHTML('beforeend', `
      <div class="agent-alert restricted" style="margin-bottom: 1rem; border-left: 4px solid #38bdf8;">
        <strong><i class="fa-solid fa-compass"></i> NO DIRECT CATALOG MATCH IN CURRENT PROTOTYPE INDEX</strong>
        <span>Highest candidate score (${(topMatch.score * 100).toFixed(1)}%) is below our ${(data.confidence_threshold * 100).toFixed(1)}% direct-match confidence threshold.</span>
        <div style="margin-top: 0.5rem; padding: 0.5rem 0.65rem; background: rgba(0,0,0,0.25); border-radius: 6px; font-size: 0.82rem; line-height: 1.45;">
          <p style="margin: 0 0 0.45rem 0; color: #e2e8f0;">${escapeHtml(ref.reason)}</p>
          <a href="${escapeHtml(ref.url)}" target="_blank" class="btn btn-sm btn-primary" style="text-decoration: none; font-weight: 600; display: inline-flex; align-items: center; gap: 0.4rem;">
            <i class="fa-solid fa-user-tie"></i> Contact Research Data Services (RDS) ↗
          </a>
        </div>
      </div>
      <h4 style="margin: 0.25rem 0 0.6rem 0; color: var(--text-muted); font-size: 0.85rem;">Closest Related References (Low Confidence)</h4>
    `);
  }

  let alertMarkup = '';
  let directLinkBtn = '';

  if (isDataset) {
    if (isRestricted) {
      alertMarkup = `
        <div class="agent-alert restricted">
          <strong><i class="fa-solid fa-triangle-exclamation"></i> AGENT ALERT: RESTRICTED ACCESS DATASET</strong>
          <span>Hosted on <strong>${escapeHtml(topMatch.platform)}</strong>. Excluded from default CLIO catalog search.</span>
          <div style="margin-top: 0.5rem; padding: 0.4rem 0.6rem; background: rgba(0,0,0,0.25); border-radius: 6px; font-size: 0.8rem; line-height: 1.4;">
            <strong style="color: #fbbf24;"><i class="fa-solid fa-route"></i> How to Access & Navigate:</strong>
            <ol style="margin: 0.25rem 0 0 1.1rem; padding: 0; color: #e2e8f0;">
              <li>Click the <strong>Request Access on Redivis</strong> button below to open the dataset workspace.</li>
              <li>Log in with your Columbia UNI credentials.</li>
              <li>Submit your project Data Use Agreement (DUA) to custodian <strong>${escapeHtml(topMatch.manager || 'Data Manager')}</strong> for approval.</li>
            </ol>
          </div>
        </div>
      `;
      directLinkBtn = `
        <a href="${escapeHtml(topMatch.url || 'https://columbia.redivis.com')}" target="_blank" class="btn btn-sm" style="background: linear-gradient(135deg, #f59e0b, #d97706); color: #fff; text-decoration: none; font-weight: 600; display: inline-flex; align-items: center; gap: 0.4rem;">
          <i class="fa-solid fa-lock-open"></i> Request Access on Redivis ↗
        </a>
      `;
    } else {
      const isOpensource = topMatch.access_level === 'Open Access';
      alertMarkup = `
        <div class="agent-alert licensed">
          <strong><i class="fa-solid fa-circle-check"></i> ${isOpensource ? 'OPEN ACCESS DATASET' : 'COLUMBIA-LICENSED ACCESS'}</strong>
          <span>${isOpensource ? 'Publicly available for academic research.' : 'Available to Columbia affiliates via UNI authentication on CLIO catalog.'}</span>
          <div style="margin-top: 0.5rem; padding: 0.4rem 0.6rem; background: rgba(0,0,0,0.25); border-radius: 6px; font-size: 0.8rem; line-height: 1.4;">
            <strong style="color: #38bdf8;"><i class="fa-solid fa-route"></i> How to Access & Navigate:</strong>
            <ol style="margin: 0.25rem 0 0 1.1rem; padding: 0; color: #e2e8f0;">
              <li>Click <strong>Open Resource</strong> below to access the dataset directly.</li>
              ${topMatch.index_key ? `<li>In CLIO, use key index <code>${escapeHtml(topMatch.index_key)}</code> to retrieve catalog files.</li>` : '<li>Log in with your Columbia UNI if prompted.</li>'}
              <li>Download tables, spatial layers, or query via API directly.</li>
            </ol>
          </div>
        </div>
      `;
      directLinkBtn = `
        <a href="${escapeHtml(topMatch.url || 'https://clio.columbia.edu')}" target="_blank" class="btn btn-sm btn-primary" style="text-decoration: none; font-weight: 600; display: inline-flex; align-items: center; gap: 0.4rem;">
          <i class="fa-solid fa-arrow-up-right-from-square"></i> Open Resource (${escapeHtml(topMatch.platform || 'Direct')}) ↗
        </a>
      `;
    }
  } else {
    alertMarkup = `
      <div class="agent-alert licensed">
        <strong><i class="fa-solid fa-lightbulb"></i> CURATED RESEARCH LIBGUIDE</strong>
        <span>Targeted for program: <strong>${escapeHtml(topMatch.program || 'General')}</strong>. Refer to guide tabs for analysis workflows.</span>
        <div style="margin-top: 0.5rem; padding: 0.4rem 0.6rem; background: rgba(0,0,0,0.25); border-radius: 6px; font-size: 0.8rem; line-height: 1.4;">
          <strong style="color: #38bdf8;"><i class="fa-solid fa-route"></i> How to Access & Navigate:</strong>
          <ol style="margin: 0.25rem 0 0 1.1rem; padding: 0; color: #e2e8f0;">
            <li>Click <strong>View Columbia Libguide</strong> to open the full subject portal.</li>
            <li>Explore curated tabs, citation guides, and methodological instructions.</li>
          </ol>
        </div>
      </div>
    `;
    directLinkBtn = `
      <a href="${escapeHtml(topMatch.url || 'https://guides.library.columbia.edu')}" target="_blank" class="btn btn-sm btn-primary" style="text-decoration: none; font-weight: 600; display: inline-flex; align-items: center; gap: 0.4rem;">
        <i class="fa-solid fa-book-open"></i> View Columbia Libguide ↗
      </a>
    `;
  }

  const cypherQuery = data.neptune_graph_context ? data.neptune_graph_context.cypher_query : '';

  const cardHtml = `
    <div class="match-card top-match">
      <div class="match-header">
        <div class="match-title">[${escapeHtml(topMatch.type)}] ${escapeHtml(topMatch.title)}</div>
        <span class="score-badge"><i class="fa-solid fa-bullseye"></i> ${(topMatch.score * 100).toFixed(1)}% Match</span>
      </div>
      <p class="match-desc">${escapeHtml(topMatch.description)}</p>
      ${alertMarkup}
      ${cypherQuery ? `<div class="cypher-box"><strong>AWS Neptune Cypher Traversal:</strong><br>${escapeHtml(cypherQuery)}</div>` : ''}

      <!-- AI CoP Actions Toolbar -->
      <div class="card-actions" style="display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 0.5rem; margin-top: 0.75rem;">
        <div class="feedback-buttons">
          <button id="upvote-btn-${escapeHtml(topMatch.id)}" class="vote-btn" onclick="sendFeedback('${escapeHtml(topMatch.id)}', 'upvote')">
            <i class="fa-solid fa-thumbs-up"></i> Helpful (${topMatch.upvotes || 0})
          </button>
          <button id="downvote-btn-${escapeHtml(topMatch.id)}" class="vote-btn" onclick="sendFeedback('${escapeHtml(topMatch.id)}', 'downvote')">
            <i class="fa-solid fa-thumbs-down"></i>${topMatch.downvotes ? ` (${topMatch.downvotes})` : ''}
          </button>
        </div>

        <div style="display: flex; gap: 0.5rem; align-items: center; flex-wrap: wrap;">
          ${directLinkBtn}
          <button class="btn btn-sm btn-accent" onclick="openAISummaryById('${escapeHtml(topMatch.id)}')">
            <i class="fa-solid fa-wand-magic-sparkles"></i> AI Synthesis & Guidelines
          </button>
        </div>
      </div>
    </div>
  `;

  resultsRegistry.clear();
  resultsRegistry.set(topMatch.id, topMatch);
  container.insertAdjacentHTML('beforeend', cardHtml);

  // Render secondary matches
  const otherMatches = (data.all_results || []).slice(1);
  if (otherMatches.length > 0) {
    container.insertAdjacentHTML('beforeend', `<h4 style="margin-top: 1rem; color: var(--text-muted); font-size: 0.85rem;">Other Relevant Matches</h4>`);
    otherMatches.forEach(item => {
      resultsRegistry.set(item.id, item);
      const itemUrl = item.url || (item.type === 'Libguide' ? 'https://guides.library.columbia.edu' : 'https://clio.columbia.edu');
      container.insertAdjacentHTML('beforeend', `
        <div class="match-card" style="padding: 0.85rem;">
          <div class="match-header">
            <div class="match-title" style="font-size: 0.95rem;">[${escapeHtml(item.type)}] ${escapeHtml(item.title)}</div>
            <span class="score-badge" style="font-size: 0.7rem;">${(item.score * 100).toFixed(1)}%</span>
          </div>
          <p class="match-desc" style="font-size: 0.8rem; margin: 0.25rem 0;">${escapeHtml(item.description)}</p>
          <div style="display: flex; justify-content: flex-end; gap: 0.4rem; margin-top: 0.4rem;">
            <a href="${escapeHtml(itemUrl)}" target="_blank" class="btn btn-sm btn-outline" style="padding: 0.2rem 0.5rem; font-size: 0.75rem; text-decoration: none;">
              <i class="fa-solid fa-arrow-up-right-from-square"></i> Open ↗
            </a>
            <button class="btn btn-sm btn-outline" style="padding: 0.2rem 0.5rem; font-size: 0.75rem;" onclick="openAISummaryById('${escapeHtml(item.id)}')">
              <i class="fa-solid fa-wand-magic-sparkles"></i> AI Summary
            </button>
          </div>
        </div>
      `);
    });
  }
}

// Load D3 Force-Directed Graph Visualization
async function loadGraphVisualization() {
  try {
    const res = await fetch('/api/graph');
    const data = await res.json();
    renderD3Graph(data.nodes, data.edges);
  } catch (err) {
    console.error("Failed to load graph visualization", err);
  }
}

function renderD3Graph(nodes, edges) {
  const container = document.getElementById('graph-canvas-container');
  const width = container.clientWidth || 600;
  const height = container.clientHeight || 450;

  d3.select("#graph-svg").selectAll("*").remove();
  const svg = d3.select("#graph-svg")
    .attr("viewBox", [0, 0, width, height]);

  const g = svg.append("g");

  svg.call(d3.zoom().on("zoom", (event) => {
    g.attr("transform", event.transform);
  }));

  const simulation = d3.forceSimulation(nodes)
    .force("link", d3.forceLink(edges).id(d => d.id).distance(100))
    .force("charge", d3.forceManyBody().strength(-220))
    .force("center", d3.forceCenter(width / 2, height / 2));

  const link = g.append("g")
    .selectAll("line")
    .data(edges)
    .join("line")
    .attr("stroke", "rgba(255,255,255,0.15)")
    .attr("stroke-width", 1.5);

  const node = g.append("g")
    .selectAll("circle")
    .data(nodes)
    .join("circle")
    .attr("r", d => d.type === 'Dataset' ? 14 : d.type === 'Libguide' ? 12 : 9)
    .attr("fill", d => {
      if (d.type === 'Dataset') return '#6366f1';
      if (d.type === 'Libguide') return '#06b6d4';
      if (d.type === 'Platform') return '#f59e0b';
      if (d.type === 'AcademicProgram') return '#10b981';
      return '#ec4899';
    })
    .attr("stroke", "#fff")
    .attr("stroke-width", 1.5)
    .call(drag(simulation));

  const labels = g.append("g")
    .selectAll("text")
    .data(nodes)
    .join("text")
    .text(d => d.label)
    .attr("font-size", "10px")
    .attr("fill", "#9ca3af")
    .attr("dx", 16)
    .attr("dy", 4);

  node.append("title").text(d => `${d.type}: ${d.label}`);

  simulation.on("tick", () => {
    link
      .attr("x1", d => d.source.x)
      .attr("y1", d => d.source.y)
      .attr("x2", d => d.target.x)
      .attr("y2", d => d.target.y);

    node
      .attr("cx", d => d.x)
      .attr("cy", d => d.y);

    labels
      .attr("x", d => d.x)
      .attr("y", d => d.y);
  });
}

function drag(simulation) {
  function dragstarted(event) {
    if (!event.active) simulation.alphaTarget(0.3).restart();
    event.subject.fx = event.subject.x;
    event.subject.fy = event.subject.y;
  }
  function dragged(event) {
    event.subject.fx = event.x;
    event.subject.fy = event.y;
  }
  function dragended(event) {
    if (!event.active) simulation.alphaTarget(0);
    event.subject.fx = null;
    event.subject.fy = null;
  }
  return d3.drag().on("start", dragstarted).on("drag", dragged).on("end", dragended);
}

// Load Admin Datasets & Libguides Tables
async function loadAdminData() {
  loadAdminDatasets();
  loadAdminLibguides();
}

async function loadAdminDatasets() {
  const tbody = document.getElementById('admin-datasets-tbody');
  try {
    const res = await fetch('/api/admin/datasets');
    const datasets = await res.json();
    tbody.innerHTML = '';
    if (datasets.length === 0) {
      tbody.innerHTML = `<tr><td colspan="7" class="text-center">No datasets in graph.</td></tr>`;
      return;
    }
    datasets.forEach(ds => {
      tbody.innerHTML += `
        <tr>
          <td><code>${escapeHtml(ds.id)}</code></td>
          <td><strong>${escapeHtml(ds.title)}</strong></td>
          <td><span class="badge badge-accent">${escapeHtml(ds.platform || 'CLIO')}</span></td>
          <td><span class="badge ${ds.access_level === 'Restricted' ? 'badge-warning' : 'badge-success'}">${escapeHtml(ds.access_level)}</span></td>
          <td>${escapeHtml(ds.manager || 'N/A')}</td>
          <td>${escapeHtml(ds.language || 'English')}</td>
          <td>
            <button class="btn btn-sm btn-danger" onclick="deleteDataset('${escapeHtml(ds.id)}')"><i class="fa-solid fa-trash"></i> Delete</button>
          </td>
        </tr>
      `;
    });
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="7" class="text-center text-danger">Failed to load datasets.</td></tr>`;
  }
}

async function loadAdminLibguides() {
  const tbody = document.getElementById('admin-libguides-tbody');
  try {
    const res = await fetch('/api/admin/libguides');
    const libguides = await res.json();
    tbody.innerHTML = '';
    if (libguides.length === 0) {
      tbody.innerHTML = `<tr><td colspan="5" class="text-center">No libguides in graph.</td></tr>`;
      return;
    }
    libguides.forEach(lg => {
      tbody.innerHTML += `
        <tr>
          <td><code>${escapeHtml(lg.id)}</code></td>
          <td><strong>${escapeHtml(lg.title)}</strong></td>
          <td><span class="badge badge-accent">${escapeHtml(lg.program || 'General')}</span></td>
          <td>${escapeHtml(lg.description)}</td>
          <td>
            <button class="btn btn-sm btn-danger" onclick="deleteLibguide('${escapeHtml(lg.id)}')"><i class="fa-solid fa-trash"></i> Delete</button>
          </td>
        </tr>
      `;
    });
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="5" class="text-center text-danger">Failed to load libguides.</td></tr>`;
  }
}

// Shared helper attaching X-Admin-Key when server enforces admin auth
async function adminFetch(url, options = {}) {
  const buildHeaders = () => {
    const key = sessionStorage.getItem('autocliods_admin_key') || '';
    return {
      ...(options.headers || {}),
      ...(key ? { 'X-Admin-Key': key } : {})
    };
  };
  let res = await fetch(url, { ...options, headers: buildHeaders() });
  if (res.status === 401) {
    const entered = window.prompt('Admin API key required for catalog modifications:');
    if (entered) {
      sessionStorage.setItem('autocliods_admin_key', entered.trim());
      res = await fetch(url, { ...options, headers: buildHeaders() });
    }
  }
  return res;
}

// Delete Handlers
async function deleteDataset(id) {
  if (!confirm(`Delete dataset ${id}?`)) return;
  const res = await adminFetch(`/api/admin/datasets/${id}`, { method: 'DELETE' });
  if (!res.ok) {
    alert('Admin authorization failed.');
    return;
  }
  loadAdminDatasets();
  fetchStats();
  loadGraphVisualization();
}

async function deleteLibguide(id) {
  if (!confirm(`Delete libguide ${id}?`)) return;
  const res = await adminFetch(`/api/admin/libguides/${id}`, { method: 'DELETE' });
  if (!res.ok) {
    alert('Admin authorization failed.');
    return;
  }
  loadAdminLibguides();
  fetchStats();
  loadGraphVisualization();
}

// Live Ingestion Sync Trigger
async function triggerLiveIngest() {
  const logEl = document.getElementById('ingest-log-output');
  logEl.innerText = "Triggering live API connectors (Redivis API, CLIO AI Repository, Springshare API)...\nBuilding vector embeddings...";

  try {
    const res = await adminFetch('/api/admin/ingest', { method: 'POST' });
    const data = await res.json();

    logEl.innerText = JSON.stringify(data, null, 2);
    if (!res.ok) return;
    loadAdminDatasets();
    fetchStats();
    loadGraphVisualization();
  } catch (err) {
    logEl.innerText = "Failed to sync API connectors.";
  }
}

// Run Cypher Console Query
async function runCypherQuery() {
  const query = document.getElementById('cypher-input').value;
  const resultEl = document.getElementById('cypher-result');
  resultEl.innerText = "Executing query against AWS Neptune endpoint...";

  try {
    const res = await fetch('/api/admin/cypher', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ query })
    });
    const data = await res.json();
    resultEl.innerText = JSON.stringify(data, null, 2);
  } catch (err) {
    resultEl.innerText = "Cypher execution error.";
  }
}

// Modal Form Controls
function openAddModal(type) {
  document.getElementById('modal-node-type').value = type;
  document.getElementById('modal-title').innerText = type === 'dataset' ? 'Add New Dataset Node' : 'Add New Libguide Node';
  document.getElementById('dataset-fields').style.display = type === 'dataset' ? 'block' : 'none';
  document.getElementById('libguide-fields').style.display = type === 'libguide' ? 'block' : 'none';

  document.getElementById('modal-form').reset();
  document.getElementById('item-modal').classList.add('active');
}

function closeModal() {
  document.getElementById('item-modal').classList.remove('active');
}

async function handleModalSubmit(e) {
  e.preventDefault();
  const type = document.getElementById('modal-node-type').value;

  let res;
  if (type === 'dataset') {
    const payload = {
      title: document.getElementById('modal-input-title').value,
      description: document.getElementById('modal-input-description').value,
      platform: document.getElementById('modal-input-platform').value,
      access_level: document.getElementById('modal-input-access').value,
      manager: document.getElementById('modal-input-manager').value,
      url: document.getElementById('modal-input-url').value,
      index_key: document.getElementById('modal-input-index-key').value,
      project_permissions: document.getElementById('modal-input-permissions').value
    };
    res = await adminFetch('/api/admin/datasets', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });
  } else {
    const payload = {
      title: document.getElementById('modal-input-title').value,
      description: document.getElementById('modal-input-description').value,
      program: document.getElementById('modal-input-program').value,
      url: document.getElementById('modal-input-url').value
    };
    res = await adminFetch('/api/admin/libguides', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });
  }

  if (!res.ok) {
    alert('Admin authorization failed.');
    return;
  }

  closeModal();
  loadAdminData();
  fetchStats();
  loadGraphVisualization();
}
