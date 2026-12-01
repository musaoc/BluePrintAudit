/**
 * BlueprintAudit AI - Frontend Application
 * ConTech Drawing QA/QC Dashboard (MarkedUp.io-Inspired Design System)
 * Asynchronous job orchestration, state persistence, and interactive visualization.
 */

// SVG Icon Helper (Lucide-compatible inline vector icons, 100% offline-ready)
function getSvgIcon(name, size = 16) {
    const icons = {
        'check-circle': `<svg viewBox="0 0 24 24" width="${size}" height="${size}" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/></svg>`,
        'alert-circle': `<svg viewBox="0 0 24 24" width="${size}" height="${size}" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/></svg>`,
        'alert-triangle': `<svg viewBox="0 0 24 24" width="${size}" height="${size}" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>`,
        'wrench': `<svg viewBox="0 0 24 24" width="${size}" height="${size}" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z"/></svg>`,
        'file-text': `<svg viewBox="0 0 24 24" width="${size}" height="${size}" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/></svg>`,
        'loader': `<svg class="spinner-svg" viewBox="0 0 24 24" width="${size}" height="${size}" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12a9 9 0 1 1-6.219-8.56"/></svg>`,
        'chevron-up': `<svg viewBox="0 0 24 24" width="${size}" height="${size}" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="18 15 12 9 6 15"/></svg>`,
        'chevron-down': `<svg viewBox="0 0 24 24" width="${size}" height="${size}" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="6 9 12 15 18 9"/></svg>`,
        'info': `<svg viewBox="0 0 24 24" width="${size}" height="${size}" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><line x1="12" y1="16" x2="12" y2="12"/><line x1="12" y1="8" x2="12.01" y2="8"/></svg>`,
        'tag': `<svg viewBox="0 0 24 24" width="${size}" height="${size}" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2H2v10l9.29 9.29c.94.94 2.48.94 3.42 0l6.58-6.58c.94-.94.94-2.48 0-3.42L12 2Z"/><circle cx="7" cy="7" r=".5" fill="currentColor"/></svg>`
    };
    return icons[name] || '';
}

// Application State
const state = {
    currentJobId: localStorage.getItem("blueprintaudit_job_id") || null,
    geminiApiKey: localStorage.getItem("blueprintaudit_gemini_key") || "",
    serverLlmEnabled: false,
    maxUploadMb: 50,
    activePdfPath: null,
    activeFilename: null,
    graphBackend: "networkx",
    activeFilter: "all",
    report: null,
    rfis: [],
    graphData: null,
    pageCount: 1,
    sheetLabels: [],
    currentPage: 2,
    networkInstance: null,
    pollingInterval: null,
    logs: [],
    autoscroll: true,
    logFilter: "all"
};

// DOM Elements
const elements = {
    sourceSelect: document.getElementById("drawing-source-select"),
    fileInput: document.getElementById("pdf-file-input"),
    dropzone: document.getElementById("upload-dropzone"),
    fileDisplay: document.getElementById("selected-file-display"),
    activeFilename: document.getElementById("active-filename"),
    btnRunAudit: document.getElementById("btn-run-audit"),
    btnDownloadPdf: document.getElementById("btn-download-pdf"),
    btnDownloadBcf: document.getElementById("btn-download-bcf"),
    progressContainer: document.getElementById("progress-container"),
    progressStepText: document.getElementById("progress-step-text"),
    progressPercentage: document.getElementById("progress-percentage"),
    progressBarFill: document.getElementById("progress-bar-fill"),
    engineStatus: document.getElementById("engine-status"),
    
    // KPI elements
    kpiSheets: document.getElementById("kpi-sheets"),
    kpiErrors: document.getElementById("kpi-errors"),
    kpiWarnings: document.getElementById("kpi-warnings"),
    kpiNodes: document.getElementById("kpi-nodes"),
    kpiEdges: document.getElementById("kpi-edges"),
    tabFindingsCount: document.getElementById("tab-findings-count"),
    tabLogsCount: document.getElementById("tab-logs-count"),
    
    // Findings & Export
    tabBtns: document.querySelectorAll(".tab-btn"),
    tabPanes: document.querySelectorAll(".tab-pane"),
    filterPills: document.querySelectorAll(".filter-pill"),
    findingsList: document.getElementById("findings-list"),
    findingsCounter: document.getElementById("findings-counter"),
    btnExportCsv: document.getElementById("btn-export-csv"),
    btnExportJson: document.getElementById("btn-export-json"),

    // RFIs
    tabRfisCount: document.getElementById("tab-rfis-count"),
    rfisCounter: document.getElementById("rfis-counter"),
    rfisList: document.getElementById("rfis-list"),
    btnDownloadRfisMd: document.getElementById("btn-download-rfis-md"),
    btnDownloadRfisJson: document.getElementById("btn-download-rfis-json"),

    // BYOK Modal
    btnLlmKey: document.getElementById("btn-llm-key"),
    llmKeyBadgeText: document.getElementById("llm-key-badge-text"),
    llmKeyModal: document.getElementById("llm-key-modal"),
    btnCloseLlmModal: document.getElementById("btn-close-llm-modal"),
    geminiKeyInput: document.getElementById("gemini-key-input"),
    btnSaveLlmKey: document.getElementById("btn-save-llm-key"),
    btnClearLlmKey: document.getElementById("btn-clear-llm-key"),
    uploadHintText: document.getElementById("upload-hint-text"),
    
    // Graph
    networkContainer: document.getElementById("network-container"),
    btnFitGraph: document.getElementById("btn-fit-graph"),
    
    // Preview
    previewSheetSelect: document.getElementById("preview-sheet-select"),
    previewImage: document.getElementById("preview-image"),
    previewEmpty: document.getElementById("preview-empty"),
    
    // Risk brief
    riskBriefContent: document.getElementById("risk-brief-content"),

    // Console & Terminal
    consoleDrawer: document.getElementById("live-console-drawer"),
    consoleDrawerBody: document.getElementById("console-drawer-body"),
    fullTerminalContainer: document.getElementById("full-terminal-container"),
    btnClearDockLogs: document.getElementById("btn-clear-dock-logs"),
    btnClearTabLogs: document.getElementById("btn-clear-tab-logs"),
    btnToggleAutoscroll: document.getElementById("btn-toggle-autoscroll"),
    btnToggleDrawer: document.getElementById("btn-toggle-drawer"),
    drawerToggleText: document.getElementById("drawer-toggle-text"),
    logFilterPills: document.querySelectorAll("#log-filter-pills .filter-pill")
};

// Initialization
document.addEventListener("DOMContentLoaded", () => {
    initEventListeners();
    loadPublicConfig();
    updateLlmBadge();
    loadAvailableDrawings();
    
    // Restore previous session if available
    if (state.currentJobId) {
        checkExistingJob(state.currentJobId);
    }
});

function getAuthHeaders() {
    const headers = {};
    if (state.geminiApiKey && state.geminiApiKey.trim()) {
        headers["X-Gemini-Api-Key"] = state.geminiApiKey.trim();
    }
    return headers;
}

async function loadPublicConfig() {
    try {
        const res = await fetch("/api/config");
        if (!res.ok) return;
        const cfg = await res.json();
        state.maxUploadMb = cfg.max_upload_mb || 50;
        state.serverLlmEnabled = Boolean(cfg.server_llm_enabled);
        if (elements.uploadHintText) {
            elements.uploadHintText.textContent = `ARCH D / Vector Multi-Sheet PDF (Max ${state.maxUploadMb} MB)`;
        }
        updateLlmBadge();
    } catch (err) {
        console.warn("Could not load public config:", err);
    }
}

function updateLlmBadge() {
    if (!elements.btnLlmKey || !elements.llmKeyBadgeText) return;
    if (state.geminiApiKey && state.geminiApiKey.trim()) {
        elements.llmKeyBadgeText.textContent = "Gemini AI Connected (BYOK)";
        elements.btnLlmKey.classList.add("key-active");
    } else if (state.serverLlmEnabled) {
        elements.llmKeyBadgeText.textContent = "Gemini 4 Hydrogen Active";
        elements.btnLlmKey.classList.add("key-active");
    } else {
        elements.llmKeyBadgeText.textContent = "Connect Gemini AI Key";
        elements.btnLlmKey.classList.remove("key-active");
    }
}

function initEventListeners() {
    // Tab switching (Zero state loss, instant client-side switch)
    elements.tabBtns.forEach(btn => {
        btn.addEventListener("click", () => {
            elements.tabBtns.forEach(b => b.classList.remove("active"));
            elements.tabPanes.forEach(p => p.classList.remove("active"));
            
            btn.classList.add("active");
            const targetId = btn.dataset.tab;
            const targetPane = document.getElementById(targetId);
            if (targetPane) {
                targetPane.classList.add("active");
                if (targetId === "tab-graph" && state.networkInstance) {
                    setTimeout(() => state.networkInstance.fit(), 150);
                }
            }
        });
    });

    // Filter pills
    elements.filterPills.forEach(pill => {
        pill.addEventListener("click", () => {
            elements.filterPills.forEach(p => p.classList.remove("active"));
            pill.classList.add("active");
            state.activeFilter = pill.dataset.filter;
            renderFindings();
        });
    });

    // Radio backend selection
    document.querySelectorAll("input[name='graph-backend']").forEach(radio => {
        radio.addEventListener("change", (e) => {
            state.graphBackend = e.target.value;
        });
    });

    // File select dropdown
    elements.sourceSelect.addEventListener("change", (e) => {
        const val = e.target.value;
        if (val === "synthetic") {
            state.activePdfPath = null;
            state.activeFilename = "Synthetic CAD Set (with Injected Errors)";
            elements.fileDisplay.classList.add("hidden");
        } else {
            const selectedOpt = e.target.selectedOptions[0];
            state.activePdfPath = val;
            state.activeFilename = selectedOpt.textContent;
            elements.activeFilename.textContent = selectedOpt.textContent;
            elements.fileDisplay.classList.remove("hidden");
        }
    });

    // File Upload Drag & Drop
    elements.dropzone.addEventListener("click", () => elements.fileInput.click());
    elements.fileInput.addEventListener("change", (e) => {
        if (e.target.files && e.target.files[0]) {
            uploadFile(e.target.files[0]);
        }
    });

    elements.dropzone.addEventListener("dragover", (e) => {
        e.preventDefault();
        elements.dropzone.style.borderColor = "var(--primary)";
        elements.dropzone.style.background = "var(--primary-subtle)";
    });

    elements.dropzone.addEventListener("dragleave", (e) => {
        e.preventDefault();
        elements.dropzone.style.borderColor = "";
        elements.dropzone.style.background = "";
    });

    elements.dropzone.addEventListener("drop", (e) => {
        e.preventDefault();
        elements.dropzone.style.borderColor = "";
        elements.dropzone.style.background = "";
        if (e.dataTransfer.files && e.dataTransfer.files[0]) {
            uploadFile(e.dataTransfer.files[0]);
        }
    });

    // Audit Run Button
    elements.btnRunAudit.addEventListener("click", startDrawingAudit);

    // Download PDF Button
    elements.btnDownloadPdf.addEventListener("click", () => {
        if (state.currentJobId) {
            window.location.href = `/api/download/${state.currentJobId}`;
        }
    });

    // Download BCF XML Button
    if (elements.btnDownloadBcf) {
        elements.btnDownloadBcf.addEventListener("click", () => {
            if (state.currentJobId) {
                window.location.href = `/api/bcf/${state.currentJobId}`;
            }
        });
    }

    // Export CSV / JSON Buttons
    if (elements.btnExportCsv) {
        elements.btnExportCsv.addEventListener("click", () => {
            if (state.currentJobId) {
                window.location.href = `/api/export/${state.currentJobId}/csv`;
            }
        });
    }
    if (elements.btnExportJson) {
        elements.btnExportJson.addEventListener("click", () => {
            if (state.currentJobId) {
                window.location.href = `/api/export/${state.currentJobId}/json`;
            }
        });
    }

    // Download RFIs Buttons
    if (elements.btnDownloadRfisMd) {
        elements.btnDownloadRfisMd.addEventListener("click", downloadAllRfisMarkdown);
    }
    if (elements.btnDownloadRfisJson) {
        elements.btnDownloadRfisJson.addEventListener("click", () => {
            if (!state.rfis || state.rfis.length === 0) return;
            const blob = new Blob([JSON.stringify({ project: state.activeFilename, rfis: state.rfis }, null, 2)], { type: "application/json" });
            triggerBlobDownload(blob, "BlueprintAudit_AIA_G716_RFIs.json");
        });
    }

    // BYOK Gemini Key Modal
    if (elements.btnLlmKey && elements.llmKeyModal) {
        elements.btnLlmKey.addEventListener("click", () => {
            if (elements.geminiKeyInput) {
                elements.geminiKeyInput.value = state.geminiApiKey || "";
            }
            elements.llmKeyModal.classList.remove("hidden");
        });
    }
    if (elements.btnCloseLlmModal && elements.llmKeyModal) {
        elements.btnCloseLlmModal.addEventListener("click", () => {
            elements.llmKeyModal.classList.add("hidden");
        });
    }
    if (elements.llmKeyModal) {
        elements.llmKeyModal.addEventListener("click", (e) => {
            if (e.target === elements.llmKeyModal) {
                elements.llmKeyModal.classList.add("hidden");
            }
        });
    }
    if (elements.btnSaveLlmKey) {
        elements.btnSaveLlmKey.addEventListener("click", () => {
            const val = elements.geminiKeyInput ? elements.geminiKeyInput.value.trim() : "";
            state.geminiApiKey = val;
            if (val) {
                localStorage.setItem("blueprintaudit_gemini_key", val);
            } else {
                localStorage.removeItem("blueprintaudit_gemini_key");
            }
            updateLlmBadge();
            if (elements.llmKeyModal) elements.llmKeyModal.classList.add("hidden");
            if (state.currentJobId && state.report) {
                fetchExecutiveRiskBrief(state.currentJobId);
            }
        });
    }
    if (elements.btnClearLlmKey) {
        elements.btnClearLlmKey.addEventListener("click", () => {
            state.geminiApiKey = "";
            localStorage.removeItem("blueprintaudit_gemini_key");
            if (elements.geminiKeyInput) elements.geminiKeyInput.value = "";
            updateLlmBadge();
        });
    }

    // Fit Graph Button
    elements.btnFitGraph.addEventListener("click", () => {
        if (state.networkInstance) state.networkInstance.fit();
    });

    // Preview Page Change
    elements.previewSheetSelect.addEventListener("change", (e) => {
        state.currentPage = parseInt(e.target.value, 10);
        updatePreviewImage();
    });

    // Drawer Expand / Collapse
    if (elements.btnToggleDrawer) {
        elements.btnToggleDrawer.addEventListener("click", (e) => {
            e.stopPropagation();
            if (elements.consoleDrawer.classList.contains("expanded")) {
                elements.consoleDrawer.classList.remove("expanded");
                if (elements.drawerToggleText) elements.drawerToggleText.textContent = "Expand";
                elements.btnToggleDrawer.innerHTML = `${getSvgIcon('chevron-up', 14)} <span id="drawer-toggle-text">Expand</span>`;
            } else {
                elements.consoleDrawer.classList.remove("minimized");
                elements.consoleDrawer.classList.add("expanded");
                elements.btnToggleDrawer.innerHTML = `${getSvgIcon('chevron-down', 14)} <span id="drawer-toggle-text">Collapse</span>`;
            }
        });
    }

    // Drawer Autoscroll
    if (elements.btnToggleAutoscroll) {
        elements.btnToggleAutoscroll.addEventListener("click", () => {
            state.autoscroll = !state.autoscroll;
            if (state.autoscroll) {
                elements.btnToggleAutoscroll.classList.add("active");
                elements.btnToggleAutoscroll.textContent = "Auto-scroll: ON";
            } else {
                elements.btnToggleAutoscroll.classList.remove("active");
                elements.btnToggleAutoscroll.textContent = "Auto-scroll: OFF";
            }
        });
    }

    // Clear Logs
    const clearLogsHandler = () => {
        state.logs = [];
        if (elements.consoleDrawerBody) {
            elements.consoleDrawerBody.innerHTML = '<div class="terminal-line system-welcome">[System] Console cleared.</div>';
        }
        if (elements.fullTerminalContainer) {
            elements.fullTerminalContainer.innerHTML = '<div class="terminal-line system-welcome">[System] Console cleared.</div>';
        }
        if (elements.tabLogsCount) {
            elements.tabLogsCount.textContent = "0";
        }
    };
    if (elements.btnClearDockLogs) elements.btnClearDockLogs.addEventListener("click", clearLogsHandler);
    if (elements.btnClearTabLogs) elements.btnClearTabLogs.addEventListener("click", clearLogsHandler);

    // Tab Log Filter Pills
    if (elements.logFilterPills) {
        elements.logFilterPills.forEach(pill => {
            pill.addEventListener("click", () => {
                elements.logFilterPills.forEach(p => p.classList.remove("active"));
                pill.classList.add("active");
                state.logFilter = pill.dataset.logfilter;
                renderFilteredTabLogs();
            });
        });
    }
}

// Load available evaluation docs from backend
async function loadAvailableDrawings() {
    try {
        const res = await fetch("/api/eval-docs");
        if (!res.ok) return;
        const data = await res.json();
        
        elements.sourceSelect.innerHTML = "";
        
        // Add synthetic generator option
        const synthOpt = document.createElement("option");
        synthOpt.value = "synthetic";
        synthOpt.textContent = "Synthetic CAD Set (4 Sheets w/ Injected Errors)";
        elements.sourceSelect.appendChild(synthOpt);

        data.files.forEach(f => {
            if (f.source === "Eval_Docs" || f.source === "Examples") {
                const opt = document.createElement("option");
                opt.value = f.path;
                opt.textContent = `Sample: ${f.name} (${f.size_mb} MB)`;
                elements.sourceSelect.appendChild(opt);
            }
        });
    } catch (err) {
        console.warn("Could not load drawing list:", err);
    }
}

// Upload custom PDF with visual confirmation and dropdown selection
async function uploadFile(file) {
    if (!file || !file.name.toLowerCase().endsWith(".pdf")) {
        alert("Please select a valid PDF drawing file.");
        return;
    }

    const formData = new FormData();
    formData.append("file", file);

    elements.engineStatus.textContent = "Uploading PDF...";
    elements.fileDisplay.classList.remove("hidden");
    elements.activeFilename.textContent = `Uploading ${file.name}...`;

    try {
        const res = await fetch("/api/upload", {
            method: "POST",
            body: formData
        });
        if (!res.ok) {
            let errMsg = "Upload failed";
            try {
                const errBody = await res.json();
                if (errBody.detail) errMsg = errBody.detail;
            } catch (_) {}
            throw new Error(errMsg);
        }
        const data = await res.json();

        state.activePdfPath = data.saved_path;
        state.activeFilename = data.filename;

        // Add or update uploaded option at top of dropdown
        let uploadOpt = elements.sourceSelect.querySelector("option[data-uploaded='true']");
        if (!uploadOpt) {
            uploadOpt = document.createElement("option");
            uploadOpt.setAttribute("data-uploaded", "true");
            elements.sourceSelect.prepend(uploadOpt);
        }
        uploadOpt.value = data.saved_path;
        const sizeMb = (data.size_bytes / (1024 * 1024)).toFixed(2);
        uploadOpt.textContent = `Uploaded: ${data.filename} (${sizeMb} MB)`;
        uploadOpt.selected = true;

        elements.sourceSelect.value = data.saved_path;
        elements.activeFilename.innerHTML = `<span class="icon-inline text-success">${getSvgIcon('check-circle', 15)}</span> <b>Ready:</b> ${data.filename} (${sizeMb} MB)`;
        elements.fileDisplay.classList.remove("hidden");
        elements.engineStatus.textContent = "PDF Ready for Audit";
    } catch (err) {
        alert("Upload error: " + err.message);
        elements.activeFilename.textContent = "Upload Failed";
        elements.engineStatus.textContent = "Upload Failed";
    }
}

// Start Audit Job
async function startDrawingAudit() {
    elements.btnRunAudit.disabled = true;
    elements.btnDownloadPdf.disabled = true;
    if (elements.btnDownloadBcf) elements.btnDownloadBcf.disabled = true;
    if (elements.btnExportCsv) elements.btnExportCsv.disabled = true;
    if (elements.btnExportJson) elements.btnExportJson.disabled = true;
    if (elements.btnDownloadRfisMd) elements.btnDownloadRfisMd.disabled = true;
    if (elements.btnDownloadRfisJson) elements.btnDownloadRfisJson.disabled = true;
    elements.progressContainer.classList.remove("hidden");
    updateProgress(5, "Preparing CAD drawing set...");

    try {
        const selectedSource = elements.sourceSelect.value;
        let pdfPath = null;

        if (selectedSource === "synthetic") {
            updateProgress(10, "Generating multi-sheet CAD vector package...");
            const genRes = await fetch("/api/generate-synthetic", { method: "POST" });
            const genData = await genRes.json();
            pdfPath = genData.pdf_path;
            state.activePdfPath = pdfPath;
            state.activeFilename = genData.filename;
        } else {
            pdfPath = selectedSource;
            state.activePdfPath = pdfPath;
            const selectedOpt = elements.sourceSelect.selectedOptions[0];
            state.activeFilename = selectedOpt ? selectedOpt.textContent : "Custom PDF";
        }

        // Trigger audit job
        updateProgress(15, "Starting background audit worker...");
        const auditRes = await fetch("/api/audit", {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                ...getAuthHeaders(),
            },
            body: JSON.stringify({
                pdf_path: pdfPath,
                graph_backend: state.graphBackend
            })
        });

        if (!auditRes.ok) throw new Error("Failed to start audit job");
        const auditData = await auditRes.json();
        
        state.currentJobId = auditData.job_id;
        localStorage.setItem("blueprintaudit_job_id", state.currentJobId);

        // Start polling status
        pollJobStatus(state.currentJobId);

    } catch (err) {
        alert("Error starting audit: " + err.message);
        elements.btnRunAudit.disabled = false;
        elements.progressContainer.classList.add("hidden");
    }
}

// Poll Job Status and Logs
function pollJobStatus(jobId) {
    if (state.pollingInterval) clearInterval(state.pollingInterval);

    state.pollingInterval = setInterval(async () => {
        try {
            const res = await fetch(`/api/status/${jobId}`);
            if (!res.ok) throw new Error("Status check failed");
            const data = await res.json();

            updateProgress(data.progress, data.step);

            // Ingest and render live logs
            if (data.logs && data.logs.length > state.logs.length) {
                const newLogs = data.logs.slice(state.logs.length);
                appendLogLines(newLogs);
            }

            if (data.status === "completed") {
                clearInterval(state.pollingInterval);
                finishAudit(data);
            } else if (data.status === "failed") {
                clearInterval(state.pollingInterval);
                alert("Audit failed: " + (data.error || "Unknown error"));
                elements.btnRunAudit.disabled = false;
                elements.progressContainer.classList.add("hidden");
            }
        } catch (err) {
            console.error("Polling error:", err);
        }
    }, 700);
}

// Restore existing completed job
async function checkExistingJob(jobId) {
    try {
        const res = await fetch(`/api/status/${jobId}`);
        if (!res.ok) return;
        const data = await res.json();

        if (data.logs && data.logs.length > 0) {
            appendLogLines(data.logs);
        }

        if (data.status === "completed") {
            finishAudit(data);
        }
    } catch (e) {
        console.warn("Could not restore previous job", e);
    }
}

function updateProgress(percent, stepText) {
    elements.progressBarFill.style.width = `${percent}%`;
    elements.progressPercentage.textContent = `${percent}%`;
    elements.progressStepText.textContent = stepText || "Processing...";
}

// Handle completed audit
function finishAudit(data) {
    elements.btnRunAudit.disabled = false;
    elements.btnDownloadPdf.disabled = false;
    if (elements.btnDownloadBcf) elements.btnDownloadBcf.disabled = false;
    if (elements.btnExportCsv) elements.btnExportCsv.disabled = false;
    if (elements.btnExportJson) elements.btnExportJson.disabled = false;
    elements.progressContainer.classList.add("hidden");
    elements.engineStatus.textContent = "Audit Completed";

    state.report = data.report;
    state.graphData = data.graph_data;
    state.pageCount = data.page_count || 4;
    state.sheetLabels = data.sheet_labels || [];

    // Update KPIs
    elements.kpiSheets.textContent = state.report.total_sheets;
    elements.kpiErrors.textContent = state.report.summary.errors || 0;
    elements.kpiWarnings.textContent = state.report.summary.warnings || 0;
    
    if (state.graphData && state.graphData.nodes) {
        elements.kpiNodes.textContent = state.graphData.nodes.length;
        elements.kpiEdges.textContent = `${state.graphData.edges.length} Relationships`;
    }

    elements.tabFindingsCount.textContent = state.report.findings.length;

    // Render Findings
    renderFindings();

    // Render Knowledge Graph
    renderNetworkGraph(state.graphData);

    // Update Page Selector & Preview
    populatePageSelector(state.pageCount, state.sheetLabels);
    updatePreviewImage();

    // Fetch AIA G716 RFIs
    fetchJobRfis(data.job_id);

    // Fetch Executive Risk Brief
    fetchExecutiveRiskBrief(data.job_id);
}

// Render Findings Cards with filter
function renderFindings() {
    if (!state.report || !state.report.findings) return;

    const filter = state.activeFilter;
    const findings = state.report.findings.filter(f => {
        if (filter === "all") return true;
        if (filter === "ERROR" || filter === "WARNING") return f.severity === filter;
        return f.category === filter;
    });

    elements.findingsCounter.textContent = `Showing ${findings.length} of ${state.report.findings.length} findings`;
    elements.findingsList.innerHTML = "";

    if (findings.length === 0) {
        elements.findingsList.innerHTML = `
            <div class="empty-state">
                <div class="empty-icon text-success">${getSvgIcon('check-circle', 44)}</div>
                <h3>No Discrepancies Under Filter</h3>
                <p>All audited elements under this category are valid and verified.</p>
            </div>
        `;
        return;
    }

    findings.forEach(f => {
        const isError = f.severity === "ERROR";
        const badgeClass = isError ? "badge-error" : "badge-warning";
        const badgeIcon = isError ? getSvgIcon('alert-circle', 13) : getSvgIcon('alert-triangle', 13);

        const card = document.createElement("div");
        card.className = "finding-card";
        card.innerHTML = `
            <div class="finding-header">
                <span class="badge ${badgeClass}">
                    ${badgeIcon}
                    <span>${f.severity}</span>
                </span>
                <span class="finding-meta">
                    ID: <b>${escapeHtml(f.id)}</b> | Sheet: <b>${escapeHtml(f.sheet_number)}</b> (Page ${f.page_index + 1}) | Rule: <b>${escapeHtml(f.category)}</b>
                </span>
            </div>
            <div class="finding-msg">${escapeHtml(f.message)}</div>
            <div class="finding-fix">
                <span class="fix-icon-wrap">${getSvgIcon('wrench', 15)}</span>
                <div class="fix-content">
                    <b>Actionable Fix:</b> ${escapeHtml(f.suggested_fix)}
                </div>
            </div>
        `;
        elements.findingsList.appendChild(card);
    });
}

// Render Interactive Network Graph with Vis.js (ConTech Palette)
function renderNetworkGraph(graphData) {
    if (!graphData || !graphData.nodes || !window.vis) return;

    const container = elements.networkContainer;
    container.innerHTML = "";

    const nodes = new vis.DataSet(graphData.nodes.map(n => ({
        id: n.id,
        label: n.label,
        title: n.title,
        color: {
            background: n.color || "#214197",
            border: "#101828",
            highlight: { background: "#ff5900", border: "#101828" }
        },
        font: { color: "#101828", size: 12, face: "Inter", strokeWidth: 2, strokeColor: "#ffffff" },
        shape: n.group === "Sheet" ? "box" : "dot",
        size: n.group === "Sheet" ? 22 : 14,
        borderWidth: 1.5
    })));

    const edges = new vis.DataSet(graphData.edges.map(e => ({
        from: e.from,
        to: e.to,
        label: e.label,
        arrows: "to",
        color: { color: "rgba(16, 24, 40, 0.3)", highlight: "#ff5900" },
        font: { color: "#475467", size: 9, align: "middle", strokeWidth: 2, strokeColor: "#ffffff" },
        smooth: { type: "continuous" }
    })));

    const data = { nodes, edges };
    const options = {
        physics: {
            barnesHut: {
                gravitationalConstant: -3500,
                centralGravity: 0.3,
                springLength: 95,
                springConstant: 0.04
            },
            maxVelocity: 50,
            solver: "barnesHut"
        },
        interaction: {
            hover: true,
            tooltipDelay: 100,
            navigationButtons: false,
            zoomView: true
        }
    };

    state.networkInstance = new vis.Network(container, data, options);
}

// Populate Page Selector Dropdown dynamically from extracted sheet labels
function populatePageSelector(count, sheetLabels = []) {
    elements.previewSheetSelect.innerHTML = "";
    const labelMap = new Map();
    if (Array.isArray(sheetLabels)) {
        sheetLabels.forEach(s => {
            if (s && s.page) {
                labelMap.set(s.page, `${s.sheet_number} — ${s.title || "Drawing Sheet"}`);
            }
        });
    }

    const defaultPage = count >= 2 ? 2 : 1;
    state.currentPage = defaultPage;

    for (let i = 1; i <= count; i++) {
        const opt = document.createElement("option");
        opt.value = i;
        const label = labelMap.get(i);
        opt.textContent = label ? `Page ${i} (${label})` : `Page ${i}`;
        if (i === defaultPage) opt.selected = true;
        elements.previewSheetSelect.appendChild(opt);
    }
}

// Update Page Preview Image
function updatePreviewImage() {
    if (!state.currentJobId) return;

    const pageNum = state.currentPage;
    const url = `/api/preview/${state.currentJobId}/${pageNum}`;

    elements.previewImage.src = url;
    elements.previewImage.classList.remove("hidden");
    elements.previewEmpty.classList.add("hidden");

    elements.previewImage.onerror = () => {
        elements.previewImage.classList.add("hidden");
        elements.previewEmpty.classList.remove("hidden");
    };
}

// Fetch Executive Risk Brief from Gemini with live log tracing
async function fetchExecutiveRiskBrief(jobId) {
    try {
        elements.riskBriefContent.innerHTML = `<p class="placeholder-text"><span class="icon-inline">${getSvgIcon('loader', 16)}</span> Gemini Flash cascade synthesizing pre-construction risk brief...</p>`;
        
        // Concurrently poll logs while synthesis is running
        const logPollInterval = setInterval(async () => {
            try {
                const lRes = await fetch(`/api/logs/${jobId}`);
                if (lRes.ok) {
                    const lData = await lRes.json();
                    if (lData.logs && lData.logs.length > state.logs.length) {
                        const newLogs = lData.logs.slice(state.logs.length);
                        appendLogLines(newLogs);
                    }
                }
            } catch (e) {}
        }, 500);

        const res = await fetch(`/api/executive-summary/${jobId}`, {
            headers: getAuthHeaders()
        });
        clearInterval(logPollInterval);

        // Fetch final logs after completion
        try {
            const finalLRes = await fetch(`/api/logs/${jobId}`);
            if (finalLRes.ok) {
                const finalLData = await finalLRes.json();
                if (finalLData.logs && finalLData.logs.length > state.logs.length) {
                    appendLogLines(finalLData.logs.slice(state.logs.length));
                }
            }
        } catch (e) {}

        if (!res.ok) throw new Error("Failed to fetch risk brief");
        const data = await res.json();

        // Convert basic bold markdown safely after HTML escaping
        const formatted = data.executive_summary
            .split("\n\n")
            .map(para => {
                const safe = escapeHtml(para).replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>");
                return `<p style="margin-bottom:14px; line-height: 1.6;">${safe}</p>`;
            })
            .join("");

        elements.riskBriefContent.innerHTML = formatted;
    } catch (err) {
        elements.riskBriefContent.innerHTML = `<p class="placeholder-text" style="color:var(--error-color);">Could not generate AI summary: ${err.message}</p>`;
    }
}

// Append new logs to state and both terminal views
function appendLogLines(newLogs) {
    if (!newLogs || newLogs.length === 0) return;

    newLogs.forEach(raw => {
        state.logs.push(raw);
        renderLogLineToContainer(raw, elements.consoleDrawerBody);
        renderLogLineToContainer(raw, elements.fullTerminalContainer);
    });

    if (elements.tabLogsCount) {
        elements.tabLogsCount.textContent = state.logs.length;
    }

    if (state.autoscroll) {
        if (elements.consoleDrawerBody) {
            elements.consoleDrawerBody.scrollTop = elements.consoleDrawerBody.scrollHeight;
        }
        if (elements.fullTerminalContainer) {
            elements.fullTerminalContainer.scrollTop = elements.fullTerminalContainer.scrollHeight;
        }
    }
}

function renderLogLineToContainer(lineText, container) {
    if (!container) return;
    const lineElem = document.createElement("div");
    lineElem.className = "terminal-line";

    if (lineText.includes("Gemini AI")) {
        lineElem.classList.add("ai");
    } else if (lineText.includes("ConTech Audit") || lineText.includes("Audit Engine")) {
        lineElem.classList.add("audit");
    } else if (lineText.includes("Spatial Parser") || lineText.includes("Schedule Parser")) {
        lineElem.classList.add("parser");
    }

    if (lineText.includes("SUCCESS")) {
        lineElem.classList.add("succ");
    } else if (lineText.includes("WARNING")) {
        lineElem.classList.add("warn");
    } else if (lineText.includes("ERROR")) {
        lineElem.classList.add("err");
    }

    lineElem.textContent = lineText;
    container.appendChild(lineElem);
}

function renderFilteredTabLogs() {
    if (!elements.fullTerminalContainer) return;
    elements.fullTerminalContainer.innerHTML = "";

    const filter = state.logFilter;
    const filtered = state.logs.filter(line => {
        if (filter === "all") return true;
        if (filter === "gemini") return line.includes("Gemini AI");
        if (filter === "audit") return line.includes("ConTech Audit") || line.includes("Audit Engine");
        if (filter === "parser") return line.includes("Spatial Parser") || line.includes("Schedule Parser");
        return true;
    });

    if (filtered.length === 0) {
        elements.fullTerminalContainer.innerHTML = '<div class="terminal-line system-welcome">[System] No log entries match the selected filter.</div>';
        return;
    }

    filtered.forEach(line => renderLogLineToContainer(line, elements.fullTerminalContainer));

    if (state.autoscroll) {
        elements.fullTerminalContainer.scrollTop = elements.fullTerminalContainer.scrollHeight;
    }
}

// Fetch AIA Document G716 RFIs
async function fetchJobRfis(jobId) {
    if (!elements.rfisList) return;
    try {
        const res = await fetch(`/api/rfis/${jobId}`);
        if (!res.ok) throw new Error("Failed to load RFI drafts");
        const data = await res.json();
        state.rfis = data.rfis || [];

        if (elements.tabRfisCount) {
            elements.tabRfisCount.textContent = state.rfis.length;
        }
        if (elements.rfisCounter) {
            elements.rfisCounter.textContent = `${state.rfis.length} AIA G716 RFIs generated`;
        }

        const hasRfis = state.rfis.length > 0;
        if (elements.btnDownloadRfisMd) elements.btnDownloadRfisMd.disabled = !hasRfis;
        if (elements.btnDownloadRfisJson) elements.btnDownloadRfisJson.disabled = !hasRfis;

        renderRfis();
    } catch (err) {
        console.warn("Could not load RFI drafts:", err);
    }
}

function renderRfis() {
    if (!elements.rfisList) return;
    elements.rfisList.innerHTML = "";

    if (!state.rfis || state.rfis.length === 0) {
        elements.rfisList.innerHTML = `
            <div class="empty-state">
                <div class="empty-icon text-success">${getSvgIcon('check-circle', 44)}</div>
                <h3>No RFIs Needed</h3>
                <p>No drawing discrepancies were flagged that require an AIA G716 RFI.</p>
            </div>
        `;
        return;
    }

    state.rfis.forEach((rfi, idx) => {
        const card = document.createElement("div");
        card.className = "rfi-card";
        card.innerHTML = `
            <div class="rfi-header">
                <div class="rfi-title-group">
                    <span class="rfi-number-badge">${escapeHtml(rfi.rfi_number)}</span>
                    <span class="rfi-subject">${escapeHtml(rfi.subject)}</span>
                </div>
                <button type="button" class="btn-sm btn-copy-rfi" data-rfi-idx="${idx}">Copy RFI</button>
            </div>
            <pre class="rfi-body">${escapeHtml(rfi.body)}</pre>
        `;
        const copyBtn = card.querySelector(".btn-copy-rfi");
        if (copyBtn) {
            copyBtn.addEventListener("click", async () => {
                const text = `${rfi.rfi_number}: ${rfi.subject}\n\n${rfi.body}`;
                try {
                    await navigator.clipboard.writeText(text);
                    copyBtn.textContent = "Copied!";
                    setTimeout(() => { copyBtn.textContent = "Copy RFI"; }, 1500);
                } catch (_) {
                    copyBtn.textContent = "Copy failed";
                }
            });
        }
        elements.rfisList.appendChild(card);
    });
}

function downloadAllRfisMarkdown() {
    if (!state.rfis || state.rfis.length === 0) return;
    const lines = [
        `# AIA Document G716 RFI Package — ${state.activeFilename || "Drawing Audit"}`,
        "",
    ];
    state.rfis.forEach(rfi => {
        lines.push(`## ${rfi.rfi_number}: ${rfi.subject}`);
        lines.push(`- **Source Sheet:** ${rfi.source_sheet}`);
        lines.push(`- **Category:** ${rfi.category}`);
        lines.push(`- **Status:** ${rfi.status}`);
        lines.push("");
        lines.push("```text");
        lines.push(rfi.body);
        lines.push("```");
        lines.push("");
    });
    const blob = new Blob([lines.join("\n")], { type: "text/markdown;charset=utf-8" });
    triggerBlobDownload(blob, "BlueprintAudit_AIA_G716_RFIs.md");
}

function triggerBlobDownload(blob, filename) {
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
}

function escapeHtml(text) {
    if (!text) return "";
    return text
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#039;");
}
