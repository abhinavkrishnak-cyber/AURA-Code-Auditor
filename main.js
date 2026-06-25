// ==========================================================================
// AURA WEB INTERACTION CONTROLLER (UPGRADED ENTERPRISE VERSION)
// ==========================================================================

let editor = null;
let currentMarkers = [];
let activeReviewIssues = [];

const CODE_TEMPLATES = {
    python: `password = "admin12345"
import os
os.system("echo " + input())
eval("2+2")
print(10/0)
`,
    javascript: `// AURA Sample JavaScript Code containing common code smell items

// Bug 1: Hardcoded credentials (Security)
const jwtToken = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9";

function processPayment(amount, details) {
    if (amount == "100") {
        console.log("Discount tier hit");
    }
    
    var processed = false;
    
    let calculator = eval("details.formula");
    
    document.getElementById("status").innerHTML = "Processed payment: " + details.name;
    
    return processed;
}

localStorage.setItem("user_token", jwtToken);
`,
    java: `package com.aura.reviewer;

import java.io.FileInputStream;
import java.io.IOException;

public class MyProcessor {
    private static final String APP_TOKEN = "xyz_auth_secret_9988";

    public void processData(String inputPath, String code) {
        System.out.println("Processing data output starts...");

        if (code == "FAST_MODE") {
            runBuffered(inputPath);
        }
    }

    private void runBuffered(String path) {
        try {
            FileInputStream fis = new FileInputStream(path);
            int data = fis.read();
        } catch (IOException e) {
        }
    }
}
`,
    cpp: `#include <iostream>
#include <cstring>

using namespace std;

void logSession(char* username) {
    char buffer[16];
    gets(buffer);
    strcpy(buffer, username);
}

void allocateMemory() {
    int* array = new int[50];
    double* d_ptr = (double*)array;
}
`
};

const LANGUAGE_CONFIGS = {
    python: { mode: 'python', ext: 'main.py' },
    javascript: { mode: 'javascript', ext: 'index.js' },
    java: { mode: 'text/x-java', ext: 'Main.java' },
    cpp: { mode: 'text/x-c++src', ext: 'main.cpp' }
};

document.addEventListener("DOMContentLoaded", () => {
    const path = window.location.pathname;
    
    if (path === "/" || path === "") {
        initReviewerPage();
    } else if (path === "/dashboard" || path.includes("/dashboard")) {
        initDashboardPage();
    }
});

// ==========================================
// CODE REVIEWER PAGE LOGIC
// ==========================================
function initReviewerPage() {
    // Bind Tab Switching
    const tabEditorBtn = document.getElementById("tab-editor-btn");
    const tabRepoBtn = document.getElementById("tab-repo-btn");
    const editorTabContent = document.getElementById("editor-tab-content");
    const repoTabContent = document.getElementById("repo-tab-content");

    if (tabEditorBtn && tabRepoBtn) {
        tabEditorBtn.addEventListener("click", () => {
            tabEditorBtn.classList.add("active");
            tabRepoBtn.classList.remove("active");
            editorTabContent.classList.add("active");
            repoTabContent.classList.remove("active");
            clearAllLintHighlighting();
            resetResultsPanel();
        });

        tabRepoBtn.addEventListener("click", () => {
            tabRepoBtn.classList.add("active");
            tabEditorBtn.classList.remove("active");
            repoTabContent.classList.add("active");
            editorTabContent.classList.remove("active");
            clearAllLintHighlighting();
            resetResultsPanel();
        });
    }

    const editorTextarea = document.getElementById("code-editor");
    if (!editorTextarea) return;

    editor = CodeMirror.fromTextArea(editorTextarea, {
        lineNumbers: true,
        theme: "material-darker",
        mode: "python",
        matchBrackets: true,
        indentUnit: 4,
        tabSize: 4,
        lineWrapping: true
    });

    editor.setValue(CODE_TEMPLATES.python);

    const langSelect = document.getElementById("language-select");
    const fileInput = document.getElementById("filename-input");
    const analyzeBtn = document.getElementById("analyze-btn");
    const resetBtn = document.getElementById("reset-btn");
    const copyBtn = document.getElementById("copy-btn");
    const analyzeRepoBtn = document.getElementById("analyze-repo-btn");
    
    langSelect.addEventListener("change", () => {
        const lang = langSelect.value;
        const config = LANGUAGE_CONFIGS[lang];
        editor.setOption("mode", config.mode);
        fileInput.value = config.ext;
        
        if (CODE_TEMPLATES[lang]) {
            editor.setValue(CODE_TEMPLATES[lang]);
            clearAllLintHighlighting();
            resetResultsPanel();
        }
    });

    resetBtn.addEventListener("click", () => {
        editor.setValue("");
        clearAllLintHighlighting();
        resetResultsPanel();
    });

    copyBtn.addEventListener("click", () => {
        const code = editor.getValue();
        if (!code) return;
        
        navigator.clipboard.writeText(code).then(() => {
            const originalHTML = copyBtn.innerHTML;
            copyBtn.innerHTML = `<i class="fa-solid fa-check" style="color: var(--color-success)"></i> Copied!`;
            setTimeout(() => {
                copyBtn.innerHTML = originalHTML;
            }, 2000);
        });
    });

    analyzeBtn.addEventListener("click", () => {
        runCodeReview();
    });

    if (analyzeRepoBtn) {
        analyzeRepoBtn.addEventListener("click", () => {
            runRepositoryReview();
        });
    }

    // Close Remediation Panel Handler
    const closeFixBtn = document.getElementById("close-fix-panel-btn");
    if (closeFixBtn) {
        closeFixBtn.addEventListener("click", (e) => {
            e.stopPropagation();
            document.getElementById("ai-fix-panel").classList.add("hidden");
            const selectedItem = document.querySelector(".finding-item.selected");
            if (selectedItem) selectedItem.classList.remove("selected");
        });
    }

    setupFindingsFilters();
}

function runCodeReview() {
    const code = editor.getValue().trim();
    const language = document.getElementById("language-select").value;
    const filename = document.getElementById("filename-input").value.trim();

    if (!code) {
        alert("Please paste or type some source code first.");
        return;
    }

    clearAllLintHighlighting();
    document.getElementById("ai-fix-panel").classList.add("hidden");

    const emptyState = document.getElementById("results-empty-state");
    const loadingState = document.getElementById("results-loading-state");
    const contentState = document.getElementById("results-content-state");
    const statusText = document.getElementById("loading-status-text");

    emptyState.classList.add("hidden");
    contentState.classList.add("hidden");
    loadingState.classList.remove("hidden");

    const loadingStages = [
        "Analyzing lexical syntax structure...",
        "Executing modular AST rule checks...",
        "Evaluating variables scope boundaries...",
        "Validating SQL and Command Injection paths...",
        "Computing performance indices...",
        "Finalizing review scores matrix..."
    ];
    let stageIdx = 0;
    statusText.innerText = loadingStages[0];
    
    const loadingInterval = setInterval(() => {
        stageIdx = (stageIdx + 1) % loadingStages.length;
        statusText.innerText = loadingStages[stageIdx];
    }, 400);

    fetch("/api/review", {
        method: "POST",
        headers: {
            "Content-Type": "application/json"
        },
        body: JSON.stringify({ code, language, filename })
    })
    .then(response => {
        clearInterval(loadingInterval);
        if (!response.ok) throw new Error("Review response failed with status " + response.status);
        return response.json();
    })
    .then(data => {
        loadingState.classList.add("hidden");
        contentState.classList.remove("hidden");
        displayReviewResults(data);
    })
    .catch(err => {
        clearInterval(loadingInterval);
        loadingState.classList.add("hidden");
        emptyState.classList.remove("hidden");
        alert("Analysis Error: " + err.message);
    });
}

function runRepositoryReview() {
    const pathInput = document.getElementById("repo-path-input");
    const path = pathInput ? pathInput.value.trim() : "";

    if (!path) {
        alert("Please specify a target directory path or valid Git URL.");
        return;
    }

    clearAllLintHighlighting();
    document.getElementById("ai-fix-panel").classList.add("hidden");

    const emptyState = document.getElementById("results-empty-state");
    const loadingState = document.getElementById("results-loading-state");
    const contentState = document.getElementById("results-content-state");
    const statusText = document.getElementById("loading-status-text");

    emptyState.classList.add("hidden");
    contentState.classList.add("hidden");
    loadingState.classList.remove("hidden");

    const loadingStages = [
        "Connecting to local target folder / cloning remote URL...",
        "Traversing directory layouts and finding source files...",
        "Running lexical scanners across file paths...",
        "Executing AST complexity and compliance filters...",
        "Calculating SEI Maintainability index matrices...",
        "Structuring final compliance report dashboards..."
    ];
    let stageIdx = 0;
    statusText.innerText = loadingStages[0];
    
    const loadingInterval = setInterval(() => {
        stageIdx = (stageIdx + 1) % loadingStages.length;
        statusText.innerText = loadingStages[stageIdx];
    }, 600);

    fetch("/api/scan-repo", {
        method: "POST",
        headers: {
            "Content-Type": "application/json"
        },
        body: JSON.stringify({ path })
    })
    .then(response => {
        clearInterval(loadingInterval);
        if (!response.ok) {
            return response.json().then(json => {
                throw new Error(json.error || "Repository audit run failed.");
            });
        }
        return response.json();
    })
    .then(data => {
        loadingState.classList.add("hidden");
        contentState.classList.remove("hidden");
        displayReviewResults(data);
    })
    .catch(err => {
        clearInterval(loadingInterval);
        loadingState.classList.add("hidden");
        emptyState.classList.remove("hidden");
        alert("Scan Error: " + err.message);
    });
}

function displayReviewResults(data) {
    // 1. Update overall score and risk rating banner
    animateOverallScore(data.overall_score);
    
    const riskLabel = document.getElementById("risk-rating-value");
    if (riskLabel) {
        riskLabel.innerText = data.risk_rating;
        riskLabel.style.color = "";
        
        if (data.risk_rating === 'Low Risk') {
            riskLabel.style.color = "#10b981"; // success green
        } else if (data.risk_rating === 'Moderate Risk') {
            riskLabel.style.color = "#f59e0b"; // warning amber
        } else if (data.risk_rating === 'High Risk') {
            riskLabel.style.color = "#f97316"; // orange
        } else {
            riskLabel.style.color = "#ef4444"; // error red
        }
    }

    const riskMeterBar = document.getElementById("risk-meter-bar");
    if (riskMeterBar) {
        riskMeterBar.style.width = `${data.overall_score}%`;
    }

    // 2. Update new metrics tiles
    const techDebtLabel = document.getElementById("tech-debt-value");
    if (techDebtLabel) techDebtLabel.innerText = data.tech_debt_str;
    
    const complexityLabel = document.getElementById("complexity-value");
    if (complexityLabel) {
        complexityLabel.innerText = data.complexity_rating || "Medium";
    }
    
    const readabilityLabel = document.getElementById("readability-value");
    if (readabilityLabel) {
        readabilityLabel.innerText = data.readability_score ? `${data.readability_score}%` : "--";
    }

    // 3. Update multi-dimension radial score charts
    animateRadialScore("security", data.security_score);
    animateRadialScore("quality", data.quality_score);
    animateRadialScore("maintainability", data.maintainability_score);
    animateRadialScore("performance", data.performance_score);

    // 4. Update stats boxes
    document.getElementById("error-count").innerText = data.errors_count;
    document.getElementById("warning-count").innerText = data.warnings_count;
    document.getElementById("suggestion-count").innerText = data.suggestions_count;

    // 5. Update scan engines label
    const toolsUsedStr = data.tools_used ? data.tools_used.join(", ") : "AURA Heuristics & Metrics Engine";
    document.getElementById("engines-list").innerText = toolsUsedStr || "AURA Heuristics";

    // 6. Update download buttons href target URLs
    const pdfBtn = document.getElementById("download-pdf-btn");
    if (pdfBtn) pdfBtn.href = `/api/download-pdf/${data.scan_id}`;

    const excelBtn = document.getElementById("download-excel-btn");
    if (excelBtn) excelBtn.href = `/api/download-excel/${data.scan_id}`;

    const jsonBtn = document.getElementById("download-json-btn");
    if (jsonBtn) jsonBtn.href = `/api/download-json/${data.scan_id}`;

    const htmlBtn = document.getElementById("download-html-btn");
    if (htmlBtn) htmlBtn.href = `/api/download-html/${data.scan_id}`;

    // 7. Update Executive Recommendation Banner
    const verdictBox = document.getElementById("executive-verdict-box");
    const verdictBadge = document.getElementById("verdict-badge");
    const verdictDesc = document.getElementById("verdict-description");
    if (verdictBox && verdictBadge && verdictDesc) {
        verdictBox.classList.remove("hidden", "approved", "review", "blocked");
        verdictBadge.innerText = data.executive_recommendation;
        
        if (data.executive_recommendation === 'Approved for Production') {
            verdictBox.classList.add("approved");
            verdictDesc.innerText = "Verified secure build. Ready for staging/production release.";
        } else if (data.executive_recommendation === 'Requires Review') {
            verdictBox.classList.add("review");
            verdictDesc.innerText = "Action required: Peer review and warning remediation requested.";
        } else {
            verdictBox.classList.add("blocked");
            verdictDesc.innerText = "Action required: Fix all critical security items before merging.";
        }
        verdictBox.classList.remove("hidden");
    }

    // 8. Update Repository Summary Card
    const repoCard = document.getElementById("repo-summary-card");
    if (repoCard) {
        const isRepoScan = !!data.total_files;
        if (isRepoScan) {
            repoCard.classList.remove("hidden");
            document.getElementById("summary-files-val").innerText = data.total_files;
            document.getElementById("summary-loc-val").innerText = data.total_loc;
            document.getElementById("summary-vuls-val").innerText = data.vulnerabilities_found !== undefined ? data.vulnerabilities_found : (data.issues || []).filter(x => x.category === 'Security').length;
            document.getElementById("summary-critical-val").innerText = data.critical_findings !== undefined ? data.critical_findings : (data.issues || []).filter(x => x.severity === 'Critical').length;
            document.getElementById("summary-compliance-val").innerText = data.compliance_status || "Compliant";
            
            const compVal = document.getElementById("summary-compliance-val");
            compVal.style.color = (data.compliance_status === 'Compliant') ? "var(--color-success)" : (data.compliance_status === 'Warning' ? "var(--color-warning)" : "var(--color-error)");
        } else {
            repoCard.classList.add("hidden");
        }
    }

    // 9. Update Detailed Compliance Metrics Score Breakdown
    const mi = data.maintainability_index !== undefined ? data.maintainability_index : data.maintainability_score;
    const ri = data.readability_index !== undefined ? data.readability_index : data.readability_score;
    const td = data.technical_debt_score !== undefined ? data.technical_debt_score : 100;
    const risk = data.risk_score !== undefined ? data.risk_score : (100 - data.overall_score);
    const sc = data.security_compliance_score !== undefined ? data.security_compliance_score : data.security_score;

    const metricsMap = { mi, ri, td, risk, sc };
    Object.entries(metricsMap).forEach(([key, val]) => {
        const bar = document.getElementById(`metric-progress-${key}`);
        const text = document.getElementById(`metric-val-${key}`);
        if (bar) bar.style.width = `${val}%`;
        if (text) text.innerText = `${val}%`;
    });

    // 10. Update Compliance Standards Checklist
    const issuesList = data.issues || [];
    const hasCriticalInjection = issuesList.some(x => x.category === 'Security' && x.severity === 'Critical' && x.message.toLowerCase().includes('injection'));
    const hasExposedSecrets = issuesList.some(x => x.category === 'Security' && (x.message.toLowerCase().includes('secret') || x.message.toLowerCase().includes('password') || x.message.toLowerCase().includes('credential') || x.message.toLowerCase().includes('token')));
    const hasStandardsViolations = issuesList.some(x => x.category === 'Error' || (x.category === 'Warning' && x.severity === 'High'));

    const updateChecklistItem = (type, status, desc) => {
        const iconEl = document.getElementById(`check-icon-${type}`);
        const descEl = document.getElementById(`check-desc-${type}`);
        if (!iconEl || !descEl) return;
        
        iconEl.className = `checklist-icon ${status}`;
        descEl.innerText = desc;
        
        if (status === 'compliant') {
            iconEl.innerHTML = `<i class="fa-solid fa-circle-check"></i>`;
        } else if (status === 'non-compliant') {
            iconEl.innerHTML = `<i class="fa-solid fa-circle-xmark"></i>`;
        } else if (status === 'warning') {
            iconEl.innerHTML = `<i class="fa-solid fa-triangle-exclamation"></i>`;
        } else {
            iconEl.innerHTML = `<i class="fa-solid fa-circle-question" style="color: var(--text-muted);"></i>`;
            iconEl.className = `checklist-icon`;
        }
    };

    updateChecklistItem('owasp', hasCriticalInjection ? 'non-compliant' : 'compliant', 
        hasCriticalInjection ? 'Critical Injection vector detected (OWASP A03:2021)' : 'No critical injection issues detected.');
    updateChecklistItem('cwe', hasExposedSecrets ? 'non-compliant' : 'compliant', 
        hasExposedSecrets ? 'Exposed credentials or hardcoded keys flagged' : 'No credential exposure identified.');
    updateChecklistItem('standards', hasStandardsViolations ? 'warning' : 'compliant', 
        hasStandardsViolations ? 'Syntactic code errors or severe quality concerns exist' : 'Code aligns with secure standards guidelines.');

    // 11. Update Scan Metadata
    document.getElementById("meta-val-version").innerText = data.analyzer_version || "v2.4.0";
    document.getElementById("meta-val-duration").innerText = `${data.scan_duration || "0.0"}s`;
    document.getElementById("meta-val-timestamp").innerText = data.audit_timestamp || "--";
    document.getElementById("meta-val-rules").innerText = `${data.rules_executed || "45"} Rules`;

    // 12. Display finding cards list
    activeReviewIssues = data.issues || [];
    renderFindings(activeReviewIssues);

    // 13. Inject editor lint markers if editor exists and has contents
    if (editor && document.getElementById("editor-tab-content").classList.contains("active")) {
        activeReviewIssues.forEach(issue => {
            const lineNum = issue.line - 1;
            if (lineNum >= 0 && lineNum < editor.lineCount()) {
                let className = "line-warning-marker";
                const severity = issue.severity;
                
                if (severity === 'Critical') className = "line-security-marker";
                else if (severity === 'High') className = "line-error-marker";
                else if (severity === 'Medium') className = "line-warning-marker";
                else className = "line-suggestion-marker";
                
                editor.addLineClass(lineNum, 'background', className);
                currentMarkers.push({ line: lineNum, cssClass: className });
            }
        });
    }
}

function renderFindings(issues) {
    const findingsList = document.getElementById("findings-list");
    findingsList.innerHTML = "";

    document.getElementById("count-all").innerText = issues.length;
    document.getElementById("count-error").innerText = issues.filter(x => x.category === "Error" || x.severity === "High").length;
    document.getElementById("count-warning").innerText = issues.filter(x => x.category === "Warning" || x.severity === "Medium").length;
    document.getElementById("count-security").innerText = issues.filter(x => x.category === "Security").length;

    if (issues.length === 0) {
        findingsList.innerHTML = `
            <div style="text-align: center; padding: 30px; color: var(--text-muted);">
                <i class="fa-solid fa-circle-check" style="font-size: 32px; color: var(--color-success); margin-bottom: 10px;"></i>
                <p>No issues detected! Your code complies with all evaluated standards.</p>
            </div>
        `;
        return;
    }

    issues.forEach(issue => {
        const item = document.createElement("div");
        const severity = issue.severity.toLowerCase();
        item.className = `finding-item ${severity}`;
        item.dataset.category = issue.category;
        item.dataset.severity = issue.severity;
        item.style.cursor = "pointer";

        const locationLabel = issue.file_path ? `${issue.file_path}:${issue.line}` : `Line ${issue.line}`;

        item.innerHTML = `
            <span class="finding-line-badge">${locationLabel}</span>
            <div class="finding-body">
                <div class="finding-meta">
                    <span class="finding-tag ${severity}">${issue.severity} (${issue.category})</span>
                    <span class="finding-code">${issue.code || "AURA-01"}</span>
                </div>
                <p class="finding-message" style="font-weight:600; margin-top:4px;">${issue.message}</p>
                <p class="finding-message" style="color: var(--text-muted); font-size:12.5px; margin-top: 2px;">${issue.explanation}</p>
            </div>
        `;

        item.addEventListener("click", () => {
            // Manage active element classes
            document.querySelectorAll(".finding-item").forEach(x => x.classList.remove("selected"));
            item.classList.add("selected");
            
            // Navigate Code editor if single file is active
            if (editor && !issue.file_path) {
                goToEditorLine(issue.line);
            }

            // Populate Remediation panel details
            selectFindingItem(issue);
        });

        findingsList.appendChild(item);
    });
}

function selectFindingItem(issue) {
    const panel = document.getElementById("ai-fix-panel");
    if (!panel) return;

    panel.classList.remove("hidden");

    // Populate problem details
    const origBox = document.getElementById("fix-original-line");
    let originalText = "";
    if (editor && !issue.file_path) {
        originalText = editor.getLine(issue.line - 1) || "";
    }
    
    if (originalText.trim() === "") {
        originalText = `// Issue in ${issue.file_path || 'current file'} at line ${issue.line}\n// Description: ${issue.message}`;
    }
    origBox.textContent = originalText;

    // Populate suggest remediation fix details
    const suggestedBox = document.getElementById("fix-suggested-code");
    suggestedBox.textContent = issue.fix_example || `// Remediation fix recommendation:\n// ${issue.recommendation}`;

    // Populate descriptions
    document.getElementById("fix-explanation").textContent = issue.explanation || "No direct description mapping provided.";
    document.getElementById("fix-impact").textContent = issue.impact || "Degrades security layout compliance parameters.";

    // Render OWASP / CWE / CVSS Badges
    const badgeContainer = document.getElementById("fix-compliance-badges");
    badgeContainer.innerHTML = "";

    const compliance = issue.compliance || {};
    
    if (compliance.owasp) {
        badgeContainer.innerHTML += `<span class="comp-badge owasp"><i class="fa-solid fa-shield-virus"></i> ${compliance.owasp}</span>`;
    }
    if (compliance.cwe) {
        badgeContainer.innerHTML += `<span class="comp-badge cwe"><i class="fa-solid fa-bug"></i> ${compliance.cwe}</span>`;
    }
    if (compliance.cvss_score) {
        badgeContainer.innerHTML += `<span class="comp-badge cvss" title="Vector: ${compliance.cvss_vector || 'N/A'}"><i class="fa-solid fa-triangle-exclamation"></i> CVSS ${compliance.cvss_score} (${issue.severity})</span>`;
    }

    // Scroll details card into view
    panel.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
}

function goToEditorLine(line) {
    if (!editor) return;
    editor.focus();
    editor.setCursor(line - 1, 0);
    editor.setSelection({line: line - 1, ch: 0}, {line: line - 1, ch: 999});
}

function setupFindingsFilters() {
    const tabs = document.querySelectorAll(".filter-tab");
    tabs.forEach(tab => {
        tab.addEventListener("click", () => {
            tabs.forEach(t => t.classList.remove("active"));
            tab.classList.add("active");
            
            const filter = tab.dataset.filter;
            const items = document.querySelectorAll(".finding-item");
            
            items.forEach(item => {
                if (filter === "all") {
                    item.style.display = "flex";
                } else if (filter === "Error") {
                    if (item.dataset.category === "Error" || item.dataset.severity === "High") {
                        item.style.display = "flex";
                    } else {
                        item.style.display = "none";
                    }
                } else if (filter === "Warning") {
                    if (item.dataset.category === "Warning" || item.dataset.severity === "Medium") {
                        item.style.display = "flex";
                    } else {
                        item.style.display = "none";
                    }
                } else {
                    if (item.dataset.category === filter || item.dataset.severity === filter) {
                        item.style.display = "flex";
                    } else {
                        item.style.display = "none";
                    }
                }
            });
        });
    });
}

function animateOverallScore(targetScore) {
    const label = document.getElementById("overall-score-value");
    if (!label) return;
    
    let currentVal = 0;
    const duration = 800;
    const increment = targetScore / (duration / 16);
    
    const countTimer = setInterval(() => {
        currentVal += increment;
        if (currentVal >= targetScore) {
            label.innerText = `${Math.round(targetScore)}%`;
            clearInterval(countTimer);
        } else {
            label.innerText = `${Math.round(currentVal)}%`;
        }
    }, 16);
}

// Circular gauges animation
function animateRadialScore(type, targetScore) {
    const circle = document.getElementById(`${type}-radial-progress`);
    const label = document.getElementById(`${type}-score-value`);
    if (!circle || !label) return;

    circle.classList.remove("success", "warning", "danger");

    if (targetScore >= 80) circle.classList.add("success");
    else if (targetScore >= 50) circle.classList.add("warning");
    else circle.classList.add("danger");

    const radius = 40;
    const circumference = 2 * Math.PI * radius;
    
    const offset = circumference - (targetScore / 100) * circumference;
    circle.style.strokeDasharray = circumference;
    circle.style.strokeDashoffset = offset;

    let currentVal = 0;
    const duration = 800;
    const increment = targetScore / (duration / 16);
    
    const countTimer = setInterval(() => {
        currentVal += increment;
        if (currentVal >= targetScore) {
            label.innerText = Math.round(targetScore);
            clearInterval(countTimer);
        } else {
            label.innerText = Math.round(currentVal);
        }
    }, 16);
}

function clearAllLintHighlighting() {
    if (!editor) return;
    currentMarkers.forEach(marker => {
        editor.removeLineClass(marker.line, 'background', marker.cssClass);
    });
    currentMarkers = [];
}

function resetResultsPanel() {
    const emptyState = document.getElementById("results-empty-state");
    const loadingState = document.getElementById("results-loading-state");
    const contentState = document.getElementById("results-content-state");
    const overallLabel = document.getElementById("overall-score-value");
    
    if (overallLabel) overallLabel.innerText = "--";
    
    const riskLabel = document.getElementById("risk-rating-value");
    if (riskLabel) {
        riskLabel.innerText = "--";
        riskLabel.style.color = "";
    }

    const riskMeterBar = document.getElementById("risk-meter-bar");
    if (riskMeterBar) {
        riskMeterBar.style.width = "0%";
    }
    
    const techDebtLabel = document.getElementById("tech-debt-value");
    if (techDebtLabel) techDebtLabel.innerText = "--";
    
    const complexityLabel = document.getElementById("complexity-value");
    if (complexityLabel) complexityLabel.innerText = "--";
    
    const readabilityLabel = document.getElementById("readability-value");
    if (readabilityLabel) readabilityLabel.innerText = "--";

    // Reset Executive Verdict
    const verdictBox = document.getElementById("executive-verdict-box");
    if (verdictBox) {
        verdictBox.classList.add("hidden");
        verdictBox.className = "verdict-banner hidden";
    }
    
    // Reset Repo Summary
    const repoCard = document.getElementById("repo-summary-card");
    if (repoCard) repoCard.classList.add("hidden");
    
    // Reset progress bars
    ['mi', 'ri', 'td', 'risk', 'sc'].forEach(m => {
        const bar = document.getElementById(`metric-progress-${m}`);
        const val = document.getElementById(`metric-val-${m}`);
        if (bar) bar.style.width = "0%";
        if (val) val.innerText = "--";
    });
    
    // Reset Checklist
    const resetChecklistItem = (type) => {
        const iconEl = document.getElementById(`check-icon-${type}`);
        const descEl = document.getElementById(`check-desc-${type}`);
        if (iconEl && descEl) {
            iconEl.innerHTML = `<i class="fa-solid fa-circle-question" style="color: var(--text-muted);"></i>`;
            iconEl.className = `checklist-icon`;
            descEl.innerText = "Pending review scan...";
        }
    };
    resetChecklistItem('owasp');
    resetChecklistItem('cwe');
    resetChecklistItem('standards');
    
    // Reset Metadata
    ['version', 'duration', 'timestamp', 'rules'].forEach(m => {
        const el = document.getElementById(`meta-val-${m}`);
        if (el) el.innerText = "--";
    });
    
    emptyState.classList.remove("hidden");
    contentState.classList.add("hidden");
    loadingState.classList.add("hidden");
    activeReviewIssues = [];
}

// ==========================================
// ANALYTICS DASHBOARD PAGE LOGIC
// ==========================================
function initDashboardPage() {
    fetch("/api/stats")
        .then(res => res.json())
        .then(data => {
            updateDashboardKPIs(data);
            renderDashboardCharts(data);
            loadAuditHistoryTable();
        })
        .catch(err => {
            console.error("Dashboard stats query error:", err);
            alert("Error loading dashboard data: " + err.message);
        });
}

function updateDashboardKPIs(data) {
    document.getElementById("kpi-total-projects").innerText = data.total_projects || "0";
    document.getElementById("kpi-total-scans").innerText = data.total_scans || "0";
    document.getElementById("kpi-avg-overall").innerText = data.total_scans ? `${data.avg_overall_score}%` : "--";
    document.getElementById("kpi-avg-quality").innerText = data.total_scans ? `${data.avg_quality_score}%` : "--";
    document.getElementById("kpi-avg-security").innerText = data.total_scans ? `${data.avg_security_score}%` : "--";
    document.getElementById("kpi-avg-maint").innerText = data.total_scans ? `${data.avg_maintainability_score}%` : "--";
    document.getElementById("kpi-avg-perf").innerText = data.total_scans ? `${data.avg_performance_score}%` : "--";
    
    const complexityEl = document.getElementById("kpi-avg-complexity");
    if (complexityEl) {
        complexityEl.innerText = data.total_scans ? `${data.avg_complexity_score}%` : "--";
    }
    const readabilityEl = document.getElementById("kpi-avg-readability");
    if (readabilityEl) {
        readabilityEl.innerText = data.total_scans ? `${data.avg_readability_score}%` : "--";
    }
    
    let topLang = "--";
    let maxScans = 0;
    for (const [lang, count] of Object.entries(data.language_distribution || {})) {
        if (count > maxScans) {
            maxScans = count;
            topLang = lang.toUpperCase();
        }
    }
    document.getElementById("kpi-top-lang").innerText = topLang;
}

function renderDashboardCharts(data) {
    const langCtx = document.getElementById("languageDistributionChart");
    const trendCtx = document.getElementById("issuesTrendChart");
    const severityCtx = document.getElementById("severityDistributionChart");
    const debtCtx = document.getElementById("technicalDebtTrendChart");
    
    if (langCtx) {
        const langLabels = Object.keys(data.language_distribution || {}).map(x => x.toUpperCase());
        const langValues = Object.values(data.language_distribution || {});
        
        new Chart(langCtx, {
            type: 'doughnut',
            data: {
                labels: langLabels,
                datasets: [{
                    data: langValues,
                    backgroundColor: ['#4facfe', '#f1e05a', '#b07219', '#f34b7d', '#14b8a6'],
                    borderWidth: 1,
                    borderColor: 'rgba(255, 255, 255, 0.05)'
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        position: 'bottom',
                        labels: { color: '#f3f4f6', font: { family: 'Plus Jakarta Sans', size: 10 } }
                    }
                }
            }
        });
    }

    if (trendCtx) {
        const trendData = data.issues_trend || [];
        const dateLabels = trendData.map(t => {
            const parts = t.date.split('-');
            return parts.length > 2 ? `${parts[1]}-${parts[2]}` : t.date;
        });
        const errorData = trendData.map(t => t.errors);
        const warningData = trendData.map(t => t.warnings);
        const suggestionData = trendData.map(t => t.suggestions);

        new Chart(trendCtx, {
            type: 'line',
            data: {
                labels: dateLabels,
                datasets: [
                    {
                        label: 'Errors',
                        data: errorData,
                        borderColor: '#ef4444',
                        backgroundColor: 'rgba(239, 68, 68, 0.08)',
                        fill: true,
                        tension: 0.35,
                        borderWidth: 2
                    },
                    {
                        label: 'Warnings',
                        data: warningData,
                        borderColor: '#f59e0b',
                        backgroundColor: 'rgba(245, 158, 11, 0.08)',
                        fill: true,
                        tension: 0.35,
                        borderWidth: 2
                    },
                    {
                        label: 'Suggestions',
                        data: suggestionData,
                        borderColor: '#3b82f6',
                        backgroundColor: 'rgba(59, 130, 246, 0.08)',
                        fill: true,
                        tension: 0.35,
                        borderWidth: 2
                    }
                ]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                scales: {
                    x: { grid: { color: 'rgba(255, 255, 255, 0.04)' }, ticks: { color: '#9ca3af', font: { size: 9 } } },
                    y: { grid: { color: 'rgba(255, 255, 255, 0.04)' }, ticks: { color: '#9ca3af', font: { size: 9 }, stepSize: 1 } }
                },
                plugins: {
                    legend: {
                        position: 'top',
                        labels: { color: '#f3f4f6', font: { family: 'Plus Jakarta Sans', size: 10 } }
                    }
                }
            }
        });
    }

    // 3. Severity Pie Chart
    if (severityCtx && data.severity_counts) {
        const sevData = data.severity_counts;
        new Chart(severityCtx, {
            type: 'pie',
            data: {
                labels: ['Critical', 'High', 'Medium', 'Low'],
                datasets: [{
                    data: [sevData.Critical || 0, sevData.High || 0, sevData.Medium || 0, sevData.Low || 0],
                    backgroundColor: ['#ef4444', '#f97316', '#f59e0b', '#3b82f6'],
                    borderWidth: 1,
                    borderColor: 'rgba(255, 255, 255, 0.05)'
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        position: 'bottom',
                        labels: { color: '#f3f4f6', font: { family: 'Plus Jakarta Sans', size: 10 } }
                    }
                }
            }
        });
    }

    // 4. Technical Debt index graph (cumulative/daily trend calculated from history)
    if (debtCtx) {
        const trendData = data.issues_trend || [];
        const dateLabels = trendData.map(t => {
            const parts = t.date.split('-');
            return parts.length > 2 ? `${parts[1]}-${parts[2]}` : t.date;
        });
        // Approx debt hours: errors * 1h + warnings * 0.5h + suggestions * 0.25h
        const debtHours = trendData.map(t => {
            const hrs = (t.errors * 1.0) + (t.warnings * 0.5) + (t.suggestions * 0.25);
            return Math.round(hrs * 10) / 10;
        });

        new Chart(debtCtx, {
            type: 'bar',
            data: {
                labels: dateLabels,
                datasets: [{
                    label: 'Technical Debt (Hours)',
                    data: debtHours,
                    backgroundColor: 'rgba(139, 92, 246, 0.4)',
                    borderColor: '#8b5cf6',
                    borderWidth: 1.5,
                    borderRadius: 4
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                scales: {
                    x: { grid: { display: false }, ticks: { color: '#9ca3af', font: { size: 9 } } },
                    y: { grid: { color: 'rgba(255, 255, 255, 0.04)' }, ticks: { color: '#9ca3af', font: { size: 9 } } }
                },
                plugins: {
                    legend: {
                        display: false
                    }
                }
            }
        });
    }

    // 5. Security compliance score trend (Line Chart)
    const securityTrendCtx = document.getElementById("securityTrendChart");
    if (securityTrendCtx) {
        const trendData = data.issues_trend || [];
        const dateLabels = trendData.map(t => {
            const parts = t.date.split('-');
            return parts.length > 2 ? `${parts[1]}-${parts[2]}` : t.date;
        });
        const securityScores = trendData.map(t => t.security_score !== undefined ? t.security_score : 100);

        new Chart(securityTrendCtx, {
            type: 'line',
            data: {
                labels: dateLabels,
                datasets: [{
                    label: 'Avg Security Score',
                    data: securityScores,
                    borderColor: '#10b981',
                    backgroundColor: 'rgba(16, 185, 129, 0.08)',
                    fill: true,
                    tension: 0.35,
                    borderWidth: 2,
                    pointBackgroundColor: '#10b981'
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                scales: {
                    x: { grid: { color: 'rgba(255, 255, 255, 0.04)' }, ticks: { color: '#9ca3af', font: { size: 9 } } },
                    y: { 
                        grid: { color: 'rgba(255, 255, 255, 0.04)' }, 
                        ticks: { color: '#9ca3af', font: { size: 9 } },
                        min: 0,
                        max: 100
                    }
                },
                plugins: {
                    legend: { display: false }
                }
            }
        });
    }

    // 6. OWASP Distribution (Horizontal Bar Chart)
    const owaspCtx = document.getElementById("owaspDistributionChart");
    if (owaspCtx && data.owasp_counts) {
        const owaspLabels = Object.keys(data.owasp_counts);
        const owaspValues = Object.values(data.owasp_counts);

        new Chart(owaspCtx, {
            type: 'bar',
            data: {
                labels: owaspLabels,
                datasets: [{
                    label: 'Issues Count',
                    data: owaspValues,
                    backgroundColor: 'rgba(249, 115, 22, 0.5)',
                    borderColor: '#f97316',
                    borderWidth: 1.5,
                    borderRadius: 4
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                indexAxis: 'y',
                scales: {
                    x: { grid: { color: 'rgba(255, 255, 255, 0.04)' }, ticks: { color: '#9ca3af', font: { size: 9 }, stepSize: 1 } },
                    y: { grid: { display: false }, ticks: { color: '#9ca3af', font: { size: 9 } } }
                },
                plugins: {
                    legend: { display: false }
                }
            }
        });
    }

    // 7. CWE Distribution (Vertical Bar Chart)
    const cweCtx = document.getElementById("cweDistributionChart");
    if (cweCtx && data.cwe_counts) {
        const cweLabels = Object.keys(data.cwe_counts);
        const cweValues = Object.values(data.cwe_counts);

        new Chart(cweCtx, {
            type: 'bar',
            data: {
                labels: cweLabels,
                datasets: [{
                    label: 'Issues Count',
                    data: cweValues,
                    backgroundColor: 'rgba(239, 68, 68, 0.5)',
                    borderColor: '#ef4444',
                    borderWidth: 1.5,
                    borderRadius: 4
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                scales: {
                    x: { grid: { display: false }, ticks: { color: '#9ca3af', font: { size: 9 } } },
                    y: { grid: { color: 'rgba(255, 255, 255, 0.04)' }, ticks: { color: '#9ca3af', font: { size: 9 }, stepSize: 1 } }
                },
                plugins: {
                    legend: { display: false }
                }
            }
        });
    }
}

function loadAuditHistoryTable() {
    const tableBody = document.getElementById("history-table-body");
    if (!tableBody) return;

    fetch("/api/history")
        .then(res => res.json())
        .then(data => {
            tableBody.innerHTML = "";
            
            // Populate Scan Comparison Dropdowns
            const baseSelect = document.getElementById("compare-baseline-select");
            const targetSelect = document.getElementById("compare-target-select");
            
            if (baseSelect && targetSelect) {
                baseSelect.innerHTML = '<option value="">-- Select Baseline Scan --</option>';
                targetSelect.innerHTML = '<option value="">-- Select Target Scan --</option>';
                
                // Filter repository scans for drop downs if available, otherwise include all scans
                data.forEach(scan => {
                    const label = `${scan.filename} [ID: ${scan.id} - ${scan.overall_score}%]`;
                    const opt1 = document.createElement("option");
                    opt1.value = scan.id;
                    opt1.textContent = label;
                    const opt2 = opt1.cloneNode(true);
                    
                    baseSelect.appendChild(opt1);
                    targetSelect.appendChild(opt2);
                });
                
                // Bind comparison button trigger
                const runCompBtn = document.getElementById("run-comparison-btn");
                if (runCompBtn) {
                    runCompBtn.onclick = () => executeComparisonCheck();
                }
            }

            if (data.length === 0) {
                tableBody.innerHTML = `
                    <tr>
                        <td colspan="12" style="text-align: center; padding: 40px; color: var(--text-muted);">
                            <i class="fa-solid fa-folder-open" style="font-size: 24px; margin-bottom: 8px; display:block;"></i>
                            No historical audits found. Start checking code to build metrics history!
                        </td>
                    </tr>
                `;
                return;
            }

            // Find first repository scan in history to load its security hotspots heatmap
            const firstRepoScan = data.find(x => x.language === 'repository');
            if (firstRepoScan) {
                loadSecurityHotspots(firstRepoScan.id);
            } else {
                // If no repo scan exists, fallback table
                const heatmapBody = document.getElementById("heatmap-table-body");
                if (heatmapBody) {
                    heatmapBody.innerHTML = `
                        <tr>
                            <td colspan="4" style="text-align: center; padding: 25px; color: var(--text-muted);">
                                <i class="fa-solid fa-circle-info"></i> No repository audit records available. Scan a repository to view hotspots.
                            </td>
                        </tr>
                    `;
                }
            }

            data.forEach(scan => {
                let dateStr = scan.timestamp;
                try {
                    const dt = new Date(scan.timestamp.replace(' ', 'T'));
                    dateStr = dt.toLocaleString([], { month: 'short', day: '2-digit', hour: '2-digit', minute: '2-digit' });
                } catch(e) {}

                const getScoreClass = (score) => {
                    if (score >= 80) return 'good';
                    if (score >= 50) return 'mediocre';
                    return 'bad';
                };

                const displayLang = scan.language === 'repository' ? 'repo' : scan.language;

                const tr = document.createElement("tr");
                tr.innerHTML = `
                    <td style="padding-left: 20px;">${dateStr}</td>
                    <td style="font-weight:600; color:var(--text-main);">${scan.filename}</td>
                    <td><span class="history-badge ${displayLang}">${scan.language}</span></td>
                    <td><span class="score-pill ${getScoreClass(scan.overall_score)}">${scan.overall_score}%</span></td>
                    <td><span class="score-pill ${getScoreClass(scan.security_score)}">${scan.security_score}%</span></td>
                    <td><span class="score-pill ${getScoreClass(scan.quality_score)}">${scan.quality_score}%</span></td>
                    <td><span class="score-pill ${getScoreClass(scan.maintainability_score)}">${scan.maintainability_score}%</span></td>
                    <td><span class="score-pill ${getScoreClass(scan.performance_score)}">${scan.performance_score}%</span></td>
                    <td style="color: var(--color-error); font-weight:700;">${scan.errors_count}</td>
                    <td style="color: var(--color-warning); font-weight:700;">${scan.warnings_count}</td>
                    <td style="color: var(--color-info); font-weight:700;">${scan.suggestions_count}</td>
                    <td style="text-align: right; padding-right: 20px; white-space: nowrap;">
                        <a href="/api/download-pdf/${scan.id}" class="btn btn-secondary btn-sm" title="Download PDF Report" style="padding: 4px 8px;">
                            <i class="fa-solid fa-file-pdf"></i>
                        </a>
                        <a href="/api/download-excel/${scan.id}" class="btn btn-secondary btn-sm" title="Download Excel" style="padding: 4px 8px; color: var(--color-success); border-color: rgba(16,185,129,0.15);">
                            <i class="fa-solid fa-file-excel"></i>
                        </a>
                        <a href="/api/download-html/${scan.id}" class="btn btn-secondary btn-sm" title="Download Standalone HTML" style="padding: 4px 8px; color: var(--color-warning); border-color: rgba(245,158,11,0.15);">
                            <i class="fa-solid fa-file-lines"></i>
                        </a>
                    </td>
                `;
                tableBody.appendChild(tr);
            });
        })
        .catch(err => {
            console.error("Historical log query error:", err);
            tableBody.innerHTML = `
                <tr>
                    <td colspan="12" style="text-align: center; padding: 40px; color: var(--color-error);">
                        Failed to fetch historical audit lists. Please try again.
                    </td>
                </tr>
            `;
        });
}

function loadSecurityHotspots(scanId) {
    const heatmapBody = document.getElementById("heatmap-table-body");
    if (!heatmapBody) return;

    fetch(`/api/scan/${scanId}`)
        .then(res => res.json())
        .then(data => {
            const heatmap = data.heatmap || [];
            if (heatmap.length === 0) {
                heatmapBody.innerHTML = `
                    <tr>
                        <td colspan="4" style="text-align: center; padding: 20px; color: var(--text-muted);">
                            No security issue hotspots mapped for repository scan ID ${scanId}.
                        </td>
                    </tr>
                `;
                return;
            }

            heatmapBody.innerHTML = "";
            heatmap.forEach(item => {
                const tr = document.createElement("tr");
                const densityPercentage = Math.min(100, item.density * 10); // scale factor representation
                
                tr.innerHTML = `
                    <td style="padding-left: 20px; font-family: var(--font-code); color: var(--text-main); font-size:12px;">${item.file_path}</td>
                    <td style="font-weight:700; color: var(--color-error);">${item.issues_count}</td>
                    <td>${item.loc}</td>
                    <td>
                        <div style="display:flex; align-items:center; gap: 8px;">
                            <span style="font-weight:600; min-width: 40px;">${item.density}</span>
                            <div class="heatmap-bar-container" style="flex:1;">
                                <div class="heatmap-bar" style="width: ${densityPercentage}%;"></div>
                            </div>
                        </div>
                    </td>
                `;
                heatmapBody.appendChild(tr);
            });
        })
        .catch(err => {
            console.error("Security hotspots query failed:", err);
        });
}

function executeComparisonCheck() {
    const id1 = document.getElementById("compare-baseline-select").value;
    const id2 = document.getElementById("compare-target-select").value;

    if (!id1 || !id2) {
        alert("Please select both Baseline and Target scan runs.");
        return;
    }

    if (id1 === id2) {
        alert("Baseline and Target runs must be different scans.");
        return;
    }

    fetch(`/api/compare/${id1}/${id2}`)
        .then(res => {
            if (!res.ok) throw new Error("Comparison calculation failed.");
            return res.json();
        })
        .then(data => {
            const resultBox = document.getElementById("comparison-results");
            resultBox.classList.remove("hidden");

            // Scores and indicators
            document.getElementById("comp-base-score").innerText = `${data.scan_1_score}%`;
            document.getElementById("comp-target-score").innerText = `${data.scan_2_score}%`;

            const scoreDelta = data.delta_overall_score;
            const deltaEl = document.getElementById("comp-score-delta");
            deltaEl.className = "num";
            if (scoreDelta > 0) {
                deltaEl.innerText = `+${scoreDelta}%`;
                deltaEl.classList.add("positive");
            } else if (scoreDelta < 0) {
                deltaEl.innerText = `${scoreDelta}%`;
                deltaEl.classList.add("negative");
            } else {
                deltaEl.innerText = "0%";
                deltaEl.classList.add("neutral");
            }

            const remDelta = data.resolved_issues_count - data.new_issues_count;
            const vulsEl = document.getElementById("comp-vuls-delta");
            vulsEl.className = "num";
            if (remDelta > 0) {
                vulsEl.innerText = `+${remDelta} Remed.`;
                vulsEl.classList.add("positive");
            } else if (remDelta < 0) {
                vulsEl.innerText = `${remDelta} Net`;
                vulsEl.classList.add("negative");
            } else {
                vulsEl.innerText = "No change";
                vulsEl.classList.add("neutral");
            }

            // Introduced Issues list
            document.getElementById("comp-new-count").innerText = data.new_issues_count;
            renderComparisonIssuesList(data.new_issues, "comp-new-list");

            // Remediated Issues list
            document.getElementById("comp-resolved-count").innerText = data.resolved_issues_count;
            renderComparisonIssuesList(data.resolved_issues, "comp-resolved-list");

            resultBox.scrollIntoView({ behavior: "smooth" });
        })
        .catch(err => {
            alert("Comparison error: " + err.message);
        });
}

function renderComparisonIssuesList(issues, elementId) {
    const container = document.getElementById(elementId);
    container.innerHTML = "";
    
    if (!issues || issues.length === 0) {
        container.innerHTML = `<div style="padding: 15px; color: var(--text-muted); font-size: 12px; text-align: center;">No issues in this category.</div>`;
        return;
    }

    issues.forEach(issue => {
        const div = document.createElement("div");
        const severity = issue.severity ? issue.severity.toLowerCase() : "medium";
        div.className = `finding-item ${severity}`;
        div.style.padding = "8px 12px";
        div.style.fontSize = "12px";
        div.style.flexDirection = "column";
        div.style.gap = "2px";

        const loc = issue.file_path ? `${issue.file_path}:${issue.line}` : `Line ${issue.line}`;

        div.innerHTML = `
            <div class="finding-meta" style="margin-bottom: 2px;">
                <span class="finding-tag ${severity}" style="font-size:9.5px;">${issue.severity} (${issue.category})</span>
                <span class="finding-code" style="font-size:9.5px;">${loc}</span>
            </div>
            <p style="font-weight: 600; color: var(--text-main); line-height: 1.3;">${issue.message}</p>
        `;
        container.appendChild(div);
    });
}
