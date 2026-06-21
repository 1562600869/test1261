const API = {
  plants: '/api/plants',
  plantsStats: '/api/plants/stats',
  tours: '/api/tours',
  toursToday: '/api/tours/today',
  registrations: '/api/registrations',
  cancelReg: '/api/registrations/cancel',
  finishTour: '/api/tours/finish'
};

const CATEGORY_ICONS = {
  '乔木': '🌳',
  '灌木': '🌿',
  '草本': '🌱',
  '藤本': '🍃',
  '水生': '🪷',
  '多肉': '🌵'
};

function showToast(msg, type = 'info') {
  const toast = document.getElementById('toast');
  toast.textContent = msg;
  toast.className = `toast show ${type}`;
  setTimeout(() => toast.className = 'toast hidden', 2800);
}

async function fetchJSON(url, options = {}) {
  const resp = await fetch(url, {
    headers: { 'Content-Type': 'application/json' },
    ...options
  });
  const data = await resp.json().catch(() => ({}));
  if (!resp.ok) {
    showToast(data.error || '请求失败', 'error');
    throw new Error(data.error || '请求失败');
  }
  return data;
}

document.addEventListener('DOMContentLoaded', () => {
  initTabs();
  initStatsMonthDefault();
  loadTodayTours();
  loadTours();
  loadPlants();
});

function initTabs() {
  document.querySelectorAll('.tab-btn').forEach(btn => {
    btn.addEventListener('click', () => {
      document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
      document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));
      btn.classList.add('active');
      document.getElementById('tab-' + btn.dataset.tab).classList.add('active');
      if (btn.dataset.tab === 'stats') loadPlantStats();
    });
  });
}

function initStatsMonthDefault() {
  const now = new Date();
  const ym = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}`;
  document.getElementById('stats-month').value = ym;
}

function formatDateTime(dtStr) {
  if (!dtStr) return '';
  const d = new Date(dtStr);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')} ${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`;
}

function statusBadge(status) {
  const map = {
    '开放报名': 'badge-green',
    '已满': 'badge-orange',
    '已结束': 'badge-gray'
  };
  return `<span class="badge ${map[status] || 'badge-gray'}">${status}</span>`;
}

async function loadTodayTours() {
  const data = await fetchJSON(API.toursToday);
  const label = document.getElementById('today-date-label');
  label.textContent = `今天是 ${data.today}`;
  const container = document.getElementById('today-tours-container');
  if (!data.tours || data.tours.length === 0) {
    container.innerHTML = `<div class="empty-state">今日暂无导览安排</div>`;
    return;
  }
  container.innerHTML = data.tours.map(renderTourCard).join('');
}

async function loadTours() {
  const tours = await fetchJSON(API.tours);
  const container = document.getElementById('tours-container');
  if (tours.length === 0) {
    container.innerHTML = `<div class="empty-state">暂无导览团，请点击上方按钮新增</div>`;
    return;
  }
  container.innerHTML = tours.map(renderTourCard).join('');
}

function renderTourCard(t) {
  const pct = Math.min(100, Math.round((t.current_count / t.max_capacity) * 100));
  const regList = (t.registrations || []).map(r => `
    <div class="reg-item">
      <span>${r.visitor_name}（${r.visitor_phone}）</span>
      ${t.status !== '已结束' ? `<button class="btn-danger btn-sm" onclick="cancelRegistration(${r.id})">取消报名</button>` : ''}
    </div>
  `).join('') || '<div class="empty-sm">暂无报名</div>';

  return `
    <div class="tour-card">
      <div class="tour-header">
        <div class="tour-title">
          <strong>${t.name}</strong>
          ${statusBadge(t.status)}
        </div>
        <div class="tour-guide">导览员：${t.guide}</div>
      </div>
      <div class="tour-meta">
        <span>🕐 ${formatDateTime(t.tour_datetime)}</span>
        <span>👥 ${t.current_count}/${t.max_capacity}</span>
      </div>
      <div class="progress-wrap">
        <div class="progress-bar" style="width:${pct}%"></div>
      </div>
      <div class="tour-actions">
        ${t.status === '开放报名' ? `<button class="btn-success btn-sm" onclick="openRegisterModal(${t.id}, '${t.name.replace(/'/g, "\\'")}', '${formatDateTime(t.tour_datetime)}')">游客报名</button>` : ''}
        ${t.status !== '已结束' ? `<button class="btn-secondary btn-sm" onclick="finishTour(${t.id})">标记结束</button>` : ''}
      </div>
      <div class="reg-section">
        <div class="reg-toggle" onclick="toggleRegList(this)">
          <span>📝 报名名单（${t.registrations?.length || 0}）</span>
          <span class="arrow">▼</span>
        </div>
        <div class="reg-list hidden">${regList}</div>
      </div>
    </div>
  `;
}

function toggleRegList(el) {
  const list = el.nextElementSibling;
  const arrow = el.querySelector('.arrow');
  list.classList.toggle('hidden');
  arrow.textContent = list.classList.contains('hidden') ? '▼' : '▲';
}

async function loadPlants() {
  const cat = document.getElementById('plant-category-filter').value;
  const url = cat ? `${API.plants}?category=${encodeURIComponent(cat)}` : API.plants;
  const plants = await fetchJSON(url);
  const container = document.getElementById('plants-container');
  if (plants.length === 0) {
    container.innerHTML = `<div class="empty-state">暂无植物档案，请点击上方按钮录入</div>`;
    return;
  }
  const bloomName = m => `${m}月`;
  container.innerHTML = `<table class="data-table">
    <thead><tr>
      <th>植物名</th><th>科属</th><th>类别</th><th>花期</th><th>分布区域</th><th>录入时间</th>
    </tr></thead>
    <tbody>${plants.map(p => `
      <tr>
        <td><strong>${p.name}</strong></td>
        <td>${p.family} · ${p.genus}</td>
        <td>${CATEGORY_ICONS[p.category] || ''} ${p.category}</td>
        <td>${bloomName(p.bloom_month)}</td>
        <td>${p.area}</td>
        <td class="muted">${formatDateTime(p.created_at)}</td>
      </tr>`).join('')}
    </tbody></table>`;
}

async function loadPlantStats() {
  const ym = document.getElementById('stats-month').value;
  if (!ym) return;
  const [y, m] = ym.split('-');
  const data = await fetchJSON(`${API.plantsStats}?year=${y}&month=${parseInt(m)}`);
  const container = document.getElementById('stats-container');
  const stats = data.stats;
  const total = Object.values(stats).reduce((a, b) => a + b, 0);
  const maxVal = Math.max(1, ...Object.values(stats));
  const rows = Object.entries(stats).map(([cat, cnt]) => {
    const w = Math.round((cnt / maxVal) * 100);
    return `
      <div class="stat-row">
        <div class="stat-label">${CATEGORY_ICONS[cat] || ''} ${cat}</div>
        <div class="stat-bar-wrap">
          <div class="stat-bar" style="width:${w}%"></div>
        </div>
        <div class="stat-value"><strong>${cnt}</strong> 种</div>
      </div>`;
  }).join('');
  container.innerHTML = `
    <div class="stat-summary">${y}年${m}月共录入 <strong class="hl">${total}</strong> 种植物</div>
    <div class="stats-chart">${rows}</div>
  `;
}

function openTourModal() {
  document.getElementById('tour-form').reset();
  const now = new Date();
  now.setMinutes(0, 0, 0);
  now.setHours(now.getHours() + 1);
  const dt = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}T${String(now.getHours()).padStart(2, '0')}:${String(now.getMinutes()).padStart(2, '0')}`;
  document.getElementById('tour-datetime').min = dt;
  document.getElementById('tour-datetime').value = dt;
  document.getElementById('tour-modal').classList.remove('hidden');
}

function closeTourModal() {
  document.getElementById('tour-modal').classList.add('hidden');
}

async function createTour(e) {
  e.preventDefault();
  const name = document.getElementById('tour-name').value.trim();
  const dt = document.getElementById('tour-datetime').value;
  const cap = parseInt(document.getElementById('tour-capacity').value);
  const guide = document.getElementById('tour-guide').value.trim();
  await fetchJSON(API.tours, {
    method: 'POST',
    body: JSON.stringify({
      name, tour_datetime: dt, max_capacity: cap, guide
    })
  });
  showToast('导览团创建成功', 'success');
  closeTourModal();
  loadTours();
  loadTodayTours();
}

function openPlantModal() {
  document.getElementById('plant-form').reset();
  document.getElementById('plant-modal').classList.remove('hidden');
}

function closePlantModal() {
  document.getElementById('plant-modal').classList.add('hidden');
}

async function createPlant(e) {
  e.preventDefault();
  const payload = {
    name: document.getElementById('plant-name').value.trim(),
    family: document.getElementById('plant-family').value.trim(),
    genus: document.getElementById('plant-genus').value.trim(),
    category: document.getElementById('plant-category').value,
    bloom_month: parseInt(document.getElementById('plant-bloom').value),
    area: document.getElementById('plant-area').value.trim()
  };
  await fetchJSON(API.plants, { method: 'POST', body: JSON.stringify(payload) });
  showToast('植物档案录入成功', 'success');
  closePlantModal();
  loadPlants();
  loadPlantStats();
}

function openRegisterModal(tourId, tourName, tourDt) {
  document.getElementById('register-form').reset();
  document.getElementById('register-tour-id').value = tourId;
  document.getElementById('register-tour-info').innerHTML = `
    <div class="register-info">
      <strong>${tourName}</strong><br>
      <span class="muted">🕐 ${tourDt}</span>
    </div>
  `;
  document.getElementById('register-modal').classList.remove('hidden');
}

function closeRegisterModal() {
  document.getElementById('register-modal').classList.add('hidden');
}

async function createRegistration(e) {
  e.preventDefault();
  const tourId = parseInt(document.getElementById('register-tour-id').value);
  const name = document.getElementById('register-name').value.trim();
  const phone = document.getElementById('register-phone').value.trim();
  await fetchJSON(API.registrations, {
    method: 'POST',
    body: JSON.stringify({ tour_id: tourId, visitor_name: name, visitor_phone: phone })
  });
  showToast('报名成功', 'success');
  closeRegisterModal();
  loadTours();
  loadTodayTours();
}

async function cancelRegistration(regId) {
  if (!confirm('确定要取消此报名吗？')) return;
  await fetchJSON(API.cancelReg, { method: 'POST', body: JSON.stringify({ id: regId }) });
  showToast('已取消报名', 'success');
  loadTours();
  loadTodayTours();
}

async function finishTour(tourId) {
  if (!confirm('确定将此导览团标记为已结束吗？')) return;
  await fetchJSON(API.finishTour, { method: 'POST', body: JSON.stringify({ id: tourId }) });
  showToast('已标记为已结束', 'success');
  loadTours();
  loadTodayTours();
}
