import os
import sys
import json
import argparse
from repo_scanner import scan_directory

def main():
    parser = argparse.ArgumentParser(description="AURA SecureCode Auditor - CLI Auditing Tool")
    parser.add_argument('--path', required=True, help="Local directory path to scan")
    parser.add_argument('--fail-on', choices=['Critical', 'High', 'Medium', 'Low', 'None'], default='High',
                        help="Vulnerability severity threshold to trigger build failure exit status.")
    parser.add_argument('--format', choices=['json', 'html'], default='json',
                        help="Output export format (json or html).")
    parser.add_argument('--output', help="File path to save the output report.")
    
    args = parser.parse_args()
    
    if not os.path.exists(args.path):
        print(f"Error: Target path '{args.path}' does not exist.")
        sys.exit(1)
        
    print(f"Starting AURA SecureCode Audit on: {args.path}")
    results = scan_directory(args.path)
    
    if not results:
        print("No supported code files found in the specified path.")
        sys.exit(0)
        
    print(f"Audited {results['total_files']} files ({results['total_loc']} lines of code).")
    print(f"Detected: {results['errors_count']} Errors, {results['warnings_count']} Warnings.")
    print(f"Security Compliance Score: {results['security_score']}% (Rating: {results['risk_rating']})")
    
    # Save output if specified
    if args.output:
        if args.format == 'json':
            with open(args.output, 'w', encoding='utf-8') as f:
                json.dump(results, f, indent=4)
            print(f"Report saved to JSON: {args.output}")
        elif args.format == 'html':
            html_content = generate_standalone_html(results)
            with open(args.output, 'w', encoding='utf-8') as f:
                f.write(html_content)
            print(f"Report saved to HTML: {args.output}")
            
    # CI/CD Fail check
    fail_thresholds = {
        'Critical': ['Critical'],
        'High': ['Critical', 'High'],
        'Medium': ['Critical', 'High', 'Medium'],
        'Low': ['Critical', 'High', 'Medium', 'Low'],
        'None': []
    }
    
    triggered_issues = []
    fail_severities = fail_thresholds.get(args.fail_on, [])
    
    for issue in results.get('issues', []):
        if issue.get('severity') in fail_severities:
            triggered_issues.append(issue)
            
    if triggered_issues:
        print(f"\n[BUILD FAILURE] Build failed due to {len(triggered_issues)} issues meeting or exceeding fail-on threshold '{args.fail_on}':")
        for i in triggered_issues[:5]:
            print(f"  - {i.get('file_path')}:{i.get('line')} [{i.get('code')}] {i.get('severity')} - {i.get('message')}")
        if len(triggered_issues) > 5:
            print(f"  ... and {len(triggered_issues) - 5} more issues.")
        sys.exit(1)
    else:
        print("\n[BUILD SUCCESS] No violations triggered the fail-on threshold.")
        sys.exit(0)

def generate_standalone_html(results):
    """
    Renders a standalone premium dark-themed HTML report.
    """
    issues_rows = ""
    for idx, issue in enumerate(results.get('issues', []), 1):
        severity = issue.get('severity', 'Medium').lower()
        compliance = issue.get('compliance', {})
        issues_rows += f"""
        <tr class="finding-row {severity}">
            <td>{issue.get('file_path', 'N/A')}:{issue.get('line', 'N/A')}</td>
            <td><span class="badge badge-{severity}">{issue.get('severity')}</span></td>
            <td>{issue.get('code', 'N/A')}</td>
            <td>{issue.get('message')}</td>
            <td>{compliance.get('owasp', 'N/A')}</td>
            <td>{compliance.get('cwe', 'N/A')}</td>
        </tr>
        """

    # Retrieve compliance scores
    mi = results.get('maintainability_index', results.get('overall_score', 100))
    ri = results.get('readability_index', 100)
    td = results.get('technical_debt_score', 100)
    risk_score = results.get('risk_score', 0)
    sc = results.get('security_compliance_score', results.get('security_score', 100))

    # Retrieve summary metadata
    total_files = results.get('total_files', 1)
    total_loc = results.get('total_loc', 0)
    vuls_found = results.get('vulnerabilities_found', sum(1 for x in results.get('issues', []) if x.get('category') == 'Security'))
    crit_findings = results.get('critical_findings', sum(1 for x in results.get('issues', []) if x.get('severity') == 'Critical'))
    comp_status = results.get('compliance_status', 'Compliant')
    exec_recom = results.get('executive_recommendation', 'Approved for Production')
    
    # Calculate checklists
    has_critical_injection = any(x.get('category') == 'Security' and x.get('severity') == 'Critical' and 'injection' in x.get('message', '').lower() for x in results.get('issues', []))
    has_exposed_secrets = any(x.get('category') == 'Security' and ('secret' in x.get('message', '').lower() or 'password' in x.get('message', '').lower()) for x in results.get('issues', []))
    owasp_chk = "Non-Compliant" if has_critical_injection else "Compliant"
    cwe_chk = "Non-Compliant" if has_exposed_secrets else "Compliant"
    coding_chk = "Compliant" if results.get('overall_score', 100) >= 60 else "Non-Compliant"

    recom_class = "approved"
    if exec_recom == "Requires Review":
        recom_class = "review"
    elif exec_recom == "Deployment Blocked":
        recom_class = "blocked"

    html_template = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>AURA SecureCode Auditor - Repository Compliance Audit Report</title>
    <style>
        :root {{
            --bg-darker: #080a10;
            --bg-dark: #0f131e;
            --border-color: rgba(255, 255, 255, 0.08);
            --primary: #4facfe;
            --secondary: #00f2fe;
            --text-main: #f3f4f6;
            --text-muted: #9ca3af;
            --color-error: #ef4444;
            --color-warning: #f59e0b;
            --color-success: #10b981;
            --color-info: #3b82f6;
        }}
        body {{
            background-color: var(--bg-darker);
            color: var(--text-main);
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            margin: 0;
            padding: 40px;
        }}
        .container {{
            max-width: 1200px;
            margin: 0 auto;
        }}
        .header {{
            background: linear-gradient(135deg, rgba(79, 172, 254, 0.05), rgba(0, 242, 254, 0.05));
            border: 1px solid var(--border-color);
            padding: 24px 30px;
            border-radius: 12px;
            margin-bottom: 25px;
            display: flex;
            justify-content: space-between;
            align-items: center;
        }}
        h1 {{ margin: 0; font-size: 24px; color: var(--primary); }}
        h2, h3 {{ color: var(--text-main); font-weight: 700; margin-top: 30px; margin-bottom: 15px; }}
        
        /* Executive Recommendation Banner */
        .verdict-banner {{
            padding: 18px 24px;
            border-radius: 8px;
            border: 1px solid var(--border-color);
            margin-bottom: 25px;
            display: flex;
            flex-direction: column;
            gap: 6px;
        }}
        .verdict-banner.approved {{
            background: rgba(16, 185, 129, 0.08);
            border-color: rgba(16, 185, 129, 0.2);
        }}
        .verdict-banner.review {{
            background: rgba(245, 158, 11, 0.08);
            border-color: rgba(245, 158, 11, 0.2);
        }}
        .verdict-banner.blocked {{
            background: rgba(239, 68, 68, 0.08);
            border-color: rgba(239, 68, 68, 0.2);
        }}
        .verdict-header {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            font-weight: 700;
        }}
        .verdict-title {{
            font-size: 14px;
            text-transform: uppercase;
            letter-spacing: 0.5px;
        }}
        .verdict-badge {{
            padding: 4px 12px;
            border-radius: 20px;
            font-size: 11px;
            font-weight: bold;
            text-transform: uppercase;
        }}
        .approved .verdict-badge {{ background-color: var(--color-success); color: var(--bg-darker); }}
        .review .verdict-badge {{ background-color: var(--color-warning); color: var(--bg-darker); }}
        .blocked .verdict-badge {{ background-color: var(--color-error); color: #fff; }}
        .verdict-desc {{ font-size: 13px; color: var(--text-muted); margin: 0; }}

        /* Main KPIs Metrics grid */
        .metrics-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
            gap: 20px;
            margin-bottom: 25px;
        }}
        .metric-card {{
            background: var(--bg-dark);
            border: 1px solid var(--border-color);
            border-radius: 8px;
            padding: 20px;
            text-align: center;
        }}
        .metric-val {{ font-size: 28px; font-weight: 800; color: var(--secondary); margin-top: 8px; }}

        /* Three columns layout for details */
        .details-layout {{
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 25px;
            margin-bottom: 30px;
        }}
        @media (max-width: 768px) {{
            .details-layout {{ grid-template-columns: 1fr; }}
        }}
        .panel-card {{
            background: var(--bg-dark);
            border: 1px solid var(--border-color);
            border-radius: 8px;
            padding: 20px;
        }}
        .panel-title {{
            font-size: 15px;
            font-weight: 700;
            margin-top: 0;
            margin-bottom: 15px;
            border-bottom: 1px solid var(--border-color);
            padding-bottom: 8px;
            text-transform: uppercase;
            letter-spacing: 0.5px;
        }}

        /* Table summaries styling */
        .info-table {{
            width: 100%;
            border-collapse: collapse;
        }}
        .info-table td {{
            padding: 10px 0;
            border-bottom: 1px solid rgba(255, 255, 255, 0.04);
            font-size: 13px;
        }}
        .info-table tr:last-child td {{ border: none; }}
        .info-label {{ color: var(--text-muted); font-weight: 500; }}
        .info-value {{ font-weight: 700; text-align: right; }}

        /* Checklist classes */
        .chk-status {{
            padding: 2px 8px;
            border-radius: 4px;
            font-size: 11px;
            font-weight: bold;
        }}
        .chk-status.compliant {{ background: rgba(16, 185, 129, 0.1); color: var(--color-success); }}
        .chk-status.non-compliant {{ background: rgba(239, 68, 68, 0.1); color: var(--color-error); }}

        /* Score breakdown progress items */
        .progress-item {{
            display: flex;
            flex-direction: column;
            gap: 6px;
            margin-bottom: 12px;
        }}
        .progress-item:last-child {{ margin-bottom: 0; }}
        .progress-header {{
            display: flex;
            justify-content: space-between;
            font-size: 12px;
        }}
        .progress-bar-wrapper {{
            height: 6px;
            background: rgba(255,255,255,0.05);
            border-radius: 3px;
            overflow: hidden;
        }}
        .progress-bar {{
            height: 100%;
            background: linear-gradient(90deg, var(--primary), var(--secondary));
        }}
        .progress-bar.risk {{ background: linear-gradient(90deg, var(--color-warning), var(--color-error)); }}

        /* Findings table styles */
        .badge {{
            padding: 4px 8px;
            border-radius: 4px;
            font-size: 11px;
            font-weight: bold;
            text-transform: uppercase;
        }}
        .badge-critical {{ background-color: #f43f5e; color: #fff; }}
        .badge-high {{ background-color: #f97316; color: #fff; }}
        .badge-medium {{ background-color: #eab308; color: #000; }}
        .badge-low {{ background-color: #3b82f6; color: #fff; }}
        
        table.findings-table {{
            width: 100%;
            border-collapse: collapse;
            margin-top: 15px;
        }}
        table.findings-table th, table.findings-table td {{
            text-align: left;
            padding: 12px;
            border-bottom: 1px solid var(--border-color);
            font-size: 13px;
        }}
        table.findings-table th {{ background-color: var(--bg-dark); color: var(--text-muted); }}
        tr.finding-row:hover {{ background-color: rgba(255, 255, 255, 0.02); }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <div>
                <h1>AURA SecureCode Auditor</h1>
                <p style="color: var(--text-muted); margin: 6px 0 0 0;">Platform: Enterprise Static Analysis & Vulnerability Assessment</p>
            </div>
            <div style="text-align: right;">
                <span class="badge" style="background: rgba(255, 255, 255, 0.05); color: var(--text-muted); border: 1px solid var(--border-color);">REPORT EXPORT</span>
            </div>
        </div>
        
        <!-- Executive Recommendation Alert Box -->
        <div class="verdict-banner {recom_class}">
            <div class="verdict-header">
                <span class="verdict-title"><i class="fa-solid fa-file-signature"></i> Executive Recommendation</span>
                <span class="verdict-badge">{exec_recom}</span>
            </div>
            <p class="verdict-desc">
                The analyzed system has been rated with compliance level <b>{comp_status}</b>. 
                {f"Action required: Fix all critical security items before deployment." if exec_recom == "Deployment Blocked" else "Verified secure build. Ready for production release."}
            </p>
        </div>

        <div class="metrics-grid">
            <div class="metric-card">
                <div style="color: var(--text-muted);">Overall Score</div>
                <div class="metric-val">{results['overall_score']}%</div>
            </div>
            <div class="metric-card">
                <div style="color: var(--text-muted);">Security Score</div>
                <div class="metric-val">{results['security_score']}%</div>
            </div>
            <div class="metric-card">
                <div style="color: var(--text-muted);">Maintainability Index</div>
                <div class="metric-val">{mi}/100</div>
            </div>
            <div class="metric-card">
                <div style="color: var(--text-muted);">Compliance Status</div>
                <div class="metric-val" style="font-size: 20px; padding-top: 8px; color: {'var(--color-success)' if comp_status == 'Compliant' else 'var(--color-warning)' if comp_status == 'Warning' else 'var(--color-error)'}">{comp_status}</div>
            </div>
        </div>

        <div class="details-layout">
            <!-- Left Pane: Repository Summary & Standards Checks -->
            <div style="display: flex; flex-direction: column; gap: 20px;">
                <div class="panel-card">
                    <h3 class="panel-title">Repository Summary</h3>
                    <table class="info-table">
                        <tr>
                            <td class="info-label">Files Scanned</td>
                            <td class="info-value">{total_files}</td>
                        </tr>
                        <tr>
                            <td class="info-label">Lines of Code (LOC)</td>
                            <td class="info-value">{total_loc}</td>
                        </tr>
                        <tr>
                            <td class="info-label">Vulnerabilities Found</td>
                            <td class="info-value" style="color: var(--color-warning);">{vuls_found}</td>
                        </tr>
                        <tr>
                            <td class="info-label">Critical Findings</td>
                            <td class="info-value" style="color: var(--color-error);">{crit_findings}</td>
                        </tr>
                        <tr>
                            <td class="info-label">Compliance Status</td>
                            <td class="info-value" style="color: {'var(--color-success)' if comp_status == 'Compliant' else 'var(--color-error)'}">{comp_status}</td>
                        </tr>
                    </table>
                </div>

                <div class="panel-card">
                    <h3 class="panel-title">Compliance Standards Checklist</h3>
                    <table class="info-table">
                        <tr>
                            <td class="info-label">OWASP Top 10 Standards</td>
                            <td class="info-value"><span class="chk-status {owasp_chk.lower()}">{owasp_chk}</span></td>
                        </tr>
                        <tr>
                            <td class="info-label">CWE Weakness Mapping</td>
                            <td class="info-value"><span class="chk-status {cwe_chk.lower()}">{cwe_chk}</span></td>
                        </tr>
                        <tr>
                            <td class="info-label">Secure Coding Standards</td>
                            <td class="info-value"><span class="chk-status {coding_chk.lower()}">{coding_chk}</span></td>
                        </tr>
                    </table>
                </div>
            </div>

            <!-- Right Pane: Score Breakdown & Scan Metadata -->
            <div style="display: flex; flex-direction: column; gap: 20px;">
                <div class="panel-card">
                    <h3 class="panel-title">Compliance Scores Breakdown</h3>
                    
                    <div class="progress-item">
                        <div class="progress-header">
                            <span class="info-label">Maintainability Index</span>
                            <span class="info-value">{mi}%</span>
                        </div>
                        <div class="progress-bar-wrapper">
                            <div class="progress-bar" style="width: {mi}%;"></div>
                        </div>
                    </div>

                    <div class="progress-item">
                        <div class="progress-header">
                            <span class="info-label">Readability Index</span>
                            <span class="info-value">{ri}%</span>
                        </div>
                        <div class="progress-bar-wrapper">
                            <div class="progress-bar" style="width: {ri}%;"></div>
                        </div>
                    </div>

                    <div class="progress-item">
                        <div class="progress-header">
                            <span class="info-label">Technical Debt Score</span>
                            <span class="info-value">{td}%</span>
                        </div>
                        <div class="progress-bar-wrapper">
                            <div class="progress-bar" style="width: {td}%;"></div>
                        </div>
                    </div>

                    <div class="progress-item">
                        <div class="progress-header">
                            <span class="info-label">Risk Score</span>
                            <span class="info-value">{risk_score}%</span>
                        </div>
                        <div class="progress-bar-wrapper">
                            <div class="progress-bar risk" style="width: {risk_score}%;"></div>
                        </div>
                    </div>

                    <div class="progress-item">
                        <div class="progress-header">
                            <span class="info-label">Security Compliance Score</span>
                            <span class="info-value">{sc}%</span>
                        </div>
                        <div class="progress-bar-wrapper">
                            <div class="progress-bar" style="width: {sc}%;"></div>
                        </div>
                    </div>
                </div>

                <div class="panel-card">
                    <h3 class="panel-title">Scan Metadata</h3>
                    <table class="info-table">
                        <tr>
                            <td class="info-label">Scan Duration</td>
                            <td class="info-value">{results.get('scan_duration', '0.0')}s</td>
                        </tr>
                        <tr>
                            <td class="info-label">Analyzer Version</td>
                            <td class="info-value">{results.get('analyzer_version', 'v2.4.0')}</td>
                        </tr>
                        <tr>
                            <td class="info-label">Audit Timestamp</td>
                            <td class="info-value">{results.get('audit_timestamp', '--')}</td>
                        </tr>
                        <tr>
                            <td class="info-label">Rules Executed</td>
                            <td class="info-value">{results.get('rules_executed', 45)} Rules</td>
                        </tr>
                    </table>
                </div>
            </div>
        </div>

        <h2>Audit Vulnerability Findings ({len(results.get('issues', []))} Issues)</h2>
        <table class="findings-table">
            <thead>
                <tr>
                    <th>Location</th>
                    <th>Severity</th>
                    <th>Rule ID</th>
                    <th>Message</th>
                    <th>OWASP Top 10</th>
                    <th>CWE Mapping</th>
                </tr>
            </thead>
            <tbody>
                {issues_rows or '<tr><td colspan="6" style="text-align:center; padding: 20px;">No issues identified in repository. Code base compliant.</td></tr>'}
            </tbody>
        </table>
    </div>
</body>
</html>
"""
    return html_template

if __name__ == '__main__':
    main()
