// App State
let currentStore = 'store_alpha';
let charts = {};

// DOM Elements
const storeSelector = document.getElementById('storeSelector');
const customerSelector = document.getElementById('customerSelector');
const navItems = document.querySelectorAll('.nav-item');
const views = document.querySelectorAll('.view');
const viewTitle = document.getElementById('viewTitle');
const storeIdDisplay = document.getElementById('storeIdDisplay');

// Initialize
document.addEventListener('DOMContentLoaded', () => {
    setupEventListeners();
    refreshData();
});

function setupEventListeners() {
    // Navigation
    navItems.forEach(item => {
        item.addEventListener('click', () => {
            const targetView = item.getAttribute('data-view');
            switchView(targetView);
            
            navItems.forEach(i => i.classList.remove('active'));
            item.classList.add('active');
        });
    });

    // Store Selection
    storeSelector.addEventListener('change', (e) => {
        currentStore = e.target.value;
        storeIdDisplay.textContent = currentStore;
        refreshData();
    });

    // AI Recommendation Button
    document.getElementById('getRecommendationBtn').addEventListener('click', fetchAIRecommendation);
}

function switchView(viewId) {
    views.forEach(v => v.classList.add('hidden'));
    document.getElementById(viewId + 'View').classList.remove('hidden');
    
    const titleMap = {
        'dashboard': 'Analytics Overview',
        'ai-hub': 'AI Intelligence Hub',
        'catalog': 'Store Catalog'
    };
    viewTitle.textContent = titleMap[viewId];
}

async function refreshData() {
    updateAPIStatus('connecting');
    try {
        await Promise.all([
            fetchStats(),
            fetchTopTitles(),
            fetchCustomers()
        ]);
        updateAPIStatus('connected');
    } catch (err) {
        console.error('Refresh error:', err);
        updateAPIStatus('error');
    }
}

function updateAPIStatus(status) {
    const badge = document.getElementById('apiStatus');
    const dot = badge.querySelector('.status-dot');
    
    if (status === 'connected') {
        badge.style.color = '#10b981';
        dot.style.background = '#10b981';
        dot.style.boxShadow = '0 0 8px #10b981';
    } else if (status === 'connecting') {
        badge.style.color = '#3b82f6';
        dot.style.background = '#3b82f6';
        dot.style.boxShadow = '0 0 8px #3b82f6';
    } else {
        badge.style.color = '#ef4444';
        dot.style.background = '#ef4444';
        dot.style.boxShadow = '0 0 8px #ef4444';
    }
}

async function fetchStats() {
    // Fetch Sales by Genre
    const genreRes = await fetch(`/api/${currentStore}/stats/sales-by-genre`);
    const genreData = await genreRes.json();
    
    // Fetch Daily Revenue
    const revRes = await fetch(`/api/${currentStore}/stats/daily-revenue`);
    const revData = await revRes.json();

    updateMetrics(genreData, revData);
    updateCharts(genreData, revData);
}

function updateMetrics(genreData, revData) {
    let totalRevenue = 0;
    let totalUnits = 0;
    
    genreData.forEach(item => {
        totalRevenue += parseFloat(item.revenue || 0);
        totalUnits += item.units_sold || 0;
    });

    document.getElementById('statTotalRevenue').textContent = `$${totalRevenue.toLocaleString(undefined, {minimumFractionDigits: 2})}`;
    document.getElementById('statTotalOrders').textContent = totalUnits.toLocaleString();
    
    const avg = totalUnits > 0 ? (totalRevenue / totalUnits) : 0;
    document.getElementById('statAvgOrder').textContent = `$${avg.toLocaleString(undefined, {minimumFractionDigits: 2})}`;
}

async function fetchTopTitles() {
    const res = await fetch(`/api/${currentStore}/stats/top-titles`);
    const data = await res.json();
    
    const tbody = document.querySelector('#topTitlesTable tbody');
    tbody.innerHTML = '';
    
    data.forEach(item => {
        const tr = document.createElement('tr');
        tr.innerHTML = `
            <td>${item.title}</td>
            <td><span class="genre-tag">${item.genre}</span></td>
            <td>${item.purchases}</td>
            <td>PC / PS5</td>
        `;
        tbody.appendChild(tr);
    });
}

async function fetchCustomers() {
    const res = await fetch(`/api/${currentStore}/customers`);
    const data = await res.json();
    
    customerSelector.innerHTML = '<option value="">Select a customer...</option>';
    data.forEach(c => {
        const opt = document.createElement('option');
        opt.value = c.customer_id;
        opt.textContent = `${c.name} (${c.email})`;
        customerSelector.appendChild(opt);
    });
}

function updateCharts(genreData, revData) {
    // Genre Chart - Pie/Doughnut
    const genreCtx = document.getElementById('genreChart').getContext('2d');
    if (charts.genre) charts.genre.destroy();
    
    charts.genre = new Chart(genreCtx, {
        type: 'doughnut',
        data: {
            labels: genreData.map(d => d.genre),
            datasets: [{
                data: genreData.map(d => d.revenue),
                backgroundColor: ['#3b82f6', '#ec4899', '#8b5cf6', '#10b981', '#f59e0b', '#ef4444'],
                borderWidth: 0
            }]
        },
        options: {
            plugins: { legend: { position: 'right', labels: { color: '#9ca3af', font: { family: 'Outfit' } } } },
            cutout: '70%'
        }
    });

    // Revenue Chart - Line
    const revCtx = document.getElementById('revenueChart').getContext('2d');
    if (charts.revenue) charts.revenue.destroy();
    
    charts.revenue = new Chart(revCtx, {
        type: 'line',
        data: {
            labels: revData.map(d => d.sale_date),
            datasets: [{
                label: 'Revenue',
                data: revData.map(d => d.revenue),
                borderColor: '#3b82f6',
                backgroundColor: 'rgba(59, 130, 246, 0.1)',
                fill: true,
                tension: 0.4
            }]
        },
        options: {
            scales: {
                y: { grid: { color: 'rgba(255,255,255,0.05)' }, ticks: { color: '#9ca3af' } },
                x: { grid: { display: false }, ticks: { color: '#9ca3af' } }
            },
            plugins: { legend: { display: false } }
        }
    });
}

async function fetchAIRecommendation() {
    const customerId = customerSelector.value;
    if (!customerId) {
        alert('Please select a customer first');
        return;
    }

    const loading = document.getElementById('aiLoading');
    const result = document.getElementById('aiResult');
    
    loading.classList.remove('hidden');
    result.classList.add('hidden');

    try {
        const res = await fetch(`/api/${currentStore}/recommend/${customerId}`);
        const data = await res.json();
        
        document.getElementById('aiSummaryText').textContent = data.summary;
        
        const grid = document.getElementById('aiRecGrid');
        grid.innerHTML = '';
        
        data.recommendations.forEach(rec => {
            const card = document.createElement('div');
            card.className = 'rec-card';
            card.innerHTML = `
                <div class="genre">${rec.genre}</div>
                <h5>${rec.title}</h5>
                <p>${rec.reason}</p>
            `;
            grid.appendChild(card);
        });

        result.classList.remove('hidden');
    } catch (err) {
        console.error('AI Error:', err);
        alert('Failed to get AI recommendations. Check API logs.');
    } finally {
        loading.classList.add('hidden');
    }
}
