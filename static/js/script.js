/* --- Bloom Space - Premium Interactive Scripts --- */

document.addEventListener('DOMContentLoaded', () => {
    
    const getCsrfToken = () => {
        const meta = document.querySelector('meta[name="csrf-token"]');
        return meta ? meta.getAttribute('content') : '';
    };
    
    // --- 1. THEME MANAGEMENT (DARK MODE) ---
    const themeToggle = document.getElementById('theme-toggle');
    const brandLogo = document.getElementById('sidebar-brand-logo');
    
    function updateLogo(isDark) {
        if (brandLogo) {
            brandLogo.src = isDark ? '/static/images/dark_sidebar_logo.png' : '/static/images/Logo.png';
        }
    }
    
    // Check local storage or user configuration
    const savedTheme = localStorage.getItem('theme');
    if (savedTheme === 'dark' || document.body.classList.contains('dark-theme')) {
        document.body.classList.add('dark-theme');
        if (themeToggle) themeToggle.checked = true;
        updateLogo(true);
    }
    
    if (themeToggle) {
        themeToggle.addEventListener('change', () => {
            const isDark = themeToggle.checked;
            if (isDark) {
                document.body.classList.add('dark-theme');
                localStorage.setItem('theme', 'dark');
            } else {
                document.body.classList.remove('dark-theme');
                localStorage.setItem('theme', 'light');
            }
            updateLogo(isDark);
            
            // Sync with backend (AJAX call)
            fetch('/settings/toggle-theme', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': getCsrfToken()
                }
            })
            .then(res => res.json())
            .then(data => {
                if (data.success) {
                    console.log("Theme preference saved in database.");
                }
            })
            .catch(err => console.error("Error toggling theme:", err));
        });
    }

    // --- 2. USER PROFILE DROPDOWN ---
    const profileTrigger = document.querySelector('.profile-trigger');
    const profileMenu = document.querySelector('.dropdown-menu');
    
    if (profileTrigger && profileMenu) {
        profileTrigger.addEventListener('click', (e) => {
            e.stopPropagation();
            profileMenu.classList.toggle('show');
        });
        
        // Close dropdown when clicking outside
        document.addEventListener('click', () => {
            profileMenu.classList.remove('show');
        });
    }

    // --- 3. MODAL HANDLERS ---
    const modalTriggers = document.querySelectorAll('[data-open-modal]');
    const modalCloses = document.querySelectorAll('.modal-close, [data-close-modal]');
    const addPlantModal = document.getElementById('add-plant-modal');
    const addPlantForm = addPlantModal ? addPlantModal.querySelector('form') : null;
    const addSpeciesSelect = document.getElementById('myplants-species');
    const addSpeciesOtherInput = document.getElementById('myplants-species-other');
    const editSpeciesSelect = document.getElementById('edit-plant-species');
    const editSpeciesOtherInput = document.getElementById('edit-plant-species-other');

    function syncSpeciesOtherField(selectEl, otherInput, value = '') {
        if (!selectEl || !otherInput) return;

        const normalizedValue = (value || '').trim();
        const hasMatchingOption = Array.from(selectEl.options).some(
            option => option.value && option.value !== 'Other' && option.value === normalizedValue
        );

        if (normalizedValue && !hasMatchingOption) {
            selectEl.value = 'Other';
            otherInput.value = normalizedValue;
            otherInput.style.display = 'block';
            otherInput.required = true;
            return;
        }

        selectEl.value = normalizedValue;
        otherInput.value = '';
        otherInput.style.display = 'none';
        otherInput.required = false;
    }

    function attachSpeciesToggle(selectEl, otherInput) {
        if (!selectEl || !otherInput) return;

        selectEl.addEventListener('change', () => {
            if (selectEl.value === 'Other') {
                otherInput.style.display = 'block';
                otherInput.required = true;
                otherInput.focus();
            } else {
                otherInput.value = '';
                otherInput.style.display = 'none';
                otherInput.required = false;
            }
        });
    }

    attachSpeciesToggle(addSpeciesSelect, addSpeciesOtherInput);
    attachSpeciesToggle(editSpeciesSelect, editSpeciesOtherInput);
    
    modalTriggers.forEach(btn => {
        btn.addEventListener('click', () => {
            const modalId = btn.getAttribute('data-open-modal');
            const modal = document.getElementById(modalId);
            if (modal) {
                modal.classList.add('show');

                if (modalId === 'add-plant-modal' && addPlantForm) {
                    addPlantForm.reset();
                    syncSpeciesOtherField(addSpeciesSelect, addSpeciesOtherInput);
                }
                
                // If it is an Edit Modal, pre-populate values from dataset
                if (btn.hasAttribute('data-plant-id')) {
                    const id = btn.getAttribute('data-plant-id');
                    const name = btn.getAttribute('data-plant-name');
                    const species = btn.getAttribute('data-plant-species');
                    const freq = btn.getAttribute('data-plant-freq');
                    const sun = btn.getAttribute('data-plant-sun');
                    const loc = btn.getAttribute('data-plant-loc');
                    const status = btn.getAttribute('data-plant-status');
                    
                    const form = modal.querySelector('form');
                    if (form) {
                        form.action = `/myplants/edit/${id}`;
                        form.querySelector('[name="plant_name"]').value = name;
                        syncSpeciesOtherField(editSpeciesSelect, editSpeciesOtherInput, species);
                        form.querySelector('[name="watering_frequency"]').value = freq;
                        form.querySelector('[name="sunlight"]').value = sun;
                        form.querySelector('[name="location"]').value = loc;
                        
                        const statusSelect = form.querySelector('[name="status"]');
                        if (statusSelect) statusSelect.value = status;
                    }
                }
            }
        });
    });
    
    modalCloses.forEach(btn => {
        btn.addEventListener('click', () => {
            const modal = btn.closest('.modal');
            if (modal) modal.classList.remove('show');
        });
    });
    
    // Close modal on background click
    window.addEventListener('click', (e) => {
        if (e.target.classList.contains('modal')) {
            e.target.classList.remove('show');
        }
    });

    // --- 4. TABS TRIGGER (WATERING CALENDAR) ---
    const tabBtns = document.querySelectorAll('.tab-btn');
    const tabContents = document.querySelectorAll('.tab-content');
    
    tabBtns.forEach(btn => {
        btn.addEventListener('click', () => {
            const tabId = btn.getAttribute('data-tab');
            
            tabBtns.forEach(b => b.classList.remove('active'));
            tabContents.forEach(c => c.classList.remove('active'));
            
            btn.classList.add('active');
            const targetContent = document.getElementById(tabId);
            if (targetContent) targetContent.classList.add('active');
        });
    });

    // --- 5. WATERING LOGS AJAX ---
    const wateredBtns = document.querySelectorAll('.water-action-trigger');
    
    wateredBtns.forEach(btn => {
        btn.addEventListener('click', (e) => {
            e.preventDefault();
            const plantId = btn.getAttribute('data-id');
            btn.disabled = true;
            btn.innerHTML = 'Updating...';
            
            fetch(`/watering/mark/${plantId}`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': getCsrfToken()
                }
            })
            .then(res => res.json())
            .then(data => {
                if (data.success) {
                    // Visual changes: update button to Watered state
                    btn.classList.remove('btn-mark-watered-action');
                    btn.classList.add('btn-watered-action');
                    btn.innerHTML = '<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 2.69l5.66 5.66a8 8 0 1 1-11.31 0z"></path></svg> Watered';
                    btn.disabled = true;
                    
                    // Update status badge on row if exists
                    const row = btn.closest('tr');
                    if (row) {
                        const statusBadge = row.querySelector('.status-badge, .status-pill');
                        if (statusBadge) {
                            statusBadge.className = 'status-pill today';
                            statusBadge.innerHTML = '💧 Watered Today';
                        }
                        
                        // Update Last Watered text cell
                        const lastWateredCell = row.querySelector('.last-watered-val');
                        if (lastWateredCell) {
                            lastWateredCell.innerHTML = `${data.last_watered}<span class="date-subtext">0 days ago</span>`;
                        }
                    }
                    
                    // Update stats counters in Schedule / Dashboard pages
                    const dueTodayStat = document.querySelector('.stats-card.due-today .stats-value');
                    if (dueTodayStat) {
                        let val = parseInt(dueTodayStat.textContent.trim());
                        if (!isNaN(val) && val > 0) {
                            dueTodayStat.textContent = val - 1;
                        }
                    }
                    
                    const completedStat = document.querySelector('.stats-card.completed-today .stats-value');
                    if (completedStat) {
                        let val = parseInt(completedStat.textContent.trim());
                        if (!isNaN(val)) {
                            completedStat.textContent = val + 1;
                        }
                    }
                    
                    // Refresh notification center count and contents
                    if (typeof loadNotifications === 'function') {
                        loadNotifications();
                    }
                    
                    // Show notification alert
                    if (typeof showNotification === 'function') {
                        showNotification(`Plant watered successfully! Next watering scheduled on ${data.next_watering}.`, 'success');
                    }
                } else {
                    btn.disabled = false;
                    btn.innerHTML = 'Mark as Watered';
                    if (typeof showNotification === 'function') {
                        showNotification(data.message || 'Error occurred.', 'error');
                    }
                }
            })
            .catch(err => {
                btn.disabled = false;
                btn.innerHTML = 'Mark as Watered';
                console.error(err);
                showNotification('Connection error. Try again.', 'error');
            });
        });
    });

    // --- 6. TOAST NOTIFICATION GENERATOR ---
    function showNotification(message, type = 'success') {
        // Create container if not exists
        let container = document.querySelector('.toast-container');
        if (!container) {
            container = document.createElement('div');
            container.className = 'toast-container';
            container.style.position = 'fixed';
            container.style.bottom = '24px';
            container.style.right = '24px';
            container.style.zIndex = '999';
            container.style.display = 'flex';
            container.style.flexDirection = 'column';
            container.style.gap = '10px';
            document.body.appendChild(container);
        }
        
        const toast = document.createElement('div');
        toast.className = `flash-message ${type}`;
        toast.style.margin = '0';
        toast.style.boxShadow = 'var(--shadow-lg)';
        toast.style.minWidth = '300px';
        toast.style.opacity = '0';
        toast.style.transform = 'translateY(20px)';
        toast.style.transition = 'all 0.3s ease';
        
        let icon = '🌱';
        if (type === 'error') icon = '⚠';
        else if (type === 'info') icon = 'ℹ';
        
        toast.innerHTML = `<span>${icon}</span> <span>${message}</span>`;
        container.appendChild(toast);
        
        // Trigger reflow & slide-in
        setTimeout(() => {
            toast.style.opacity = '1';
            toast.style.transform = 'translateY(0)';
        }, 10);
        
        // Remove toast after 4s
        setTimeout(() => {
            toast.style.opacity = '0';
            toast.style.transform = 'translateY(-20px)';
            setTimeout(() => {
                toast.remove();
            }, 300);
        }, 4000);
    }

    // --- 7. QUICK TIPS CAROUSEL ---
    const tipDots = document.querySelectorAll('.tip-dot');
    const tipText = document.querySelector('.tip-text');
    const tipTitle = document.querySelector('.tip-title');
    
    const tips = [
        {
            title: "Water early in the morning",
            text: "Water your plants early in the morning. Morning watering helps plants absorb water better and stay healthy."
        },
        {
            title: "Check soil moisture level",
            text: "Stick your finger 1-2 inches deep into the soil. If it feels dry, it is watering time. Overwatering causes root rot."
        },
        {
            title: "Clean leaves for sunlight",
            text: "Dust accumulated on leaves blocks light absorption. Gently wipe leaves with a damp cloth once a month."
        },
        {
            title: "Rotate pots periodically",
            text: "Plants lean towards the light. Rotate your plant pots 90 degrees every week to ensure symmetric growth."
        }
    ];
    
    if (tipDots && tipDots.length > 0 && tipText && tipTitle) {
        let currentTip = 0;

        // Set initial transitions
        tipTitle.style.transition = 'opacity 0.25s cubic-bezier(0.4, 0, 0.2, 1), transform 0.25s cubic-bezier(0.4, 0, 0.2, 1)';
        tipText.style.transition = 'opacity 0.25s cubic-bezier(0.4, 0, 0.2, 1), transform 0.25s cubic-bezier(0.4, 0, 0.2, 1)';

        tipDots.forEach((dot, index) => {
            dot.addEventListener('click', () => {
                if (dot.classList.contains('active')) return;

                tipDots.forEach(d => d.classList.remove('active'));
                dot.classList.add('active');
                
                // Fade and slide out (slide upwards)
                tipTitle.style.opacity = '0';
                tipTitle.style.transform = 'translateY(-10px)';
                tipText.style.opacity = '0';
                tipText.style.transform = 'translateY(-10px)';
                
                setTimeout(() => {
                    tipTitle.textContent = tips[index].title;
                    tipText.textContent = tips[index].text;
                    
                    // Reset position to bottom for sliding-in effect
                    tipTitle.style.transition = 'none';
                    tipText.style.transition = 'none';
                    tipTitle.style.transform = 'translateY(10px)';
                    tipText.style.transform = 'translateY(10px)';
                    
                    // Force reflow
                    void tipTitle.offsetHeight;
                    
                    // Restore transition and slide in
                    tipTitle.style.transition = 'opacity 0.3s cubic-bezier(0.4, 0, 0.2, 1), transform 0.3s cubic-bezier(0.4, 0, 0.2, 1)';
                    tipText.style.transition = 'opacity 0.3s cubic-bezier(0.4, 0, 0.2, 1), transform 0.3s cubic-bezier(0.4, 0, 0.2, 1)';
                    
                    tipTitle.style.opacity = '1';
                    tipTitle.style.transform = 'translateY(0)';
                    tipText.style.opacity = '1';
                    tipText.style.transform = 'translateY(0)';
                }, 250);
                
                // Sync currentTip to avoid jumping
                currentTip = index;
            });
        });
        
        // Auto slide tips every 8 seconds
        setInterval(() => {
            currentTip = (currentTip + 1) % tips.length;
            if (tipDots[currentTip]) {
                tipDots[currentTip].click();
            }
        }, 8000);
    }
    
    // --- 7.5. PLANT HEALTH CHART FILTER ---
    const chartFilter = document.getElementById('health-chart-filter');
    const chartDonut = document.getElementById('health-chart-donut');
    const chartTotalCount = document.getElementById('chart-total-count');
    const legendHealthyVal = document.querySelector('#health-chart-legend [data-status="healthy"] .val');
    const legendHealthyPct = document.querySelector('#health-chart-legend [data-status="healthy"] .pct');
    const legendWaterVal = document.querySelector('#health-chart-legend [data-status="water"] .val');
    const legendWaterPct = document.querySelector('#health-chart-legend [data-status="water"] .pct');
    const legendAttentionVal = document.querySelector('#health-chart-legend [data-status="attention"] .val');
    const legendAttentionPct = document.querySelector('#health-chart-legend [data-status="attention"] .pct');
    
    if (chartFilter && chartDonut) {
        chartFilter.addEventListener('change', () => {
            const filterValue = chartFilter.value;
            
            fetch(`/api/plant-health-stats?filter=${filterValue}`)
                .then(res => res.json())
                .then(data => {
                    if (data.success) {
                        const total = data.total;
                        const healthy = data.healthy;
                        const water = data.needs_water;
                        const attention = data.needs_attention;
                        
                        // Update total count
                        if (chartTotalCount) chartTotalCount.textContent = total;
                        
                        // Update donut conic-gradient background
                        if (total > 0) {
                            const h_pct = (healthy / total) * 100;
                            const w_pct = h_pct + (water / total) * 100;
                            chartDonut.style.background = `conic-gradient(
                                var(--status-healthy) 0% ${h_pct}%,
                                var(--status-water) ${h_pct}% ${w_pct}%,
                                var(--status-attention) ${w_pct}% 100%
                            )`;
                        } else {
                            chartDonut.style.background = '#e2ebd5';
                        }
                        
                        // Update legend numbers and percentages
                        if (legendHealthyVal && legendHealthyPct) {
                            legendHealthyVal.textContent = healthy;
                            legendHealthyPct.textContent = total > 0 ? Math.round((healthy / total) * 100) : 0;
                        }
                        if (legendWaterVal && legendWaterPct) {
                            legendWaterVal.textContent = water;
                            legendWaterPct.textContent = total > 0 ? Math.round((water / total) * 100) : 0;
                        }
                        if (legendAttentionVal && legendAttentionPct) {
                            legendAttentionVal.textContent = attention;
                            legendAttentionPct.textContent = total > 0 ? Math.round((attention / total) * 100) : 0;
                        }
                    }
                })
                .catch(err => console.error("Error updating plant health chart:", err));
        });
    }
    
    // --- 8. PLANT SELECTION LOGIC FOR JOURNAL ENTRY ---
    const libPlantSelector = document.getElementById('lib-plant-select');
    const plantNameInput = document.getElementById('myplants-plant-name');
    const plantFreqInput = document.getElementById('myplants-freq');
    const plantSunInput = document.getElementById('myplants-sun');
    
    if (libPlantSelector) {
        libPlantSelector.addEventListener('change', () => {
            const selectedOpt = libPlantSelector.options[libPlantSelector.selectedIndex];
            if (selectedOpt && selectedOpt.value !== "") {
                const name = selectedOpt.getAttribute('data-name');
                const spec = selectedOpt.getAttribute('data-spec') || '';
                const freq = selectedOpt.getAttribute('data-freq') || '4';
                const sun = selectedOpt.getAttribute('data-sun') || 'Low to Bright Light';
                
                if (plantNameInput) plantNameInput.value = name;
                syncSpeciesOtherField(addSpeciesSelect, addSpeciesOtherInput, spec);
                if (plantFreqInput) plantFreqInput.value = freq;
                if (plantSunInput) plantSunInput.value = sun;
            }
        });
    }

    // --- 9. NOTIFICATION CENTER LOGIC ---
    const notifyTrigger = document.getElementById('notify-trigger');
    const notifyMenu = document.getElementById('notify-menu');
    const currentList = document.getElementById('current-notifications');
    const recentList = document.getElementById('recent-notifications');
    const notifyBadge = document.getElementById('notify-badge');
    const markAllReadBtn = document.getElementById('mark-all-read');
    
    // Toggle notification menu
    if (notifyTrigger && notifyMenu) {
        notifyTrigger.addEventListener('click', (e) => {
            e.stopPropagation();
            notifyMenu.classList.toggle('show');
            // Close profile dropdown if open
            const profileMenu = document.querySelector('.dropdown-menu');
            if (profileMenu) profileMenu.classList.remove('show');
        });
        
        document.addEventListener('click', (e) => {
            if (notifyMenu && !notifyMenu.contains(e.target) && e.target !== notifyTrigger) {
                notifyMenu.classList.remove('show');
            }
        });
    }
    
    // Helper to calculate relative time in JS
    function getRelativeTimeString(dateStr) {
        if (!dateStr) return '';
        const t = dateStr.split(/[- :]/);
        // JS Date constructor month is 0-indexed
        const date = new Date(t[0], t[1]-1, t[2], t[3]||0, t[4]||0, t[5]||0);
        const now = new Date();
        const diffMs = now - date;
        const diffMins = Math.floor(diffMs / 60000);
        const diffHrs = Math.floor(diffMins / 60);
        const diffDays = Math.floor(diffHrs / 24);
        
        if (diffMins < 1) return 'Just now';
        if (diffMins < 60) return `${diffMins}m ago`;
        if (diffHrs < 24) return `${diffHrs}h ago`;
        if (diffDays === 1) return 'Yesterday';
        return `${diffDays} days ago`;
    }
    
    // Fetch and render notifications
    function loadNotifications() {
        if (!currentList || !recentList || !notifyBadge) return;
        
        fetch('/api/notifications')
            .then(res => res.json())
            .then(data => {
                if (data.success) {
                    // Update badge
                    const unreadCount = data.current.length;
                    if (unreadCount > 0) {
                        notifyBadge.textContent = unreadCount;
                        notifyBadge.style.display = 'flex';
                    } else {
                        notifyBadge.style.display = 'none';
                    }
                    
                    // Render Current
                    currentList.innerHTML = '';
                    if (data.current.length === 0) {
                        currentList.innerHTML = '<div class="notification-empty">No new notifications</div>';
                    } else {
                        data.current.forEach(item => {
                            const dateStr = getRelativeTimeString(item.created_at);
                            const el = document.createElement('div');
                            el.className = `notification-item unread cat-${item.category}`;
                            el.dataset.id = item.notification_id;
                            el.title = "Click to mark as read";
                            
                            // Determine action block
                            let actionHtml = '';
                            if (item.category === 'watering' && item.plant_id) {
                                actionHtml = `
                                    <div class="notify-actions">
                                        <button class="notify-action-btn watering" data-plant-id="${item.plant_id}" data-notify-id="${item.notification_id}">
                                            💧 Mark as Watered
                                        </button>
                                    </div>
                                `;
                            } else if (item.category === 'attention') {
                                actionHtml = `
                                    <div class="notify-actions">
                                        <a href="/myplants" class="notify-action-link attention">
                                            🌱 Live a new life
                                        </a>
                                    </div>
                                `;
                            } else if (item.category === 'success' || item.category === 'info') {
                                actionHtml = `
                                    <div class="notify-actions">
                                        <span class="notify-action-tag success">
                                            🌿 Keep growing!
                                        </span>
                                    </div>
                                `;
                            }

                            el.innerHTML = `
                                <div class="notify-dot"></div>
                                <div class="notify-info">
                                    <div class="notify-title-row">
                                        <span class="notify-title">${item.title}</span>
                                        <span class="notify-time">${dateStr}</span>
                                    </div>
                                    <p class="notify-message">${item.message}</p>
                                    ${actionHtml}
                                </div>
                            `;
                            
                            // Setup click event for marking read
                            el.addEventListener('click', (e) => {
                                if (e.target.closest('.notify-action-btn') || e.target.closest('.notify-action-link')) {
                                    return;
                                }
                                markAsRead(item.notification_id);
                            });
                            
                            // Setup watering action click
                            const waterBtn = el.querySelector('.notify-action-btn.watering');
                            if (waterBtn) {
                                waterBtn.addEventListener('click', (e) => {
                                    e.stopPropagation();
                                    const plantId = waterBtn.getAttribute('data-plant-id');
                                    const notifyId = waterBtn.getAttribute('data-notify-id');
                                    
                                    fetch(`/watering/mark/${plantId}`, {
                                        method: 'POST',
                                        headers: {
                                            'X-CSRFToken': getCsrfToken()
                                        }
                                    })
                                    .then(res => res.json())
                                    .then(wData => {
                                        if (wData.success) {
                                            markAsRead(notifyId);
                                            // Refresh page if currently viewing dashboard or watering schedules to keep stats updated
                                            if (window.location.pathname === '/watering' || window.location.pathname === '/dashboard' || window.location.pathname === '/') {
                                                setTimeout(() => window.location.reload(), 300);
                                            }
                                        }
                                    })
                                    .catch(err => console.error("Error watering from notification:", err));
                                });
                            }
                            
                            currentList.appendChild(el);
                        });
                    }
                    
                    // Render Recent
                    recentList.innerHTML = '';
                    if (data.recent.length === 0) {
                        recentList.innerHTML = '<div class="notification-empty">No recent notifications</div>';
                    } else {
                        data.recent.forEach(item => {
                            const dateStr = getRelativeTimeString(item.created_at);
                            const el = document.createElement('div');
                            el.className = `notification-item read cat-${item.category}`;
                            el.innerHTML = `
                                <div class="notify-dot"></div>
                                <div class="notify-info">
                                    <div class="notify-title-row">
                                        <span class="notify-title">${item.title}</span>
                                        <span class="notify-time">${dateStr}</span>
                                    </div>
                                    <p class="notify-message">${item.message}</p>
                                </div>
                            `;
                            recentList.appendChild(el);
                        });
                    }
                }
            })
            .catch(err => console.error("Error loading notifications:", err));
    }
    
    // Mark a notification as read
    function markAsRead(id) {
        fetch(`/api/notifications/${id}/read`, {
            method: 'POST',
            headers: {
                'X-CSRFToken': getCsrfToken()
            }
        })
        .then(res => res.json())
        .then(data => {
            if (data.success) {
                loadNotifications();
            }
        })
        .catch(err => console.error("Error marking read:", err));
    }
    
    // Mark all as read
    if (markAllReadBtn) {
        markAllReadBtn.addEventListener('click', () => {
            fetch('/api/notifications/read-all', {
                method: 'POST',
                headers: {
                    'X-CSRFToken': getCsrfToken()
                }
            })
            .then(res => res.json())
            .then(data => {
                if (data.success) {
                    loadNotifications();
                }
            })
            .catch(err => console.error("Error marking all read:", err));
        });
    }
    
    // --- SIDEBAR MOBILE TOGGLE ---
    const sidebar = document.querySelector('.sidebar');
    const sidebarToggleBtn = document.getElementById('sidebar-toggle-btn');
    const sidebarCloseBtn = document.getElementById('sidebar-close-btn');
    
    // Create overlay dynamically if not already present
    let overlay = document.querySelector('.sidebar-overlay');
    if (!overlay) {
        overlay = document.createElement('div');
        overlay.className = 'sidebar-overlay';
        document.body.appendChild(overlay);
    }
    
    if (sidebarToggleBtn && sidebar) {
        sidebarToggleBtn.addEventListener('click', () => {
            sidebar.classList.add('active');
            overlay.classList.add('active');
        });
    }
    
    const closeSidebar = () => {
        if (sidebar) sidebar.classList.remove('active');
        if (overlay) overlay.classList.remove('active');
    };
    
    if (sidebarCloseBtn) {
        sidebarCloseBtn.addEventListener('click', closeSidebar);
    }
    
    if (overlay) {
        overlay.addEventListener('click', closeSidebar);
    }

    // Initial load and set interval
    loadNotifications();
    setInterval(loadNotifications, 30000); // refresh every 30 seconds
});

