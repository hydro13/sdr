/**
 * Unified Dashboard - Main JavaScript (v4.0 - SPA Refactor)
 *
 * Features:
 * - App registry loading
 * - Tab building
 * - App loading (SPA approach - show/hide divs, no iframes)
 * - Routing (deep linking)
 * - PortaPack status monitoring
 * - Dashboard home page with status cards
 * - Activity feed
 * - Theme system (dark/light with localStorage)
 * - WebSocket real-time updates (Phase 5.1)
 */

// Global state
let apps = [];
let currentApp = null;
let activityLog = [];
let currentTheme = 'dark'; // Default theme
let keyboardShortcutsEnabled = true; // Default enabled

// Default settings
const defaultSettings = {
    theme: 'dark',
    defaultApp: 'home',
    updateInterval: 2000,
    keyboardShortcuts: 'enabled',
    mapProvider: 'osm',
    fontSize: 'medium',
    layout: 'hidden',
    customColors: {
        accent: '#007acc',
        keyword: '#569cd6',
        turquoise: '#4ec9b0'
    }
};

// Current settings (loaded from localStorage or defaults)
let settings = { ...defaultSettings };

// DOM elements
const appTabsContainer = document.getElementById('app-tabs');
const appContainer = document.getElementById('app-container');
const loadingSpinner = document.getElementById('loading-spinner');
const currentAppLabel = document.getElementById('current-app');
const portapackStatus = document.getElementById('portapack-status');
const homePage = document.getElementById('home-page');
const statusCardsContainer = document.getElementById('status-cards');
const activityFeed = document.getElementById('activity-feed');

/**
 * Initialize dashboard on page load
 */
async function init() {
    console.log('[Unified Dashboard v3.0] Initializing...');

    // Load settings from localStorage
    loadSettings();

    // Load app registry
    await loadAppRegistry();

    // Build app tabs
    buildAppTabs();

    // Build home page status cards
    buildStatusCards();

    // Load app from URL or show home page
    const appId = getAppIdFromURL();
    if (appId && appId !== settings.defaultApp) {
        loadApp(appId);
    } else if (settings.defaultApp !== 'home') {
        // Load default app from settings
        loadApp(settings.defaultApp);
    } else {
        showHomePage();
    }

    // Setup event handlers
    setupEventHandlers();

    // Start status monitoring
    startStatusMonitoring();

    // Add welcome activity
    addActivity('System initialized', 'system');

    console.log('[Unified Dashboard] Initialized!');
}

/**
 * Load app registry from server
 */
async function loadAppRegistry() {
    try {
        const response = await fetch('/api/v1/apps/registry');
        const data = await response.json();
        apps = data.apps || [];
        apps.sort((a, b) => a.order - b.order);
        console.log(`[Unified Dashboard] Loaded ${apps.length} apps`);
    } catch (error) {
        console.error('[Unified Dashboard] Failed to load app registry:', error);
        apps = [];
    }
}

/**
 * Build app tabs in navbar
 */
function buildAppTabs() {
    appTabsContainer.innerHTML = '';

    apps.forEach(app => {
        const tab = document.createElement('button');
        tab.className = 'app-tab';
        tab.dataset.appId = app.id;
        tab.innerHTML = `${app.icon} <span>${app.name}</span>`;
        tab.title = app.description;

        // Disable non-production apps
        if (app.status !== 'production') {
            tab.classList.add('disabled');
            tab.title = `${app.description} (Coming Soon)`;
        } else {
            tab.onclick = () => loadApp(app.id);
        }

        appTabsContainer.appendChild(tab);
    });

    console.log('[Unified Dashboard] Built app tabs');
}

/**
 * Build status cards on home page
 */
function buildStatusCards() {
    statusCardsContainer.innerHTML = '';

    apps.forEach(app => {
        const card = document.createElement('div');
        card.className = `status-card ${app.status}`;
        card.onclick = () => {
            if (app.status === 'production') {
                loadApp(app.id);
            }
        };

        card.innerHTML = `
            <div class="status-card-header">
                <div class="status-card-icon">${app.icon}</div>
                <div class="status-card-title">
                    <h3>${app.name}</h3>
                    <p>${app.description}</p>
                </div>
            </div>
            <div class="status-card-stats">
                <div class="stat-row">
                    <span class="stat-label">Status:</span>
                    <span class="status-badge ${app.status}">${app.status}</span>
                </div>
                ${app.status === 'production' ? `
                <div class="stat-row">
                    <span class="stat-label">Endpoint:</span>
                    <span class="stat-value">${app.api}</span>
                </div>
                ` : ''}
            </div>
        `;

        statusCardsContainer.appendChild(card);
    });

    console.log('[Unified Dashboard] Built status cards');
}

/**
 * Show home page
 */
function showHomePage() {
    // Clear active tabs
    document.querySelectorAll('.app-tab').forEach(tab => {
        tab.classList.remove('active');
    });

    // Hide all app pages (embedded and iframe)
    document.querySelectorAll('.app-page').forEach(page => {
        page.classList.add('hidden');
    });

    // Show home page
    homePage.style.display = 'block';

    // Update state
    currentApp = null;
    currentAppLabel.textContent = 'Home';

    // Update sidebar if visible
    if (settings.layout && settings.layout !== 'hidden') {
        populateSidebar();
    }

    // Update URL
    history.pushState({}, '', '/dashboard');

    console.log('[Unified Dashboard] Showing home page');
}

/**
 * Load app into container (SPA - show/hide divs)
 */
function loadApp(appId) {
    const app = apps.find(a => a.id === appId);
    if (!app) {
        console.error(`[Unified Dashboard] App not found: ${appId}`);
        return;
    }

    // Don't reload if already active
    if (currentApp === appId) {
        console.log(`[Unified Dashboard] App ${appId} already active`);
        return;
    }

    console.log(`[Unified Dashboard] Loading app: ${appId}`);

    // Hide home page
    if (homePage) {
        homePage.style.display = 'none';
    }

    // Update active tab
    document.querySelectorAll('.app-tab').forEach(tab => {
        tab.classList.toggle('active', tab.dataset.appId === appId);
    });

    // Show loading spinner
    loadingSpinner.style.display = 'flex';

    // SPA approach - hide all app pages
    document.querySelectorAll('.app-page').forEach(page => {
        page.classList.add('hidden');
    });

    // Show requested app page (embedded div or iframe fallback)
    const appPage = document.getElementById(`app-${appId}`);
    if (appPage) {
        appPage.classList.remove('hidden');
        loadingSpinner.style.display = 'none';
        addActivity(`Loaded ${app.name}`, 'app');
        console.log(`[Unified Dashboard] App ${appId} loaded (SPA)`);
    } else if (app.html) {
        // Fallback: load standalone dashboard in iframe
        let iframePage = document.getElementById(`app-iframe-${appId}`);
        if (!iframePage) {
            iframePage = document.createElement('div');
            iframePage.id = `app-iframe-${appId}`;
            iframePage.className = 'app-page';
            iframePage.style.cssText = 'width:100%;height:100%;padding:0;margin:0;';
            const iframe = document.createElement('iframe');
            iframe.src = `/static/${app.html}`;
            iframe.style.cssText = 'width:100%;height:100%;border:none;';
            iframe.onload = () => { loadingSpinner.style.display = 'none'; };
            iframePage.appendChild(iframe);
            document.getElementById('app-container').appendChild(iframePage);
        } else {
            iframePage.classList.remove('hidden');
            loadingSpinner.style.display = 'none';
        }
        addActivity(`Loaded ${app.name}`, 'app');
        console.log(`[Unified Dashboard] App ${appId} loaded (iframe: ${app.html})`);
    } else {
        // No embedded page and no standalone HTML
        console.error(`[Unified Dashboard] App page not found: app-${appId}`);
        loadingSpinner.style.display = 'none';
        homePage.style.display = 'block';
        homePage.innerHTML = `
            <div class="home-header">
                <h1>App Not Available</h1>
                <p>${app.name} does not have a dashboard yet.</p>
                <p style="margin-top: 10px;"><a href="/dashboard" onclick="location.reload(); return false;">Return to Home</a></p>
            </div>
        `;
        addActivity(`${app.name} not available yet`, 'info');
    }

    // Update state
    currentApp = appId;
    currentAppLabel.textContent = app.name;

    // Update sidebar if visible
    if (settings.layout && settings.layout !== 'hidden') {
        populateSidebar();
    }

    // Update URL (deep linking)
    const newURL = `/dashboard/${appId}`;
    history.pushState({ appId }, '', newURL);

    console.log(`[Unified Dashboard] App ${appId} active`);
}

/**
 * Get app ID from current URL
 */
function getAppIdFromURL() {
    const path = window.location.pathname;
    const match = path.match(/\/dashboard\/([^\/]+)/);
    return match ? match[1] : null;
}

/**
 * Setup event handlers
 */
function setupEventHandlers() {
    // Browser back/forward
    window.onpopstate = (event) => {
        if (event.state && event.state.appId) {
            currentApp = null; // Force reload
            loadApp(event.state.appId);
        } else {
            // No app ID = home page
            showHomePage();
        }
    };

    // Theme toggle
    document.getElementById('theme-toggle').onclick = toggleTheme;

    // Settings button
    document.getElementById('settings-button').onclick = openSettings;

    // Settings modal event handlers
    document.getElementById('settings-close').onclick = closeSettings;
    document.getElementById('settings-cancel').onclick = closeSettings;
    document.getElementById('settings-save').onclick = saveSettings;

    // Sidebar close button
    const sidebarCloseBtn = document.getElementById('sidebar-close');
    if (sidebarCloseBtn) {
        sidebarCloseBtn.onclick = () => {
            settings.layout = 'hidden';
            applyLayout('hidden');
            saveSettingsToStorage();
            addActivity('Sidebar hidden', 'system');
        };
    }

    // Reset all colors button
    document.getElementById('settings-reset-all').onclick = resetCustomColors;

    // Individual color reset buttons
    document.querySelectorAll('.btn-reset-color').forEach(btn => {
        btn.onclick = (e) => {
            e.preventDefault();
            const targetId = btn.dataset.target;
            const input = document.getElementById(targetId);

            // Reset to default value
            const defaultColors = defaultSettings.customColors;
            if (targetId === 'color-accent') input.value = defaultColors.accent;
            if (targetId === 'color-keyword') input.value = defaultColors.keyword;
            if (targetId === 'color-turquoise') input.value = defaultColors.turquoise;

            // Show visual feedback
            btn.style.transform = 'rotate(360deg)';
            setTimeout(() => btn.style.transform = '', 300);
        };
    });

    // Close modal on background click
    document.getElementById('settings-modal').onclick = (e) => {
        if (e.target.id === 'settings-modal') {
            closeSettings();
        }
    };

    // Logo click = home page
    document.querySelector('.logo').onclick = () => {
        showHomePage();
    };
    document.querySelector('.logo').style.cursor = 'pointer';

    // Keyboard shortcuts
    document.addEventListener('keydown', (e) => {
        // Check if keyboard shortcuts are enabled
        if (settings.keyboardShortcuts !== 'enabled') return;

        // Ctrl+1 through Ctrl+9 for apps
        if (e.ctrlKey && e.key >= '1' && e.key <= '9') {
            const index = parseInt(e.key) - 1;
            const app = apps[index];
            if (app && app.status === 'production') {
                e.preventDefault();
                loadApp(app.id);
            }
        }
        // Ctrl+H for home
        if (e.ctrlKey && e.key === 'h') {
            e.preventDefault();
            showHomePage();
        }
    });

    console.log('[Unified Dashboard] Event handlers setup');
}

/**
 * Settings System
 */
function loadSettings() {
    // Load settings from localStorage or use defaults
    const saved = localStorage.getItem('sdr-dashboard-settings');
    if (saved) {
        try {
            settings = { ...defaultSettings, ...JSON.parse(saved) };
        } catch (e) {
            console.error('[Settings] Failed to parse settings:', e);
            settings = { ...defaultSettings };
        }
    }

    // Apply settings
    currentTheme = settings.theme;
    applyTheme(currentTheme);
    applyFontSize(settings.fontSize);
    applyLayout(settings.layout);
    applyCustomColors(settings.customColors);
    keyboardShortcutsEnabled = (settings.keyboardShortcuts === 'enabled');

    console.log('[Settings] Loaded settings:', settings);
}

function saveSettingsToStorage() {
    localStorage.setItem('sdr-dashboard-settings', JSON.stringify(settings));
    console.log('[Settings] Saved settings to localStorage');
}

/**
 * Theme System
 */
function toggleTheme() {
    // Cycle through themes: dark → light → high-contrast → dark
    if (currentTheme === 'dark') {
        currentTheme = 'light';
    } else if (currentTheme === 'light') {
        currentTheme = 'high-contrast';
    } else {
        currentTheme = 'dark';
    }

    settings.theme = currentTheme;
    applyTheme(currentTheme);
    saveSettingsToStorage();
    addActivity(`Theme changed to ${currentTheme}`, 'system');
    console.log(`[Unified Dashboard] Theme switched to ${currentTheme}`);
}

function applyTheme(theme) {
    // Remove all theme classes first
    document.body.classList.remove('light-theme', 'high-contrast-theme');

    // Apply the selected theme
    if (theme === 'light') {
        document.body.classList.add('light-theme');
    } else if (theme === 'high-contrast') {
        document.body.classList.add('high-contrast-theme');
    }
    // Default (dark) theme needs no class
}

/**
 * Font Size System
 */
function applyFontSize(size) {
    // Remove all font size classes first
    document.body.classList.remove('font-small', 'font-medium', 'font-large', 'font-xlarge');

    // Apply the selected font size
    if (size && size !== 'medium') { // medium is default, no class needed
        document.body.classList.add(`font-${size}`);
    }
}

/**
 * Layout System
 */
function applyLayout(layout) {
    // Remove all layout classes first
    document.body.classList.remove('layout-sidebar-hidden', 'layout-sidebar-left', 'layout-sidebar-right');

    // Apply the selected layout
    const layoutClass = `layout-sidebar-${layout || 'hidden'}`;
    document.body.classList.add(layoutClass);

    // Populate sidebar if visible
    if (layout && layout !== 'hidden') {
        populateSidebar();
    }
}

function populateSidebar() {
    const sidebarApps = document.getElementById('sidebar-apps');
    if (!sidebarApps || apps.length === 0) return;

    // Clear existing
    sidebarApps.innerHTML = '';

    // Add apps (only production apps)
    apps.filter(app => app.status === 'production').forEach(app => {
        const item = document.createElement('div');
        item.className = 'sidebar-app-item';
        if (currentApp && currentApp.id === app.id) {
            item.classList.add('active');
        }
        item.innerHTML = `<span>${app.icon}</span><span>${app.name}</span>`;
        item.onclick = () => loadApp(app.id);
        sidebarApps.appendChild(item);
    });

    // Update sidebar activity from recent activity feed
    const sidebarActivity = document.getElementById('sidebar-activity');
    if (sidebarActivity && activityLog.length > 0) {
        sidebarActivity.innerHTML = '';
        activityLog.slice(-5).reverse().forEach(activity => {
            const item = document.createElement('div');
            item.className = 'sidebar-activity-item';
            item.textContent = activity.message;
            sidebarActivity.appendChild(item);
        });
    }
}

/**
 * Custom Colors System
 */
function applyCustomColors(colors) {
    if (!colors) return;

    // Apply custom colors to CSS variables
    const root = document.documentElement;

    if (colors.accent) {
        root.style.setProperty('--accent-blue', colors.accent);
        root.style.setProperty('--accent-blue-hover', adjustColorBrightness(colors.accent, 20));
        root.style.setProperty('--border-color', colors.accent);
    }

    if (colors.keyword) {
        root.style.setProperty('--keyword-blue', colors.keyword);
    }

    if (colors.turquoise) {
        root.style.setProperty('--turquoise', colors.turquoise);
        root.style.setProperty('--green', colors.turquoise);
    }
}

function adjustColorBrightness(color, percent) {
    // Convert hex to RGB
    const num = parseInt(color.replace('#', ''), 16);
    const r = Math.min(255, Math.max(0, (num >> 16) + percent));
    const g = Math.min(255, Math.max(0, ((num >> 8) & 0x00FF) + percent));
    const b = Math.min(255, Math.max(0, (num & 0x0000FF) + percent));
    return `#${((1 << 24) + (r << 16) + (g << 8) + b).toString(16).slice(1)}`;
}

function resetCustomColors() {
    settings.customColors = { ...defaultSettings.customColors };
    applyCustomColors(settings.customColors);

    // Update color inputs
    document.getElementById('color-accent').value = settings.customColors.accent;
    document.getElementById('color-keyword').value = settings.customColors.keyword;
    document.getElementById('color-turquoise').value = settings.customColors.turquoise;

    addActivity('Custom colors reset to defaults', 'system');
}

/**
 * Settings Modal
 */
function openSettings() {
    const modal = document.getElementById('settings-modal');
    const defaultAppSelect = document.getElementById('setting-default-app');

    // Populate default app dropdown
    defaultAppSelect.innerHTML = '<option value="home">Home (Dashboard)</option>';
    apps.forEach(app => {
        if (app.status === 'production') {
            const option = document.createElement('option');
            option.value = app.id;
            option.textContent = `${app.icon} ${app.name}`;
            defaultAppSelect.appendChild(option);
        }
    });

    // Load current settings into form
    document.getElementById('setting-theme').value = settings.theme;
    document.getElementById('setting-default-app').value = settings.defaultApp;
    document.getElementById('setting-update-interval').value = settings.updateInterval;
    document.getElementById('setting-keyboard-shortcuts').value = settings.keyboardShortcuts;
    document.getElementById('setting-font-size').value = settings.fontSize;
    document.getElementById('setting-layout').value = settings.layout;
    document.getElementById('setting-map-provider').value = settings.mapProvider;

    // Load custom colors
    if (settings.customColors) {
        document.getElementById('color-accent').value = settings.customColors.accent;
        document.getElementById('color-keyword').value = settings.customColors.keyword;
        document.getElementById('color-turquoise').value = settings.customColors.turquoise;
    }

    // Load Gateway settings from API
    loadGatewaySettings();

    // Show modal
    modal.style.display = 'flex';
    addActivity('Opened settings panel', 'system');
}

function closeSettings() {
    const modal = document.getElementById('settings-modal');
    modal.style.display = 'none';
}

async function saveSettings() {
    // Read values from form
    const newSettings = {
        theme: document.getElementById('setting-theme').value,
        defaultApp: document.getElementById('setting-default-app').value,
        updateInterval: parseInt(document.getElementById('setting-update-interval').value),
        keyboardShortcuts: document.getElementById('setting-keyboard-shortcuts').value,
        fontSize: document.getElementById('setting-font-size').value,
        layout: document.getElementById('setting-layout').value,
        mapProvider: document.getElementById('setting-map-provider').value,
        customColors: {
            accent: document.getElementById('color-accent').value,
            keyword: document.getElementById('color-keyword').value,
            turquoise: document.getElementById('color-turquoise').value
        }
    };

    // Check if theme changed
    const themeChanged = (newSettings.theme !== settings.theme);

    // Check if font size changed
    const fontSizeChanged = (newSettings.fontSize !== settings.fontSize);

    // Check if layout changed
    const layoutChanged = (newSettings.layout !== settings.layout);

    // Check if colors changed
    const colorsChanged = JSON.stringify(newSettings.customColors) !== JSON.stringify(settings.customColors);

    // Check if update interval changed
    const intervalChanged = (newSettings.updateInterval !== settings.updateInterval);

    // Update settings
    settings = newSettings;

    // Apply theme if changed
    if (themeChanged) {
        currentTheme = settings.theme;
        applyTheme(currentTheme);
        addActivity(`Theme changed to ${currentTheme}`, 'system');
    }

    // Apply font size if changed
    if (fontSizeChanged) {
        applyFontSize(settings.fontSize);
        addActivity(`Font size changed to ${settings.fontSize}`, 'system');
    }

    // Apply layout if changed
    if (layoutChanged) {
        applyLayout(settings.layout);
        const layoutName = settings.layout === 'hidden' ? 'hidden' : `sidebar ${settings.layout}`;
        addActivity(`Layout changed to ${layoutName}`, 'system');
    }

    // Apply custom colors if changed
    if (colorsChanged) {
        applyCustomColors(settings.customColors);
        addActivity('Custom colors applied', 'system');
    }

    // Apply update interval if changed (call server API)
    if (intervalChanged) {
        try {
            const response = await fetch('/api/settings/update-interval', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ interval_ms: settings.updateInterval })
            });
            const result = await response.json();
            if (result.status === 'ok') {
                addActivity(`Update interval changed to ${settings.updateInterval}ms`, 'system');
                console.log('[Settings] Update interval applied:', result);
            } else {
                console.error('[Settings] Failed to set update interval:', result);
                addActivity('Failed to update interval', 'error');
            }
        } catch (error) {
            console.error('[Settings] Error setting update interval:', error);
            addActivity('Error updating interval', 'error');
        }
    }

    // Save Gateway settings to API
    await saveGatewaySettings();

    // Update keyboard shortcuts state
    keyboardShortcutsEnabled = (settings.keyboardShortcuts === 'enabled');

    // Save to localStorage
    saveSettingsToStorage();

    // Close modal
    closeSettings();

    // Show confirmation
    addActivity('Settings saved successfully', 'system');
    console.log('[Settings] Settings updated:', settings);
}

/**
 * Gateway Settings Functions
 */
async function loadGatewaySettings() {
    try {
        // Fetch current gateway configuration
        const response = await fetch('/api/v1/gateway/config');
        const result = await response.json();

        if (result.status === 'ok' && result.config) {
            const config = result.config;

            // Load values into form
            document.getElementById('setting-gateway-sample-rate').value = config.hackrf_sample_rate || 20000000;
            document.getElementById('setting-gateway-timeslice').value = config.time_slice_seconds || 1.0;

            // Load enabled apps checkboxes
            const enabledApps = config.enabled_apps || [];
            const checkboxes = document.querySelectorAll('#gateway-apps-checkboxes input[type="checkbox"]');
            checkboxes.forEach(checkbox => {
                checkbox.checked = enabledApps.includes(checkbox.value);
            });

            console.log('[Gateway Settings] Loaded from API:', config);
        }
    } catch (error) {
        console.error('[Gateway Settings] Error loading settings:', error);
    }
}

async function saveGatewaySettings() {
    try {
        // Read gateway settings from form
        const sampleRate = parseInt(document.getElementById('setting-gateway-sample-rate').value);
        const timeSlice = parseFloat(document.getElementById('setting-gateway-timeslice').value);

        // Read enabled apps from checkboxes
        const enabledApps = [];
        const checkboxes = document.querySelectorAll('#gateway-apps-checkboxes input[type="checkbox"]:checked');
        checkboxes.forEach(checkbox => {
            enabledApps.push(checkbox.value);
        });

        // Save configuration to API
        const configResponse = await fetch('/api/v1/gateway/config', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                hackrf_sample_rate: sampleRate,
                time_slice_seconds: timeSlice
            })
        });
        const configResult = await configResponse.json();

        if (configResult.status === 'ok') {
            console.log('[Gateway Settings] Configuration saved:', configResult);
            if (configResult.restart_required) {
                addActivity('Gateway config saved (restart required)', 'system');
            }
        } else {
            console.error('[Gateway Settings] Failed to save config:', configResult);
        }

        // Save enabled apps to API
        const appsResponse = await fetch('/api/v1/gateway/apps', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ enabled_apps: enabledApps })
        });
        const appsResult = await appsResponse.json();

        if (appsResult.status === 'ok') {
            console.log('[Gateway Settings] Apps saved:', appsResult);
            addActivity(`Gateway apps: ${enabledApps.length} enabled`, 'system');
        } else {
            console.error('[Gateway Settings] Failed to save apps:', appsResult);
        }

    } catch (error) {
        console.error('[Gateway Settings] Error saving settings:', error);
        addActivity('Error saving gateway settings', 'error');
    }
}

/**
 * Activity Feed
 */
function addActivity(message, type = 'info') {
    const now = new Date();
    const timeStr = now.toLocaleTimeString();

    const activity = {
        time: timeStr,
        message: message,
        type: type,
        timestamp: now
    };

    activityLog.unshift(activity); // Add to beginning
    if (activityLog.length > 50) {
        activityLog.pop(); // Keep only last 50
    }

    // Update UI
    updateActivityFeed();
}

function updateActivityFeed() {
    if (!activityFeed) return;

    // Keep only recent items (max 10 displayed)
    const recentActivities = activityLog.slice(0, 10);

    activityFeed.innerHTML = recentActivities.map((activity, index) => {
        const icons = {
            system: '⚙️',
            app: '📱',
            error: '⚠️',
            info: 'ℹ️'
        };
        const icon = icons[activity.type] || icons.info;

        return `
            <div class="activity-item ${index === 0 ? 'new' : ''}">
                <span class="activity-icon">${icon}</span>
                <span class="activity-time">${activity.time}</span>
                <span class="activity-message">${activity.message}</span>
            </div>
        `;
    }).join('');
}

/**
 * Monitor PortaPack status
 */
async function startStatusMonitoring() {
    async function checkStatus() {
        try {
            const response = await fetch('/api/status');
            const status = await response.json();

            const dot = portapackStatus.querySelector('.status-dot');
            const text = portapackStatus.querySelector('.status-text');

            if (status.connected) {
                dot.className = 'status-dot connected';
                text.textContent = 'Connected';
            } else {
                dot.className = 'status-dot disconnected';
                text.textContent = 'Disconnected';
            }

            // Update home page if visible
            if (currentApp === null && statusCardsContainer) {
                updateHomePageStats(status);
            }
        } catch (error) {
            console.error('[Unified Dashboard] Status check failed:', error);
        }
    }

    // Check immediately
    await checkStatus();

    // Check every 5 seconds
    setInterval(checkStatus, 5000);

    console.log('[Unified Dashboard] Status monitoring started');
}

/**
 * Update home page stats
 */
function updateHomePageStats(status) {
    // Find ADS-B card and update its stats
    const adsbCard = document.querySelector('.status-card.production');
    if (adsbCard && status.aircraft_count !== undefined) {
        const statsDiv = adsbCard.querySelector('.status-card-stats');
        const existingRow = statsDiv.querySelector('.aircraft-count-row');

        if (existingRow) {
            existingRow.querySelector('.stat-value').textContent = status.aircraft_count;
        } else {
            const row = document.createElement('div');
            row.className = 'stat-row aircraft-count-row';
            row.innerHTML = `
                <span class="stat-label">Aircraft tracked:</span>
                <span class="stat-value">${status.aircraft_count}</span>
            `;
            statsDiv.appendChild(row);
        }
    }
}

// ========================================================================
// SDR GATEWAY CONTROL (Phase 5C)
// ========================================================================

// Gateway WebSocket connection (Phase 5.1)
let gatewayWs = null;
let gatewayReconnectInterval = null;
let gatewayIntentionalClose = false;
let lastLogCount = 0; // Track number of logs to detect new entries

/**
 * Connect to Gateway WebSocket (Phase 5.1)
 */
function connectGatewayWebSocket() {
    const wsUrl = 'ws://localhost:5051/ws/gateway';

    try {
        // Close existing connection if any
        if (gatewayWs && gatewayWs.readyState !== WebSocket.CLOSED) {
            console.log('[GATEWAY] Closing existing WebSocket before reconnecting...');
            gatewayIntentionalClose = true;
            gatewayWs.close();
        }

        gatewayIntentionalClose = false;
        gatewayWs = new WebSocket(wsUrl);

        gatewayWs.onopen = () => {
            console.log('[GATEWAY] WebSocket connected - real-time updates active');
            if (gatewayReconnectInterval) {
                clearInterval(gatewayReconnectInterval);
                gatewayReconnectInterval = null;
            }
        };

        gatewayWs.onmessage = (event) => {
            try {
                const data = JSON.parse(event.data);
                console.log('[GATEWAY WS] Received message:', data.type, 'has logs?', !!data.logs);

                // Handle update messages from server
                if (data.type === 'update') {
                    if (data.status) updateGatewayStatusFromWebSocket(data.status);
                    if (data.clients) updateGatewayClientsFromWebSocket(data.clients);
                    if (data.logs) {
                        console.log('[GATEWAY WS] Calling updateGatewayLogsFromWebSocket with:', data.logs);
                        updateGatewayLogsFromWebSocket(data.logs);
                    } else {
                        console.log('[GATEWAY WS] No logs in message');
                    }
                }
            } catch (error) {
                console.error('[GATEWAY] Failed to parse WebSocket message:', error);
            }
        };

        gatewayWs.onclose = (event) => {
            console.log(`[GATEWAY] WebSocket disconnected - Code: ${event.code}, Reason: "${event.reason}", Clean: ${event.wasClean}`);

            // Don't reconnect if this was an intentional close for reconnecting
            if (!gatewayIntentionalClose && !gatewayReconnectInterval) {
                console.log('[GATEWAY] Setting up reconnect interval...');
                gatewayReconnectInterval = setInterval(connectGatewayWebSocket, 2000);
            } else if (gatewayIntentionalClose) {
                console.log('[GATEWAY] Intentional close, not reconnecting');
            }
        };

        gatewayWs.onerror = (error) => {
            console.error('[GATEWAY] WebSocket error:', error);
        };
    } catch (error) {
        console.error('[GATEWAY] Failed to create WebSocket connection:', error);
    }
}

/**
 * Initialize SDR Gateway Control
 */
function initGatewayControl() {
    console.log('[GATEWAY] Initializing gateway control...');

    // Get UI elements
    const startBtn = document.getElementById('gateway-start-btn');
    const stopBtn = document.getElementById('gateway-stop-btn');

    // Attach event listeners
    if (startBtn) {
        startBtn.addEventListener('click', startGateway);
    }

    if (stopBtn) {
        stopBtn.addEventListener('click', stopGateway);
    }

    // Connect WebSocket for real-time updates (Phase 5.1)
    connectGatewayWebSocket();

    console.log('[GATEWAY] Gateway control initialized');
}

/**
 * Update gateway status from API
 */
async function updateGatewayStatus() {
    try {
        const response = await fetch('/api/v1/gateway/status');
        const data = await response.json();

        if (data.status === 'ok') {
            const gateway = data.gateway;

            // Update status indicator
            const statusDot = document.getElementById('gateway-status-dot');
            const statusText = document.getElementById('gateway-status-text');
            const uptimeDiv = document.getElementById('gateway-uptime');
            const uptimeValue = document.getElementById('gateway-uptime-value');

            if (gateway.running) {
                statusDot.className = 'status-dot connected';
                statusText.textContent = 'Running';

                // Show uptime
                uptimeDiv.style.display = 'block';
                const uptimeStr = formatUptime(gateway.uptime_seconds);
                uptimeValue.textContent = uptimeStr;
            } else {
                statusDot.className = 'status-dot disconnected';
                statusText.textContent = 'Stopped';
                uptimeDiv.style.display = 'none';
            }

            // Update button states
            const startBtn = document.getElementById('gateway-start-btn');
            const stopBtn = document.getElementById('gateway-stop-btn');

            if (gateway.running) {
                startBtn.disabled = true;
                stopBtn.disabled = false;
            } else {
                startBtn.disabled = false;
                stopBtn.disabled = true;
            }

            // Update mini stats
            document.getElementById('gateway-client-count').textContent = gateway.client_count;
            document.getElementById('gateway-hackrf-status').textContent = gateway.hackrf_connected ? '✓ Connected' : '✗ Disconnected';
            document.getElementById('gateway-port').textContent = gateway.port;

            // Update app permissions
            await updateGatewayApps();
        }
    } catch (error) {
        console.error('[GATEWAY] Failed to fetch status:', error);
    }
}

/**
 * Update gateway apps list
 */
async function updateGatewayApps() {
    try {
        const response = await fetch('/api/v1/gateway/apps');
        const data = await response.json();

        if (data.status === 'ok') {
            const appsList = document.getElementById('gateway-apps-list');
            appsList.innerHTML = '';

            const enabledApps = data.enabled_apps;

            // Render app toggles
            for (const appId of enabledApps) {
                const appItem = document.createElement('div');
                appItem.className = 'gateway-app-item';
                appItem.innerHTML = `
                    <span class="gateway-app-name">${appId}</span>
                    <div class="gateway-app-toggle">
                        <div class="gateway-app-toggle-switch enabled" data-app-id="${appId}"></div>
                    </div>
                `;

                // Attach toggle click handler
                const toggle = appItem.querySelector('.gateway-app-toggle-switch');
                toggle.addEventListener('click', () => toggleAppPermission(appId, true));

                appsList.appendChild(appItem);
            }
        }
    } catch (error) {
        console.error('[GATEWAY] Failed to fetch apps:', error);
    }
}

/**
 * Update gateway status from WebSocket data (Phase 5.1)
 */
function updateGatewayStatusFromWebSocket(statusData) {
    if (statusData.status === 'ok') {
        const gateway = statusData.gateway;

        // Update BOTH dashboard AND sidebar (avoid ID conflicts by using containers)
        const dashboardContainer = document.querySelector('#app-gateway');
        const sidebarContainer = document.querySelector('#sidebar');

        // === UPDATE DASHBOARD ===
        if (dashboardContainer) {
            const statusDot = dashboardContainer.querySelector('.status-dot');
            const statusText = dashboardContainer.querySelector('.status-text');
            const uptimeDiv = dashboardContainer.querySelector('#gateway-uptime');
            const sampleRateDiv = dashboardContainer.querySelector('#gateway-sample-rate');

            if (gateway.running) {
                if (statusDot) statusDot.className = 'status-dot connected';
                if (statusText) statusText.textContent = 'Running';
                if (uptimeDiv) uptimeDiv.textContent = formatUptime(gateway.uptime_seconds);
            } else {
                if (statusDot) statusDot.className = 'status-dot disconnected';
                if (statusText) statusText.textContent = 'Stopped';
                if (uptimeDiv) uptimeDiv.textContent = '--';
            }

            const clientCountDiv = dashboardContainer.querySelector('#gateway-client-count');
            const hackrfStatusDiv = dashboardContainer.querySelector('#gateway-hackrf-status');
            const portDiv = dashboardContainer.querySelector('#gateway-port');

            if (clientCountDiv) clientCountDiv.textContent = gateway.client_count;
            if (hackrfStatusDiv) hackrfStatusDiv.textContent = gateway.hackrf_connected ? '✓ Connected' : '✗ Disconnected';
            if (portDiv) portDiv.textContent = gateway.port;
            if (sampleRateDiv) sampleRateDiv.textContent = (gateway.sample_rate / 1000000).toFixed(1) + ' MHz';
        }

        // === UPDATE SIDEBAR (Quick Access) ===
        if (sidebarContainer) {
            const sidebarStatusDot = sidebarContainer.querySelector('#gateway-status-dot');
            const sidebarStatusText = sidebarContainer.querySelector('#gateway-status-text');
            const sidebarUptimeDiv = sidebarContainer.querySelector('#gateway-uptime');
            const sidebarUptimeValue = sidebarContainer.querySelector('#gateway-uptime-value');

            if (gateway.running) {
                if (sidebarStatusDot) sidebarStatusDot.className = 'status-dot connected';
                if (sidebarStatusText) sidebarStatusText.textContent = 'Running';
                if (sidebarUptimeDiv) sidebarUptimeDiv.style.display = 'block';
                if (sidebarUptimeValue) sidebarUptimeValue.textContent = formatUptime(gateway.uptime_seconds);
            } else {
                if (sidebarStatusDot) sidebarStatusDot.className = 'status-dot disconnected';
                if (sidebarStatusText) sidebarStatusText.textContent = 'Stopped';
                if (sidebarUptimeDiv) sidebarUptimeDiv.style.display = 'none';
            }

            const sidebarClientCount = sidebarContainer.querySelector('#gateway-client-count');
            const sidebarHackrfStatus = sidebarContainer.querySelector('#gateway-hackrf-status');
            const sidebarPort = sidebarContainer.querySelector('#gateway-port');

            if (sidebarClientCount) sidebarClientCount.textContent = gateway.client_count;
            if (sidebarHackrfStatus) sidebarHackrfStatus.textContent = gateway.hackrf_connected ? '✓ Connected' : '✗ Disconnected';
            if (sidebarPort) sidebarPort.textContent = gateway.port;

            // Update start/stop buttons
            const startBtn = sidebarContainer.querySelector('#gateway-start-btn');
            const stopBtn = sidebarContainer.querySelector('#gateway-stop-btn');
            if (startBtn && stopBtn) {
                if (gateway.running) {
                    startBtn.disabled = true;
                    stopBtn.disabled = false;
                } else {
                    startBtn.disabled = false;
                    stopBtn.disabled = true;
                }
            }
        }
    }
}

/**
 * Update gateway clients from WebSocket data (Phase 5.1)
 */
function updateGatewayClientsFromWebSocket(clientsData) {
    // Currently no client UI in unified dashboard sidebar
    // This is a placeholder for future client list display
}

/**
 * Update gateway logs from WebSocket data (Phase 5.1)
 */
function updateGatewayLogsFromWebSocket(logsData) {
    if (logsData.status === 'ok' && logsData.logs !== undefined) {
        const logContainer = document.querySelector('#app-gateway #log-container');
        if (!logContainer) return;

        const newLogCount = logsData.logs.length;
        console.log(`[GATEWAY LOGS] Received ${newLogCount} logs, lastLogCount=${lastLogCount}`);

        // Only update if there are new logs (count changed)
        if (newLogCount === lastLogCount) {
            return; // No new logs, skip update
        }

        // Calculate how many new logs we have
        const numNewLogs = newLogCount - lastLogCount;

        // If this is the first load or we have fewer logs than before (reset), clear and reload all
        if (lastLogCount === 0 || numNewLogs < 0) {
            logContainer.innerHTML = '';
            lastLogCount = 0;
        }

        // If no logs exist, show placeholder
        if (newLogCount === 0) {
            logContainer.innerHTML = '<div class="log-entry"><span class="log-message" style="color: #666; font-style: italic;">No gateway events yet - waiting for client activity...</span></div>';
            lastLogCount = 0;
            return;
        }

        // Add only the NEW log entries
        const newLogs = logsData.logs.slice(lastLogCount);
        console.log(`[GATEWAY LOGS] Adding ${newLogs.length} new log entries`);
        newLogs.forEach(log => {
            const logEntry = document.createElement('div');
            logEntry.className = 'log-entry';

            // Format timestamp
            const timestamp = new Date(log.timestamp);
            const timeStr = timestamp.toLocaleTimeString('nl-NL', { hour: '2-digit', minute: '2-digit', second: '2-digit' });

            // Format action (remove sdr_gateway_ prefix)
            const action = log.action.replace('sdr_gateway_', '');

            // Build log message based on action type
            let message = '';
            let logClass = 'log-info';

            switch (log.action) {
                case 'sdr_gateway_client_connected':
                    message = `Client ${log.details.client_id} connected (${log.details.app_id})`;
                    logClass = 'log-success';
                    break;
                case 'sdr_gateway_client_disconnected':
                    message = `Client ${log.details.client_id} disconnected`;
                    logClass = 'log-warning';
                    break;
                case 'sdr_gateway_frequency_tuned':
                    const freqMHz = (log.details.frequency / 1000000).toFixed(3);
                    message = `Tuned to ${freqMHz} MHz (${log.details.client_id})`;
                    logClass = 'log-info';
                    break;
                case 'sdr_gateway_wideband_grouped':
                    const centerMHz = (log.details.center_frequency / 1000000).toFixed(3);
                    const bwMHz = (log.details.bandwidth / 1000000).toFixed(1);
                    message = `Wideband: ${centerMHz} MHz ±${bwMHz} MHz (${log.details.client_ids.length} clients)`;
                    logClass = 'log-success';
                    break;
                default:
                    message = `${action}: ${JSON.stringify(log.details)}`;
                    logClass = 'log-info';
            }

            logEntry.innerHTML = `
                <span class="log-time">${timeStr}</span>
                <span class="log-message ${logClass}">${message}</span>
            `;

            logContainer.appendChild(logEntry);
        });

        // Update tracking variable
        lastLogCount = newLogCount;

        // Auto-scroll to bottom only if we added new logs
        if (numNewLogs > 0) {
            logContainer.scrollTop = logContainer.scrollHeight;
        }
    }
}

/**
 * Start gateway service
 */
async function startGateway() {
    console.log('[GATEWAY] Starting gateway...');

    const startBtn = document.getElementById('gateway-start-btn');
    startBtn.disabled = true;
    startBtn.textContent = '⏳ Starting...';

    try {
        const response = await fetch('/api/v1/gateway/start', { method: 'POST' });
        const data = await response.json();

        if (data.status === 'ok' || data.status === 'already_running') {
            console.log('[GATEWAY] Gateway started:', data);
            addActivityItem('SDR Gateway started');

            // Force status update
            setTimeout(updateGatewayStatus, 500);
        } else {
            console.error('[GATEWAY] Start failed:', data);
            alert(`Failed to start gateway: ${data.message || 'Unknown error'}`);
        }
    } catch (error) {
        console.error('[GATEWAY] Start error:', error);
        alert(`Failed to start gateway: ${error.message}`);
    } finally {
        startBtn.textContent = '▶️ Start';
        setTimeout(updateGatewayStatus, 100);
    }
}

/**
 * Stop gateway service
 */
async function stopGateway() {
    console.log('[GATEWAY] Stopping gateway...');

    const stopBtn = document.getElementById('gateway-stop-btn');
    stopBtn.disabled = true;
    stopBtn.textContent = '⏳ Stopping...';

    try {
        const response = await fetch('/api/v1/gateway/stop', { method: 'POST' });
        const data = await response.json();

        if (data.status === 'ok' || data.status === 'not_running') {
            console.log('[GATEWAY] Gateway stopped:', data);
            addActivityItem('SDR Gateway stopped');

            // Force status update
            setTimeout(updateGatewayStatus, 500);
        } else {
            console.error('[GATEWAY] Stop failed:', data);
            alert(`Failed to stop gateway: ${data.message || 'Unknown error'}`);
        }
    } catch (error) {
        console.error('[GATEWAY] Stop error:', error);
        alert(`Failed to stop gateway: ${error.message}`);
    } finally {
        stopBtn.textContent = '⏹️ Stop';
        setTimeout(updateGatewayStatus, 100);
    }
}

/**
 * Toggle app permission
 */
async function toggleAppPermission(appId, currentlyEnabled) {
    console.log(`[GATEWAY] Toggling ${appId}: ${currentlyEnabled} -> ${!currentlyEnabled}`);

    // TODO: Implement enable/disable individual app
    // For now, just log (Phase 5C basic implementation)
    alert(`App permission toggle feature coming soon!\nApp: ${appId}\nCurrent: ${currentlyEnabled ? 'Enabled' : 'Disabled'}`);
}

/**
 * Format uptime seconds to human-readable string
 */
function formatUptime(seconds) {
    if (!seconds || seconds < 0) return '0s';

    const hours = Math.floor(seconds / 3600);
    const minutes = Math.floor((seconds % 3600) / 60);
    const secs = Math.floor(seconds % 60);

    if (hours > 0) {
        return `${hours}h ${minutes}m`;
    } else if (minutes > 0) {
        return `${minutes}m ${secs}s`;
    } else {
        return `${secs}s`;
    }
}

/**
 * Add activity item to sidebar
 */
function addActivityItem(message) {
    const activityFeed = document.getElementById('sidebar-activity');
    if (!activityFeed) return;

    const item = document.createElement('div');
    item.className = 'sidebar-activity-item';

    const now = new Date();
    const timeStr = now.toLocaleTimeString();

    item.innerHTML = `
        <div style="font-size: 0.9em; color: var(--text-secondary);">${timeStr}</div>
        <div>${message}</div>
    `;

    activityFeed.insertBefore(item, activityFeed.firstChild);

    // Keep only last 10 items
    while (activityFeed.children.length > 10) {
        activityFeed.removeChild(activityFeed.lastChild);
    }
}

// ========================================================================
// END SDR GATEWAY CONTROL
// ========================================================================

// ========================================================================
// LOOKING GLASS (SPECTRUM ANALYZER) - Phase 5.1
// ========================================================================

let lookingGlassWS = null;
let lookingGlassConnected = false;
let lookingGlassPaused = false;
let lookingGlassActive = false;

// Waterfall visualization state
let waterfallCanvas = null;
let waterfallCtx = null;
let waterfallHistory = []; // Array of FFT data (rolling buffer)
let maxWaterfallLines = 512; // Canvas height
let currentFrequency = 100e6; // 100 MHz default
let currentSampleRate = 20e6; // 20 MSPS - HackRF maximum reliable rate
let currentFFTSize = 4096;
let currentFPS = 2;  // Default 2 FPS, user can adjust 1-30
let currentPalette = 'default';
let lastRenderedIndex = -1; // Track which lines we've already rendered
let renderLoopIntervalId = null; // Interval ID for rendering loop
let waterfallMinDB = -80; // Fixed minimum dB for color mapping (user-selectable)
let waterfallMaxDB = -30; // Fixed maximum dB for color mapping (user-selectable)

/**
 * Update frequency scale labels (left, center, right)
 */
function updateFrequencyScale() {
    const centerFreqMHz = currentFrequency / 1e6;
    const bandwidthMHz = currentSampleRate / 1e6;
    const leftFreqMHz = centerFreqMHz - (bandwidthMHz / 2);
    const rightFreqMHz = centerFreqMHz + (bandwidthMHz / 2);

    document.getElementById('lg-freq-left').textContent = `${leftFreqMHz.toFixed(1)} MHz`;
    document.getElementById('lg-freq-center').textContent = `${centerFreqMHz.toFixed(1)} MHz`;
    document.getElementById('lg-freq-right').textContent = `${rightFreqMHz.toFixed(1)} MHz`;
}

/**
 * Load Looking Glass settings from database
 * @anchor: looking-glass-load-settings
 */
async function loadLookingGlassSettings() {
    try {
        let response = await fetch('/api/v1/app/looking-glass/settings');
        let settings = await response.json();

        // If empty, initialize with defaults
        if (Object.keys(settings).length === 0) {
            await fetch('/api/v1/app/looking-glass/settings/init', {method: 'POST'});
            response = await fetch('/api/v1/app/looking-glass/settings');
            settings = await response.json();
        }

        // Apply settings to UI (if they exist in database)
        if (settings.sample_rate) {
            const sampleRateSelect = document.getElementById('lg-sample-rate');
            if (sampleRateSelect) {
                sampleRateSelect.value = settings.sample_rate;
                currentSampleRate = settings.sample_rate; // Update global variable
            }
        }

        if (settings.db_range_min !== undefined) {
            const dbMinSelect = document.getElementById('lg-min-db');
            if (dbMinSelect) {
                dbMinSelect.value = settings.db_range_min;
                waterfallMinDB = settings.db_range_min; // Update global variable
            }
        }

        if (settings.db_range_max !== undefined) {
            const dbMaxSelect = document.getElementById('lg-max-db');
            if (dbMaxSelect) {
                dbMaxSelect.value = settings.db_range_max;
                waterfallMaxDB = settings.db_range_max; // Update global variable
            }
        }

        if (settings.color_palette) {
            const paletteSelect = document.getElementById('lg-color-palette');
            if (paletteSelect) {
                paletteSelect.value = settings.color_palette;
                currentPalette = settings.color_palette; // Update global variable
            }
        }

        if (settings.frequency) {
            const freqInput = document.getElementById('lg-frequency-input');
            if (freqInput) {
                freqInput.value = settings.frequency / 1e6; // Hz to MHz
                currentFrequency = settings.frequency; // Update global variable
            }
        }

        console.log('[Looking Glass] Settings loaded from database:', settings);

    } catch (error) {
        console.error('[Looking Glass] Failed to load settings:', error);
        // Not fatal - UI will use default values
    }
}

/**
 * Save a single Looking Glass setting to database
 * @anchor: looking-glass-save-setting
 */
async function saveLookingGlassSetting(key, value) {
    try {
        const response = await fetch('/api/v1/app/looking-glass/settings', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({[key]: value})
        });

        const result = await response.json();
        console.log(`[Looking Glass] Setting saved: ${key} = ${value}`);

    } catch (error) {
        console.error(`[Looking Glass] Failed to save setting ${key}:`, error);
    }
}

/**
 * Load Gateway settings from database
 * @anchor: gateway-load-settings
 */
async function loadGatewaySettings() {
    try {
        let response = await fetch('/api/v1/app/gateway/settings');
        let settings = await response.json();

        // If empty, initialize with defaults
        if (Object.keys(settings).length === 0) {
            await fetch('/api/v1/app/gateway/settings/init', {method: 'POST'});
            response = await fetch('/api/v1/app/gateway/settings');
            settings = await response.json();
        }

        // Apply settings to UI (Settings modal)
        if (settings.hackrf_sample_rate) {
            const sampleRateInput = document.getElementById('setting-gateway-sample-rate');
            if (sampleRateInput) {
                sampleRateInput.value = settings.hackrf_sample_rate;
            }
        }

        if (settings.time_slice_seconds !== undefined) {
            const timeSliceInput = document.getElementById('setting-gateway-timeslice');
            if (timeSliceInput) {
                timeSliceInput.value = settings.time_slice_seconds;
            }
        }

        if (settings.enabled_apps && Array.isArray(settings.enabled_apps)) {
            const checkboxesContainer = document.getElementById('gateway-apps-checkboxes');
            if (checkboxesContainer) {
                // Uncheck all first
                const checkboxes = checkboxesContainer.querySelectorAll('input[type="checkbox"]');
                checkboxes.forEach(cb => cb.checked = false);

                // Check enabled apps
                settings.enabled_apps.forEach(app => {
                    const checkbox = checkboxesContainer.querySelector(`input[value="${app}"]`);
                    if (checkbox) {
                        checkbox.checked = true;
                    }
                });
            }
        }

        console.log('[Gateway] Settings loaded from database:', settings);

    } catch (error) {
        console.error('[Gateway] Failed to load settings:', error);
        // Not fatal - UI will use default values
    }
}

/**
 * Save a single Gateway setting to database
 * @anchor: gateway-save-setting
 */
async function saveGatewaySetting(key, value) {
    try {
        const response = await fetch('/api/v1/app/gateway/settings', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({[key]: value})
        });

        const result = await response.json();
        console.log(`[Gateway] Setting saved: ${key} = ${value}`);

    } catch (error) {
        console.error(`[Gateway] Failed to save setting ${key}:`, error);
    }
}

/**
 * Setup Gateway settings event handlers
 * @anchor: gateway-event-handlers
 */
function setupGatewayEventHandlers() {
    // Sample Rate change
    const sampleRateInput = document.getElementById('setting-gateway-sample-rate');
    if (sampleRateInput) {
        sampleRateInput.addEventListener('change', (e) => {
            saveGatewaySetting('hackrf_sample_rate', parseInt(e.target.value));
        });
    }

    // Time Slice change
    const timeSliceInput = document.getElementById('setting-gateway-timeslice');
    if (timeSliceInput) {
        timeSliceInput.addEventListener('change', (e) => {
            saveGatewaySetting('time_slice_seconds', parseFloat(e.target.value));
        });
    }

    // Enabled Apps checkboxes
    const checkboxesContainer = document.getElementById('gateway-apps-checkboxes');
    if (checkboxesContainer) {
        const checkboxes = checkboxesContainer.querySelectorAll('input[type="checkbox"]');
        checkboxes.forEach(checkbox => {
            checkbox.addEventListener('change', () => {
                updateGatewayEnabledApps();
            });
        });
    }

    // @anchor: gateway-spectrum-freq-dropdown-auto-trigger
    // Spectrum Analyzer: Frequency dropdown auto-trigger (no separate button!)
    const spectrumFreqSelect = document.getElementById('spectrum-freq-select');
    if (spectrumFreqSelect) {
        spectrumFreqSelect.addEventListener('change', (e) => {
            const frequencyMhz = parseFloat(e.target.value);
            console.log('[Spectrum] Frequency dropdown changed:', frequencyMhz, 'MHz');

            // If streaming: change frequency immediately (no restart needed!)
            if (gatewaySpectrumWS && gatewaySpectrumWS.readyState === WebSocket.OPEN) {
                console.log('[Spectrum] Streaming active - changing frequency...');
                changeGatewaySpectrumFrequency(frequencyMhz);
            }
            // If NOT streaming: start stream with this frequency
            else {
                console.log('[Spectrum] Not streaming - starting stream at new frequency...');
                startGatewaySpectrumUpdates();
            }
        });
    }
}

/**
 * Update enabled apps list when checkboxes change
 */
function updateGatewayEnabledApps() {
    const checkboxesContainer = document.getElementById('gateway-apps-checkboxes');
    if (!checkboxesContainer) return;

    const enabled = [];
    const checkboxes = checkboxesContainer.querySelectorAll('input[type="checkbox"]:checked');
    checkboxes.forEach(checkbox => {
        enabled.push(checkbox.value);
    });

    saveGatewaySetting('enabled_apps', enabled);
}

// ============================================================
// Gateway Spectrum Analysis Visualization (Phase 5.1)
// ============================================================

// @anchor: gateway-spectrum-visualization
class GatewaySpectrumVisualizer {
    constructor(canvasId) {
        this.canvas = document.getElementById(canvasId);
        if (!this.canvas) {
            console.error('[Spectrum] Canvas not found:', canvasId);
            return;
        }
        this.ctx = this.canvas.getContext('2d');
        this.data = null;
    }

    updateData(spectrumData) {
        this.data = spectrumData;
        this.draw();
    }

    draw() {
        if (!this.data || !this.data.power_db || this.data.power_db.length === 0) {
            this.drawPlaceholder();
            return;
        }

        const ctx = this.ctx;
        const width = this.canvas.width;
        const height = this.canvas.height;

        // Clear canvas
        ctx.fillStyle = '#1e1e1e';
        ctx.fillRect(0, 0, width, height);

        // Draw grid
        this.drawGrid(ctx, width, height);

        // Draw power spectrum
        this.drawSpectrum(ctx, width, height);

        // Draw noise floor line
        this.drawNoiseFloor(ctx, width, height);

        // Draw signal peaks
        this.drawSignalPeaks(ctx, width, height);

        // Draw frequency labels
        this.drawFrequencyLabels(ctx, width, height);
    }

    drawSpectrum(ctx, width, height) {
        const power = this.data.power_db;
        const n = power.length;

        // Find min/max for scaling
        const minPower = Math.min(...power);
        const maxPower = Math.max(...power);
        const range = maxPower - minPower;

        if (range === 0) return; // Avoid division by zero

        // Draw spectrum line
        ctx.strokeStyle = '#4ec9b0'; // Turquoise
        ctx.lineWidth = 2;
        ctx.beginPath();

        for (let i = 0; i < n; i++) {
            const x = (i / n) * width;
            const y = height - ((power[i] - minPower) / range) * (height - 40); // Leave space for labels

            if (i === 0) {
                ctx.moveTo(x, y);
            } else {
                ctx.lineTo(x, y);
            }
        }

        ctx.stroke();
    }

    drawNoiseFloor(ctx, width, height) {
        if (!this.data.noise_floor) return;

        const power = this.data.power_db;
        const minPower = Math.min(...power);
        const maxPower = Math.max(...power);
        const range = maxPower - minPower;

        if (range === 0) return;

        const y = height - ((this.data.noise_floor - minPower) / range) * (height - 40);

        ctx.strokeStyle = '#ce9178'; // Orange
        ctx.lineWidth = 1;
        ctx.setLineDash([5, 5]);
        ctx.beginPath();
        ctx.moveTo(0, y);
        ctx.lineTo(width, y);
        ctx.stroke();
        ctx.setLineDash([]);

        // Label
        ctx.fillStyle = '#ce9178';
        ctx.font = '12px monospace';
        ctx.fillText(`Noise Floor: ${this.data.noise_floor.toFixed(1)} dBFS`, 10, y - 5);
    }

    drawSignalPeaks(ctx, width, height) {
        if (!this.data.signals || this.data.signals.length === 0) return;

        const power = this.data.power_db;
        const freqs = this.data.frequencies;
        const minPower = Math.min(...power);
        const maxPower = Math.max(...power);
        const range = maxPower - minPower;

        if (range === 0) return;

        ctx.strokeStyle = '#f14c4c'; // Red
        ctx.lineWidth = 2;

        this.data.signals.forEach(signal => {
            // Find bin for this frequency
            let closestIndex = 0;
            let minDiff = Math.abs(freqs[0] - signal.frequency);
            for (let i = 1; i < freqs.length; i++) {
                const diff = Math.abs(freqs[i] - signal.frequency);
                if (diff < minDiff) {
                    minDiff = diff;
                    closestIndex = i;
                }
            }

            const x = (closestIndex / freqs.length) * width;
            const y = height - ((signal.power - minPower) / range) * (height - 40);

            // Draw vertical line
            ctx.beginPath();
            ctx.moveTo(x, y);
            ctx.lineTo(x, height - 30);
            ctx.stroke();

            // Label
            ctx.fillStyle = '#f14c4c';
            ctx.font = '10px monospace';
            const freqMHz = (signal.frequency / 1e6).toFixed(2);
            ctx.fillText(`${freqMHz} MHz`, x + 3, y - 3);
        });
    }

    drawGrid(ctx, width, height) {
        ctx.strokeStyle = '#3e3e42'; // Border dim
        ctx.lineWidth = 1;

        // Horizontal lines (power levels)
        for (let i = 0; i <= 5; i++) {
            const y = (i / 5) * (height - 40);
            ctx.beginPath();
            ctx.moveTo(0, y);
            ctx.lineTo(width, y);
            ctx.stroke();
        }

        // Vertical lines (frequency bins)
        for (let i = 0; i <= 10; i++) {
            const x = (i / 10) * width;
            ctx.beginPath();
            ctx.moveTo(x, 0);
            ctx.lineTo(x, height - 30);
            ctx.stroke();
        }
    }

    drawFrequencyLabels(ctx, width, height) {
        if (!this.data.center_frequency || !this.data.sample_rate) return;

        const centerFreq = this.data.center_frequency;
        const sampleRate = this.data.sample_rate;
        const startFreq = centerFreq - sampleRate / 2;
        const endFreq = centerFreq + sampleRate / 2;

        ctx.fillStyle = '#d4d4d4';
        ctx.font = '11px monospace';

        // Start frequency
        ctx.fillText(`${(startFreq / 1e6).toFixed(2)} MHz`, 5, height - 5);

        // Center frequency
        const centerText = `${(centerFreq / 1e6).toFixed(2)} MHz`;
        const centerTextWidth = ctx.measureText(centerText).width;
        ctx.fillText(centerText, (width - centerTextWidth) / 2, height - 5);

        // End frequency
        const endText = `${(endFreq / 1e6).toFixed(2)} MHz`;
        const endTextWidth = ctx.measureText(endText).width;
        ctx.fillText(endText, width - endTextWidth - 5, height - 5);
    }

    drawPlaceholder() {
        const ctx = this.ctx;
        const width = this.canvas.width;
        const height = this.canvas.height;

        ctx.fillStyle = '#1e1e1e';
        ctx.fillRect(0, 0, width, height);

        ctx.fillStyle = '#666';
        ctx.font = '16px sans-serif';
        ctx.textAlign = 'center';
        ctx.fillText('Waiting for spectrum data...', width / 2, height / 2);
        ctx.fillText('(Start Gateway to enable spectrum analysis)', width / 2, height / 2 + 25);
        ctx.textAlign = 'left';
    }
}

// Global spectrum visualizer instance
let gatewaySpectrumVisualizer = null;
// @anchor: gateway-spectrum-websocket-variable
let gatewaySpectrumWS = null;

// @anchor: gateway-update-spectrum-display
function updateGatewaySpectrumDisplay(spectrumData) {
    if (!gatewaySpectrumVisualizer) {
        gatewaySpectrumVisualizer = new GatewaySpectrumVisualizer('gateway-spectrum-canvas');
    }

    if (!spectrumData) {
        console.warn('[Spectrum] No spectrum data provided');
        return;
    }

    // Update visualization
    gatewaySpectrumVisualizer.updateData(spectrumData);

    // Update stats
    const noiseFloorEl = document.getElementById('spectrum-noise-floor');
    const signalsCountEl = document.getElementById('spectrum-signals-count');
    const centerFreqEl = document.getElementById('spectrum-center-freq');
    const sampleRateEl = document.getElementById('spectrum-sample-rate');

    if (noiseFloorEl) {
        noiseFloorEl.textContent = spectrumData.noise_floor
            ? `${spectrumData.noise_floor.toFixed(1)} dBFS`
            : '-- dBFS';
    }

    if (signalsCountEl) {
        signalsCountEl.textContent = spectrumData.signals
            ? spectrumData.signals.length
            : '--';
    }

    if (centerFreqEl) {
        centerFreqEl.textContent = spectrumData.center_frequency
            ? `${(spectrumData.center_frequency / 1e6).toFixed(2)} MHz`
            : '-- MHz';
    }

    if (sampleRateEl) {
        sampleRateEl.textContent = spectrumData.sample_rate
            ? `${(spectrumData.sample_rate / 1e6).toFixed(1)} MHz`
            : '-- MHz';
    }

    // Update quiet channels list
    const quietList = document.getElementById('spectrum-quiet-channels');
    if (quietList) {
        if (spectrumData.quiet_channels && spectrumData.quiet_channels.length > 0) {
            quietList.innerHTML = spectrumData.quiet_channels.map(ch =>
                `<li>${(ch.frequency / 1e6).toFixed(2)} MHz (${ch.power.toFixed(1)} dBFS)</li>`
            ).join('');
        } else {
            quietList.innerHTML = '<li>No quiet channels found</li>';
        }
    }

    console.log('[Spectrum] Display updated');
}

// @anchor: gateway-spectrum-websocket-start
function startGatewaySpectrumStream(frequencyMhz) {
    // Close existing connection if any
    if (gatewaySpectrumWS) {
        gatewaySpectrumWS.close();
    }

    // Create WebSocket connection to Gateway
    gatewaySpectrumWS = new WebSocket('ws://localhost:5053');

    gatewaySpectrumWS.onopen = () => {
        console.log('[Gateway Spectrum] WebSocket connected');

        // Send start_stream command with spectrum_analysis mode
        const command = {
            action: 'start_stream',
            frequency: frequencyMhz * 1e6,  // Convert MHz to Hz
            mode: 'spectrum_analysis'  // NEW parameter for spectrum mode
        };

        gatewaySpectrumWS.send(JSON.stringify(command));
        console.log('[Gateway Spectrum] Streaming started:', command);
    };

    gatewaySpectrumWS.onmessage = (event) => {
        try {
            const data = JSON.parse(event.data);

            // Handle spectrum data
            if (data.type === 'spectrum_data') {
                updateGatewaySpectrumDisplay(data);
            }
            // Handle status messages
            else if (data.type === 'status') {
                console.log('[Gateway Spectrum] Status:', data.message);
            }
            // Handle errors
            else if (data.type === 'error') {
                console.error('[Gateway Spectrum] Error:', data.message);
            }
        } catch (error) {
            console.error('[Gateway Spectrum] Failed to parse message:', error);
        }
    };

    gatewaySpectrumWS.onerror = (error) => {
        console.error('[Gateway Spectrum] WebSocket error:', error);
    };

    gatewaySpectrumWS.onclose = () => {
        console.log('[Gateway Spectrum] WebSocket closed');
        gatewaySpectrumWS = null;
    };
}

// @anchor: gateway-spectrum-websocket-stop
function stopGatewaySpectrumStream() {
    if (!gatewaySpectrumWS) {
        console.log('[Gateway Spectrum] Not streaming');
        return;
    }

    // Send stop_stream command
    const command = {
        action: 'stop_stream'
    };

    try {
        gatewaySpectrumWS.send(JSON.stringify(command));
    } catch (error) {
        console.error('[Gateway Spectrum] Failed to send stop command:', error);
    }

    gatewaySpectrumWS.close();
    gatewaySpectrumWS = null;

    console.log('[Gateway Spectrum] Streaming stopped');
}

// @anchor: gateway-spectrum-change-frequency
function changeGatewaySpectrumFrequency(frequencyMhz) {
    if (!gatewaySpectrumWS || gatewaySpectrumWS.readyState !== WebSocket.OPEN) {
        console.error('[Gateway Spectrum] WebSocket not connected');
        return;
    }

    // Send change_frequency command
    const command = {
        action: 'change_frequency',
        frequency: frequencyMhz * 1e6  // Convert MHz to Hz
    };

    gatewaySpectrumWS.send(JSON.stringify(command));
    console.log('[Gateway Spectrum] Frequency changed:', frequencyMhz, 'MHz');
}

// @anchor: gateway-start-spectrum-updates
function startGatewaySpectrumUpdates() {
    // Get selected frequency from dropdown
    const freqSelect = document.getElementById('spectrum-freq-select');
    const frequencyMhz = freqSelect ? parseFloat(freqSelect.value) : 100;

    // Update UI
    const statusIndicator = document.getElementById('spectrum-status-indicator');
    const startBtn = document.getElementById('spectrum-start-btn');
    const stopBtn = document.getElementById('spectrum-stop-btn');

    if (statusIndicator) {
        statusIndicator.textContent = '▶️ Running';
        statusIndicator.style.color = '#00ff88';
    }
    if (startBtn) startBtn.style.display = 'none';
    if (stopBtn) stopBtn.style.display = 'block';

    // Start WebSocket streaming
    startGatewaySpectrumStream(frequencyMhz);

    console.log('[Spectrum] Started WebSocket streaming at', frequencyMhz, 'MHz');
}

// @anchor: gateway-stop-spectrum-updates
function stopGatewaySpectrumUpdates() {
    // Stop WebSocket streaming
    stopGatewaySpectrumStream();

    // Update UI
    const statusIndicator = document.getElementById('spectrum-status-indicator');
    const startBtn = document.getElementById('spectrum-start-btn');
    const stopBtn = document.getElementById('spectrum-stop-btn');

    if (statusIndicator) {
        statusIndicator.textContent = '⏸️ Stopped';
        statusIndicator.style.color = '#888';
    }
    if (startBtn) startBtn.style.display = 'block';
    if (stopBtn) stopBtn.style.display = 'none';
}

/**
 * Load spectrum presets from database and populate dropdown
 */
async function loadSpectrumPresets() {
    try {
        console.log('[Spectrum] Loading presets from database...');
        const response = await fetch('/api/v1/spectrum/presets');

        if (!response.ok) {
            throw new Error(`HTTP ${response.status}: ${response.statusText}`);
        }

        const data = await response.json();

        if (data.status === 'success' && data.presets) {
            const select = document.getElementById('spectrum-freq-select');
            if (!select) {
                console.error('[Spectrum] Frequency selector not found');
                return;
            }

            // Clear existing options (except Custom)
            select.innerHTML = '';

            // Add preset options
            data.presets.forEach(preset => {
                const option = document.createElement('option');
                option.value = preset.frequency_mhz;
                option.textContent = `${preset.frequency_mhz} MHz (${preset.label})`;
                if (preset.description) {
                    option.title = preset.description;
                }
                select.appendChild(option);
            });

            // Add "Custom..." option at the end
            const customOption = document.createElement('option');
            customOption.value = 'custom';
            customOption.textContent = 'Custom...';
            select.appendChild(customOption);

            console.log(`[Spectrum] Loaded ${data.presets.length} presets from database`);
        } else {
            console.warn('[Spectrum] No presets returned from API');
        }

    } catch (error) {
        console.error('[Spectrum] Failed to load presets:', error);
        // Fallback: Keep the hardcoded "Custom..." option
    }
}

// Start spectrum updates when Gateway page is visible
// (Hook into existing page navigation system)
document.addEventListener('DOMContentLoaded', () => {
    // Load spectrum presets from database
    loadSpectrumPresets();

    // DISABLED AUTO-START: User must manually click Start button
    // This prevents blocking other apps that need HackRF access
    /*
    const gatewayPage = document.getElementById('app-gateway');
    if (gatewayPage && !gatewayPage.classList.contains('hidden')) {
        console.log('[Spectrum] Gateway page visible on load - starting updates');
        startGatewaySpectrumUpdates();
    }
    */

    // Add event listeners for Start/Stop buttons
    const startBtn = document.getElementById('spectrum-start-btn');
    const stopBtn = document.getElementById('spectrum-stop-btn');

    if (startBtn) {
        startBtn.addEventListener('click', () => {
            console.log('[Spectrum] Start button clicked');
            startGatewaySpectrumUpdates();
        });
    }

    if (stopBtn) {
        stopBtn.addEventListener('click', () => {
            console.log('[Spectrum] Stop button clicked');
            stopGatewaySpectrumUpdates();
        });
    }

    // Find all nav links and add click handlers
    const navLinks = document.querySelectorAll('.nav-link');
    navLinks.forEach(link => {
        link.addEventListener('click', (e) => {
            const targetAppId = e.target.getAttribute('data-app');
            if (targetAppId !== 'gateway') {
                // User navigated away from Gateway - stop updates to free HackRF
                console.log('[Spectrum] Navigation away from Gateway - stopping updates');
                stopGatewaySpectrumUpdates();
            }
            // Note: DO NOT auto-start on navigation to Gateway
            // User must manually click Start button
        });
    });
});

/**
 * Initialize Looking Glass app
 */
function initLookingGlass() {
    console.log('[Looking Glass] Initializing...');

    // Get canvas
    waterfallCanvas = document.getElementById('waterfall-canvas');
    if (waterfallCanvas) {
        waterfallCtx = waterfallCanvas.getContext('2d');
        console.log('[Looking Glass] Canvas initialized');
    }

    // Setup control event listeners
    setupLookingGlassControls();

    // Initialize frequency scale
    updateFrequencyScale();

    // Connect WebSocket when app becomes visible
    // (will be called by navigation system)
}

/**
 * Setup control event listeners
 * @anchor: looking-glass-event-handlers
 */
function setupLookingGlassControls() {
    // Tune button
    const tuneButton = document.getElementById('lg-tune-button');
    if (tuneButton) {
        tuneButton.addEventListener('click', () => {
            const freqInput = document.getElementById('lg-frequency-input');
            if (freqInput) {
                currentFrequency = parseFloat(freqInput.value) * 1e6; // MHz to Hz
                console.log(`[Looking Glass] Tuning to ${currentFrequency/1e6} MHz`);
                // Will be sent when Start is clicked
                // Save to database
                saveLookingGlassSetting('frequency', currentFrequency);
            }
        });
    }

    // Sample rate selector
    const sampleRateSelect = document.getElementById('lg-sample-rate');
    if (sampleRateSelect) {
        sampleRateSelect.addEventListener('change', (e) => {
            currentSampleRate = parseInt(e.target.value);
            console.log(`[Looking Glass] Sample rate changed to ${currentSampleRate/1e6} MSPS`);
            // Update frequency scale (bandwidth changes with sample rate)
            updateFrequencyScale();
            // Save to database
            saveLookingGlassSetting('sample_rate', currentSampleRate);
        });
    }

    // FFT size selector
    const fftSizeSelect = document.getElementById('lg-fft-size');
    if (fftSizeSelect) {
        fftSizeSelect.addEventListener('change', (e) => {
            currentFFTSize = parseInt(e.target.value);
            document.getElementById('lookingglass-fft-size').textContent = currentFFTSize;
            console.log(`[Looking Glass] FFT size changed to ${currentFFTSize}`);
        });
    }

    // Update rate slider
    const updateRateSlider = document.getElementById('lg-update-rate');
    const fpsDisplay = document.getElementById('lg-fps-display');
    if (updateRateSlider && fpsDisplay) {
        updateRateSlider.addEventListener('input', (e) => {
            currentFPS = parseInt(e.target.value);
            fpsDisplay.textContent = currentFPS;
            document.getElementById('lookingglass-fps').textContent = `${currentFPS} FPS`;

            // Restart rendering loop with new FPS (if active)
            if (lookingGlassActive && renderLoopIntervalId !== null) {
                console.log(`[Looking Glass] FPS changed to ${currentFPS}, restarting render loop`);
                startRenderLoop();
            }
        });
    }

    // Color palette selector
    const paletteSelect = document.getElementById('lg-color-palette');
    if (paletteSelect) {
        paletteSelect.addEventListener('change', (e) => {
            currentPalette = e.target.value;
            console.log(`[Looking Glass] Palette changed to ${currentPalette}`);
            // Save to database
            saveLookingGlassSetting('color_palette', currentPalette);
        });
    }

    // Min dB selector
    const minDbSelect = document.getElementById('lg-min-db');
    if (minDbSelect) {
        minDbSelect.addEventListener('change', (e) => {
            waterfallMinDB = parseInt(e.target.value);
            console.log(`[Looking Glass] Min dB changed to ${waterfallMinDB} dB`);
            // Save to database
            saveLookingGlassSetting('db_range_min', waterfallMinDB);
        });
    }

    // Max dB selector
    const maxDbSelect = document.getElementById('lg-max-db');
    if (maxDbSelect) {
        maxDbSelect.addEventListener('change', (e) => {
            waterfallMaxDB = parseInt(e.target.value);
            console.log(`[Looking Glass] Max dB changed to ${waterfallMaxDB} dB`);
            // Save to database
            saveLookingGlassSetting('db_range_max', waterfallMaxDB);
        });
    }

    // Pause button
    const pauseButton = document.getElementById('lg-pause-button');
    if (pauseButton) {
        pauseButton.addEventListener('click', () => {
            lookingGlassPaused = !lookingGlassPaused;
            pauseButton.textContent = lookingGlassPaused ? 'Resume' : 'Pause';
            console.log(`[Looking Glass] ${lookingGlassPaused ? 'Paused' : 'Resumed'}`);
        });
    }

    // Screenshot button
    const screenshotButton = document.getElementById('lg-screenshot-button');
    if (screenshotButton) {
        screenshotButton.addEventListener('click', () => {
            takeWaterfallScreenshot();
        });
    }

    // Start button
    const startButton = document.getElementById('lg-start-button');
    if (startButton) {
        startButton.addEventListener('click', () => {
            startLookingGlass();
        });
    }

    // Stop button
    const stopButton = document.getElementById('lg-stop-button');
    if (stopButton) {
        stopButton.addEventListener('click', () => {
            stopLookingGlass();
        });
    }

    // Retune button (on-the-fly frequency change)
    const retuneButton = document.getElementById('lg-retune-button');
    if (retuneButton) {
        retuneButton.addEventListener('click', () => {
            const freqInput = document.getElementById('lg-frequency-input');
            if (freqInput && lookingGlassActive && lookingGlassWS) {
                const newFreq = parseFloat(freqInput.value) * 1e6; // MHz to Hz
                console.log(`[Looking Glass] Retuning to ${newFreq/1e6} MHz (on-the-fly)`);

                // Send change_frequency command to backend
                lookingGlassWS.send(JSON.stringify({
                    action: 'change_frequency',
                    frequency: newFreq
                }));

                currentFrequency = newFreq;
                updateFrequencyScale(); // Update MHz scale labels
            }
        });
    }
}

/**
 * Start Looking Glass (connect to WebSocket, request samples)
 */
function startLookingGlass() {
    if (lookingGlassActive) {
        console.log('[Looking Glass] Already active');
        return;
    }

    // Read current values from input fields
    const freqInput = document.getElementById('lg-frequency-input');
    if (freqInput) {
        currentFrequency = parseFloat(freqInput.value) * 1e6; // MHz to Hz
        console.log(`[Looking Glass] Frequency set to ${currentFrequency/1e6} MHz`);
    }

    const sampleRateSelect = document.getElementById('lg-sample-rate');
    if (sampleRateSelect) {
        currentSampleRate = parseFloat(sampleRateSelect.value);
    }

    // Update frequency scale labels
    updateFrequencyScale();

    lookingGlassActive = true;
    waterfallHistory = []; // Clear history
    lastRenderedIndex = -1; // Reset render tracking

    updateLookingGlassStatus('starting', 'Starting...');

    // Show retune button (on-the-fly frequency change)
    const retuneButton = document.getElementById('lg-retune-button');
    if (retuneButton) {
        retuneButton.style.display = 'inline-block';
    }

    // Start rendering loop (FPS-controlled batch rendering)
    startRenderLoop();

    // Connect WebSocket to sdr_web_server
    connectLookingGlassWebSocket();
}

/**
 * Stop Looking Glass
 */
function stopLookingGlass() {
    lookingGlassActive = false;

    // Stop rendering loop
    stopRenderLoop();

    if (lookingGlassWS) {
        // Send stop command to server
        lookingGlassWS.send(JSON.stringify({action: 'stop'}));
        lookingGlassWS.close();
        lookingGlassWS = null;
    }

    // Hide retune button
    const retuneButton = document.getElementById('lg-retune-button');
    if (retuneButton) {
        retuneButton.style.display = 'none';
    }

    updateLookingGlassStatus('stopped', 'Stopped');
}

/**
 * Connect WebSocket to sdr_web_server (/ws/lookingglass)
 */
function connectLookingGlassWebSocket() {
    const wsUrl = `ws://${window.location.host}/ws/lookingglass`;
    console.log(`[Looking Glass] Connecting to ${wsUrl}...`);

    lookingGlassWS = new WebSocket(wsUrl);

    lookingGlassWS.onopen = () => {
        console.log('[Looking Glass] WebSocket connected');
        lookingGlassConnected = true;
        updateLookingGlassStatus('connected', 'Connected - Requesting samples...');

        // Send start command with parameters
        const startCommand = {
            action: 'start',
            frequency: currentFrequency,
            sample_rate: currentSampleRate,
            fft_size: currentFFTSize,
            fps: currentFPS
        };

        lookingGlassWS.send(JSON.stringify(startCommand));
        console.log('[Looking Glass] Sent start command:', startCommand);
    };

    lookingGlassWS.onmessage = (event) => {
        try {
            const data = JSON.parse(event.data);
            handleLookingGlassMessage(data);
        } catch (e) {
            console.error('[Looking Glass] Failed to parse message:', e);
        }
    };

    lookingGlassWS.onerror = (error) => {
        console.error('[Looking Glass] WebSocket error:', error);
        updateLookingGlassStatus('error', 'Connection error');
    };

    lookingGlassWS.onclose = () => {
        console.log('[Looking Glass] WebSocket closed');
        lookingGlassConnected = false;
        updateLookingGlassStatus('disconnected', 'Disconnected');

        // Auto-reconnect if active
        if (lookingGlassActive) {
            console.log('[Looking Glass] Auto-reconnecting in 2s...');
            setTimeout(connectLookingGlassWebSocket, 2000);
        }
    };
}

/**
 * Handle WebSocket message from server
 */
function handleLookingGlassMessage(data) {
    if (data.type === 'status') {
        console.log('[Looking Glass] Status:', data.message);
        updateLookingGlassStatus('active', data.message);
    } else if (data.type === 'fft') {
        // FFT data received
        console.log('[Looking Glass] FFT data received:', data.fft ? data.fft.length : 0, 'points, paused:', lookingGlassPaused);
        if (!lookingGlassPaused) {
            addFFTLineToWaterfall(data.fft, data.freqs);
        }
    } else if (data.type === 'error') {
        console.error('[Looking Glass] Error:', data.message);
        updateLookingGlassStatus('error', data.message);
    }
}

/**
 * Add FFT line to waterfall display (data accumulation only - rendering handled by separate loop)
 */
function addFFTLineToWaterfall(fftData, freqs) {
    console.log('[Looking Glass] addFFTLineToWaterfall called, waterfallCtx:', !!waterfallCtx, 'fftData length:', fftData ? fftData.length : 0);
    if (!waterfallCtx) {
        console.error('[Looking Glass] waterfallCtx is null! Cannot render waterfall.');
        return;
    }

    // DEBUG: Log sample FFT dB values to diagnose "all red" issue
    if (fftData && fftData.length > 0) {
        const firstBin = fftData[0];
        const middleBin = fftData[Math.floor(fftData.length / 2)];
        const lastBin = fftData[fftData.length - 1];
        const minVal = Math.min(...fftData);
        const maxVal = Math.max(...fftData);
        console.log(`[FFT Debug] Sample dB values - First: ${firstBin.toFixed(1)}, Middle: ${middleBin.toFixed(1)}, Last: ${lastBin.toFixed(1)}, Min: ${minVal.toFixed(1)}, Max: ${maxVal.toFixed(1)}`);
    }

    // Add to history (rolling buffer) - NO IMMEDIATE RENDER!
    waterfallHistory.push({fft: fftData, freqs: freqs});

    // If buffer is full, remove oldest AND reset tracking
    if (waterfallHistory.length > maxWaterfallLines) {
        waterfallHistory.shift(); // Remove oldest
        // CRITICAL: Reset lastRenderedIndex to stay in sync with rolling buffer
        if (lastRenderedIndex >= 0) {
            lastRenderedIndex = Math.max(-1, lastRenderedIndex - 1);
        }
    }

    console.log('[Looking Glass] History length:', waterfallHistory.length, '- FFT accumulated (render loop will draw)');
    // Note: renderWaterfall() is called by separate FPS-controlled loop, NOT here!
}

/**
 * Render waterfall display (OPTIMIZED: batch rendering + ImageData API)
 * Processes ALL accumulated FFT lines since last render in one pass
 */
function renderWaterfall() {
    if (!waterfallCtx || waterfallHistory.length === 0) {
        return; // Silent exit if no context or no data
    }

    const canvas = waterfallCanvas;
    const ctx = waterfallCtx;
    const width = canvas.width;
    const height = canvas.height;

    // Find all NEW lines since last render
    const startIndex = lastRenderedIndex + 1;
    const endIndex = waterfallHistory.length - 1;
    const numNewLines = endIndex - startIndex + 1;

    if (numNewLines <= 0) {
        return; // Nothing new to render (silent)
    }

    console.log(`[Waterfall] Render: ${numNewLines} new lines (idx ${lastRenderedIndex}→${endIndex}), history: ${waterfallHistory.length} total`);

    // Scroll canvas up by N pixels (one per new line) using drawImage (faster & more reliable)
    console.log(`[Waterfall] Scrolling up by ${numNewLines} pixels (height=${height})`);
    if (numNewLines < height) {
        // Use drawImage to copy canvas to itself (shift up)
        // Source: (0, numNewLines) size (width, height - numNewLines)
        // Dest: (0, 0)
        ctx.drawImage(
            canvas,
            0, numNewLines, width, height - numNewLines,  // source rectangle (grab existing content below scroll region)
            0, 0, width, height - numNewLines              // destination (move it to top)
        );
        console.log(`[Waterfall] Scrolled: copied (0,${numNewLines},${width},${height - numNewLines}) → (0,0)`);

        // Clear the bottom area where new lines will be drawn
        ctx.fillStyle = '#000';
        ctx.fillRect(0, height - numNewLines, width, numNewLines);
        console.log(`[Waterfall] Cleared bottom ${numNewLines} rows for new lines`);
    } else {
        // More lines than canvas height - clear and start fresh
        console.log(`[Waterfall] Too many lines (${numNewLines} >= ${height}), clearing entire canvas`);
        ctx.fillStyle = '#000';
        ctx.fillRect(0, 0, width, height);
    }

    // Use FIXED dB range (user-selectable via dropdowns)
    // This provides consistent color mapping across all frequencies and signal strengths
    const globalMin = waterfallMinDB;
    const globalMax = waterfallMaxDB;

    const linesToRender = Math.min(numNewLines, height);

    console.log(`[Waterfall] Rendering ${linesToRender} new lines (history ${startIndex}-${endIndex}), FIXED range: ${globalMin} to ${globalMax} dB`);

    // Render all lines with fixed range
    for (let lineIdx = 0; lineIdx < linesToRender; lineIdx++) {
        const historyIdx = Math.max(0, endIndex - linesToRender + 1 + lineIdx);

        if (historyIdx >= 0 && historyIdx < waterfallHistory.length) {
            const line = waterfallHistory[historyIdx];
            const y = height - linesToRender + lineIdx;

            // Draw this FFT line with GLOBAL normalization
            renderFFTLine(ctx, line.fft, y, 1, width, globalMin, globalMax);
        }
    }

    console.log(`[Waterfall] ✓ Rendered ${linesToRender} lines, lastRenderedIndex: ${lastRenderedIndex} → ${endIndex}`);

    // Update tracking index
    lastRenderedIndex = endIndex;
}

/**
 * Start rendering loop at specified FPS
 */
function startRenderLoop() {
    // Stop existing loop if any
    stopRenderLoop();

    // Calculate interval from FPS
    const intervalMs = 1000 / currentFPS;

    console.log(`[Looking Glass] Starting render loop at ${currentFPS} FPS (interval: ${intervalMs.toFixed(1)}ms)`);

    // Start interval
    renderLoopIntervalId = setInterval(() => {
        if (!lookingGlassPaused) {
            renderWaterfall();
        }
    }, intervalMs);
}

/**
 * Stop rendering loop
 */
function stopRenderLoop() {
    if (renderLoopIntervalId !== null) {
        console.log('[Looking Glass] Stopping render loop');
        clearInterval(renderLoopIntervalId);
        renderLoopIntervalId = null;
    }
}

/**
 * Render single FFT line on waterfall (FAST ImageData version)
 */
function renderFFTLine(ctx, fftData, y, lineHeight, width, globalMin, globalMax) {
    const numBins = fftData.length;

    // Use provided global min/max (computed across all visible lines)
    // This ensures consistent colors and signals stand out from noise
    const minPower = globalMin !== undefined ? globalMin : Math.min(...fftData);
    const maxPower = globalMax !== undefined ? globalMax : Math.max(...fftData);
    const range = maxPower - minPower || 1; // Avoid divide by zero

    // Create ImageData for horizontal line
    const imageData = ctx.createImageData(width, lineHeight);
    const pixels = imageData.data;

    // Map each bin to pixels
    for (let x = 0; x < width; x++) {
        // Map pixel X to bin index
        const binIndex = Math.floor((x / width) * numBins);
        const power = fftData[binIndex];
        const normalized = Math.max(0, Math.min(1, (power - minPower) / range)); // 0...1 (clamped)

        // Get color (RGB)
        const rgb = powerToColorFast(normalized, currentPalette);

        // Set pixel (RGBA)
        const pixelIndex = x * 4;
        pixels[pixelIndex] = rgb[0];     // R
        pixels[pixelIndex + 1] = rgb[1]; // G
        pixels[pixelIndex + 2] = rgb[2]; // B
        pixels[pixelIndex + 3] = 255;    // A (opaque)
    }

    // Draw ImageData to canvas
    ctx.putImageData(imageData, 0, y);
}

/**
 * Map power (0...1) to RGB array (FAST version for ImageData)
 */
function powerToColorFast(power, palette) {
    // Clamp to 0...1
    power = Math.max(0, Math.min(1, power));

    if (palette === 'grayscale') {
        const gray = Math.floor(power * 255);
        return [gray, gray, gray];
    } else if (palette === 'hot') {
        // Black → Red → Yellow → White
        if (power < 0.33) {
            const t = power / 0.33;
            return [Math.floor(t * 255), 0, 0];
        } else if (power < 0.66) {
            const t = (power - 0.33) / 0.33;
            return [255, Math.floor(t * 255), 0];
        } else {
            const t = (power - 0.66) / 0.34;
            return [255, 255, Math.floor(t * 255)];
        }
    } else if (palette === 'cool') {
        // Black → Blue → Cyan → White
        if (power < 0.5) {
            const t = power / 0.5;
            return [0, 0, Math.floor(t * 255)];
        } else {
            const t = (power - 0.5) / 0.5;
            return [Math.floor(t * 255), Math.floor(t * 255), 255];
        }
    } else {
        // Default: Blue → Red
        const blue = Math.floor((1 - power) * 255);
        const red = Math.floor(power * 255);
        return [red, 0, blue];
    }
}

/**
 * Map power (0...1) to color based on palette (STRING version - legacy)
 */
function powerToColor(power, palette) {
    // Clamp to 0...1
    power = Math.max(0, Math.min(1, power));

    if (palette === 'grayscale') {
        const gray = Math.floor(power * 255);
        return `rgb(${gray}, ${gray}, ${gray})`;
    } else if (palette === 'hot') {
        // Black → Red → Yellow → White
        if (power < 0.33) {
            const r = Math.floor(power * 3 * 255);
            return `rgb(${r}, 0, 0)`;
        } else if (power < 0.66) {
            const g = Math.floor((power - 0.33) * 3 * 255);
            return `rgb(255, ${g}, 0)`;
        } else {
            const b = Math.floor((power - 0.66) * 3 * 255);
            return `rgb(255, 255, ${b})`;
        }
    } else if (palette === 'cool') {
        // Blue → Cyan → White
        if (power < 0.5) {
            const g = Math.floor(power * 2 * 255);
            return `rgb(0, ${g}, 255)`;
        } else {
            const r = Math.floor((power - 0.5) * 2 * 255);
            return `rgb(${r}, 255, 255)`;
        }
    } else {
        // Default: Blue → Yellow → Red
        if (power < 0.5) {
            // Blue → Yellow
            const r = Math.floor(power * 2 * 255);
            const g = Math.floor(power * 2 * 255);
            return `rgb(${r}, ${g}, 255)`;
        } else {
            // Yellow → Red
            const g = Math.floor((1 - power) * 2 * 255);
            return `rgb(255, ${g}, 0)`;
        }
    }
}

/**
 * Take screenshot of waterfall
 */
function takeWaterfallScreenshot() {
    if (!waterfallCanvas) return;

    const link = document.createElement('a');
    const timestamp = new Date().toISOString().replace(/[:.]/g, '-');
    link.download = `waterfall-${timestamp}.png`;
    link.href = waterfallCanvas.toDataURL();
    link.click();

    console.log('[Looking Glass] Screenshot saved');
}

/**
 * Update Looking Glass status display
 */
function updateLookingGlassStatus(status, message) {
    const statusDot = document.getElementById('lookingglass-status-dot');
    const statusText = document.getElementById('lookingglass-status-text');

    if (statusDot && statusText) {
        statusText.textContent = message;

        // Update dot color
        statusDot.className = 'status-dot';
        if (status === 'active' || status === 'connected') {
            statusDot.classList.add('status-success');
        } else if (status === 'error') {
            statusDot.classList.add('status-error');
        } else if (status === 'starting') {
            statusDot.classList.add('status-warning');
        }
    }

    // Update frequency/sample rate display
    document.getElementById('lookingglass-frequency').textContent = `${(currentFrequency/1e6).toFixed(3)} MHz`;
    document.getElementById('lookingglass-sample-rate').textContent = `${(currentSampleRate/1e6).toFixed(1)} MSPS`;
}

// ========================================================================
// END LOOKING GLASS
// ========================================================================

/**
 * Initialize on page load
 */
document.addEventListener('DOMContentLoaded', () => {
    init();
    initGatewayControl(); // Initialize gateway control (Phase 5C)
    initLookingGlass(); // Initialize Looking Glass (Phase 5.1)
    loadLookingGlassSettings(); // Load Looking Glass settings from database (Phase 2.5)
    loadGatewaySettings(); // Load Gateway settings from database (Protocol 8 compliance)
    setupGatewayEventHandlers(); // Setup Gateway settings event handlers (Protocol 8 compliance)
});
