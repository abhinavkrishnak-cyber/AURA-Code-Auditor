import os
import json
from flask import Flask, render_template, request, jsonify, send_file
from database import init_db, save_scan, get_scans, get_scan_by_id, get_stats
from analyzer import analyze_code, determine_risk_rating, calculate_technical_debt, determine_complexity_rating, calculate_readability_score
from io import BytesIO
from datetime import datetime

# Setup ReportLab components
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, ListFlowable, ListItem
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors

# SecureCode Auditor Imports
from repo_scanner import scan_directory, scan_github_repository
from aura_cli import generate_standalone_html

app = Flask(__name__)

# Ensure Database is initialized on startup
init_db()

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/dashboard')
def dashboard():
    return render_template('dashboard.html')

@app.route('/api/review', methods=['POST'])
def api_review():
    data = request.get_json() or {}
    code = data.get('code', '').strip()
    language = data.get('language', '').lower()
    filename = data.get('filename', '').strip()

    if not code:
        return jsonify({'error': 'Code content is required.'}), 400
    if not language:
        return jsonify({'error': 'Programming language is required.'}), 400

    if not filename:
        exts = {'python': 'main.py', 'javascript': 'index.js', 'java': 'Main.java', 'cpp': 'main.cpp'}
        filename = exts.get(language, 'file.txt')

    try:
        # Run Static Analysis
        result = analyze_code(code, language, filename)
        
        # Save to SQLite database
        scan_id = save_scan(
            filename=filename,
            language=language,
            code=code,
            quality_score=result['quality_score'],
            security_score=result['security_score'],
            maintainability_score=result['maintainability_score'],
            performance_score=result['performance_score'],
            overall_score=result['overall_score'],
            errors_count=result['errors_count'],
            warnings_count=result['warnings_count'],
            suggestions_count=result['suggestions_count'],
            issues=result['issues'],
            metrics_json=json.dumps({
                'maintainability_index': result['maintainability_index'],
                'readability_index': result['readability_index'],
                'technical_debt_score': result['technical_debt_score'],
                'risk_score': result['risk_score'],
                'security_compliance_score': result['security_compliance_score'],
                'scan_duration': result['scan_duration'],
                'analyzer_version': result['analyzer_version'],
                'rules_executed': result['rules_executed'],
                'audit_timestamp': result['audit_timestamp'],
                'executive_recommendation': result['executive_recommendation'],
                'compliance_status': result['compliance_status']
            })
        )
        
        result['scan_id'] = scan_id
        return jsonify(result)
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'error': f'Analysis failed: {str(e)}'}), 500

@app.route('/api/history', methods=['GET'])
def api_history():
    try:
        scans = get_scans(limit=50)
        return jsonify(scans)
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/stats', methods=['GET'])
def api_stats():
    try:
        stats = get_stats()
        return jsonify(stats)
    except Exception as e:
        return jsonify({'error': str(e)}), 500

def format_code_for_pdf(code_text):
    if not code_text:
        return ""
    escaped = code_text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
    lines = escaped.split('\n')
    formatted_lines = []
    for line in lines:
        leading_spaces_count = len(line) - len(line.lstrip(' '))
        line_content = line.lstrip(' ')
        formatted_lines.append('&nbsp;' * leading_spaces_count + line_content)
    return "<br/>".join(formatted_lines)

@app.route('/api/download-pdf/<int:scan_id>', methods=['GET'])
def api_download_pdf(scan_id):
    scan = get_scan_by_id(scan_id)
    if not scan:
        return "Scan report not found", 404
        
    try:
        is_repo_scan = scan.get('is_repo_scan', 0)
        metrics_data = json.loads(scan.get('metrics_json', '{}')) if scan.get('metrics_json') else {}
        
        # Load Scan Metadata
        scan_duration = metrics_data.get('scan_duration', '0.05')
        analyzer_version = metrics_data.get('analyzer_version', 'v2.4.0')
        rules_executed = metrics_data.get('rules_executed', 45)
        audit_timestamp = metrics_data.get('audit_timestamp', scan.get('timestamp'))
        
        # Load Compliance metrics
        maintainability_index = metrics_data.get('maintainability_index', scan.get('maintainability_score', 100))
        readability_index = metrics_data.get('readability_index', 100)
        technical_debt_score = metrics_data.get('technical_debt_score', 100)
        risk_score = metrics_data.get('risk_score', 0)
        security_compliance_score = metrics_data.get('security_compliance_score', scan.get('security_score', 100))
        
        # Repository Summary Section fields
        total_files = metrics_data.get('total_files', 1)
        total_loc = metrics_data.get('total_loc', len(scan.get('code', '').split('\n')))
        
        issues = scan['issues']
        overall_score = scan['overall_score']
        
        from analyzer import determine_risk_rating, determine_executive_recommendation, determine_compliance_status
        risk_rating = determine_risk_rating(overall_score)
        executive_recommendation = determine_executive_recommendation(overall_score)
        compliance_status = determine_compliance_status(overall_score, issues)
        
        total_issues = len(issues)
        critical_findings = sum(1 for x in issues if x.get('severity') == 'Critical')
        vulnerabilities_found = sum(1 for x in issues if x.get('category') == 'Security')
        recom_count = total_issues
        
        # Compliance Checks status
        has_critical_injection = any(x.get('category') == 'Security' and x.get('severity') == 'Critical' and 'injection' in x.get('message', '').lower() for x in issues)
        has_exposed_secrets = any(x.get('category') == 'Security' and 'secret' in x.get('message', '').lower() or 'password' in x.get('message', '').lower() for x in issues)
        
        owasp_status = "Non-Compliant" if has_critical_injection else "Compliant"
        cwe_status = "Non-Compliant" if has_exposed_secrets else "Compliant"
        coding_standard_status = "Compliant" if overall_score >= 60 else "Non-Compliant"

        # Generate PDF report using ReportLab
        buffer = BytesIO()
        doc = SimpleDocTemplate(
            buffer, pagesize=letter,
            rightMargin=36, leftMargin=36,
            topMargin=36, bottomMargin=36
        )
        
        styles = getSampleStyleSheet()
        
        title_style = ParagraphStyle(
            'DocTitle',
            parent=styles['Heading1'],
            fontSize=20,
            leading=24,
            textColor=colors.HexColor('#0f172a'),
            spaceAfter=12
        )
        
        section_style = ParagraphStyle(
            'SectionHeader',
            parent=styles['Heading2'],
            fontSize=12,
            leading=16,
            textColor=colors.HexColor('#1e293b'),
            spaceBefore=14,
            spaceAfter=6,
            keepWithNext=True
        )
        
        body_style = ParagraphStyle(
            'BodyText',
            parent=styles['Normal'],
            fontSize=9,
            leading=13,
            textColor=colors.HexColor('#334155')
        )

        bold_body_style = ParagraphStyle(
            'BoldBodyText',
            parent=styles['Normal'],
            fontSize=9,
            leading=13,
            fontName='Helvetica-Bold',
            textColor=colors.HexColor('#0f172a')
        )
        
        code_style = ParagraphStyle(
            'CodeSnippet',
            parent=styles['Normal'],
            fontName='Courier',
            fontSize=7.5,
            leading=9.5,
            textColor=colors.HexColor('#0f172a'),
            backColor=colors.HexColor('#f8fafc'),
            borderPadding=5,
            spaceBefore=4,
            spaceAfter=4
        )
        
        story = []
        
        # 1. Header Title
        story.append(Paragraph("AURA SecureCode Auditor - Enterprise Compliance Report", title_style))
        story.append(Spacer(1, 4))
        
        # 2. Scan Metadata Details
        metadata_data = [
            [
                Paragraph(f"<b>Target:</b> {scan['filename']}", body_style),
                Paragraph(f"<b>Analyzer Version:</b> {analyzer_version}", body_style)
            ],
            [
                Paragraph(f"<b>Language:</b> {scan['language'].upper()}", body_style),
                Paragraph(f"<b>Rules Executed:</b> {rules_executed} Checks", body_style)
            ],
            [
                Paragraph(f"<b>Audit Date:</b> {audit_timestamp}", body_style),
                Paragraph(f"<b>Scan Duration:</b> {scan_duration}s", body_style)
            ]
        ]
        metadata_table = Table(metadata_data, colWidths=[270, 270])
        metadata_table.setStyle(TableStyle([
            ('VALIGN', (0,0), (-1,-1), 'TOP'),
            ('BOTTOMPADDING', (0,0), (-1,-1), 2),
            ('TOPPADDING', (0,0), (-1,-1), 2),
            ('BACKGROUND', (0,0), (-1,-1), colors.HexColor('#f8fafc')),
            ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#cbd5e1')),
            ('TOPPADDING', (0,0), (-1,-1), 6),
            ('BOTTOMPADDING', (0,0), (-1,-1), 6),
            ('LEFTPADDING', (0,0), (-1,-1), 8),
        ]))
        story.append(Paragraph("Audit Scan Metadata", section_style))
        story.append(metadata_table)
        story.append(Spacer(1, 10))
        
        # Executive Recommendation Alert Box
        rec_colors = {
            'Approved for Production': ('#f0fdf4', '#bbf7d0', '#166534'),
            'Requires Review': ('#fffbeb', '#fef3c7', '#92400e'),
            'Deployment Blocked': ('#fef2f2', '#fecaca', '#991b1b')
        }
        bg, border, text_col = rec_colors.get(executive_recommendation, ('#f8fafc', '#cbd5e1', '#334155'))
        
        recommendation_text = (
            f"<b>EXECUTIVE RECOMMENDATION: {executive_recommendation.upper()}</b><br/>"
            f"The analyzed system has been rated with compliance level <b>{compliance_status}</b> "
            f"exhibiting risk scale <b>{risk_rating.upper()}</b>. "
        )
        if executive_recommendation == 'Deployment Blocked':
            recommendation_text += "Action required: Fix all critical security items before merging."
        elif executive_recommendation == 'Requires Review':
            recommendation_text += "Action required: Peer review and warning remediation requested."
        else:
            recommendation_text += "Secure build verified. Ready for staging/production release."

        rec_style = ParagraphStyle('RecStyle', parent=body_style, fontSize=9.5, leading=13.5, textColor=colors.HexColor(text_col))
        rec_table = Table([[Paragraph(recommendation_text, rec_style)]], colWidths=[540])
        rec_table.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,-1), colors.HexColor(bg)),
            ('BOX', (0,0), (-1,-1), 1, colors.HexColor(border)),
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
            ('TOPPADDING', (0,0), (-1,-1), 8),
            ('BOTTOMPADDING', (0,0), (-1,-1), 8),
            ('LEFTPADDING', (0,0), (-1,-1), 12),
            ('RIGHTPADDING', (0,0), (-1,-1), 12),
        ]))
        story.append(Paragraph("Executive Verdict", section_style))
        story.append(rec_table)
        story.append(Spacer(1, 10))

        # 3. EXECUTIVE SUMMARY SCORE GRID
        story.append(Paragraph("Executive Summary", section_style))
        exec_data = [
            [
                Paragraph(f"<font size=8.5 color='#64748b'><b>OVERALL SCORE</b></font><br/><br/><font size=20 color='#1e3a8a'><b>{overall_score}%</b></font>", body_style),
                Paragraph(f"<font size=8.5 color='#64748b'><b>RISK RATING</b></font><br/><br/><font size=11 color='{text_col}'><b>{risk_rating.upper()}</b></font>", body_style),
                Paragraph(f"<font size=8.5 color='#64748b'><b>COMPLIANCE STATUS</b></font><br/><br/><font size=11 color='{text_col}'><b>{compliance_status.upper()}</b></font>", body_style),
                Paragraph(f"<font size=8 color='#334155'>"
                          f"<b>Total Findings:</b> {total_issues}<br/>"
                          f"<b>Critical Findings:</b> {critical_findings}<br/>"
                          f"<b>Vulnerabilities:</b> {vulnerabilities_found}"
                          f"</font>", body_style)
            ]
        ]
        exec_table = Table(exec_data, colWidths=[120, 130, 130, 160])
        exec_table.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,-1), colors.HexColor('#f8fafc')),
            ('ALIGN', (0,0), (2,0), 'CENTER'),
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
            ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#cbd5e1')),
            ('TOPPADDING', (0,0), (-1,-1), 8),
            ('BOTTOMPADDING', (0,0), (-1,-1), 8),
            ('LEFTPADDING', (0,0), (-1,-1), 10),
        ]))
        story.append(exec_table)
        story.append(Spacer(1, 10))

        # 4. REPOSITORY SUMMARY SECTION
        story.append(Paragraph("Repository Summary", section_style))
        repo_data = [
            [Paragraph("<b>Dimension</b>", bold_body_style), Paragraph("<b>Value</b>", bold_body_style), Paragraph("<b>Status Notes</b>", bold_body_style)],
            [Paragraph("Files Scanned", body_style), Paragraph(str(total_files), body_style), Paragraph("Supported project file scopes analyzed recursively", body_style)],
            [Paragraph("Lines of Code (LOC)", body_style), Paragraph(str(total_loc), body_style), Paragraph("Volume of evaluated target source instructions", body_style)],
            [Paragraph("Vulnerabilities Found", body_style), Paragraph(str(vulnerabilities_found), body_style), Paragraph("Exposures flagged mapping to security check rules", body_style)],
            [Paragraph("Critical Findings", body_style), Paragraph(str(critical_findings), body_style), Paragraph("Severe risks requiring immediate developer remediation", body_style)],
            [Paragraph("Compliance Status", body_style), Paragraph(compliance_status, bold_body_style), Paragraph("Unified status based on overall and security bounds", body_style)]
        ]
        repo_table = Table(repo_data, colWidths=[150, 100, 290])
        repo_table.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#f1f5f9')),
            ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#cbd5e1')),
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
            ('TOPPADDING', (0,0), (-1,-1), 5),
            ('BOTTOMPADDING', (0,0), (-1,-1), 5),
            ('LEFTPADDING', (0,0), (-1,-1), 8),
        ]))
        story.append(repo_table)
        story.append(Spacer(1, 10))

        # 5. NEW METRICS (SCORE BREAKDOWN)
        story.append(Paragraph("Detailed Compliance Metrics", section_style))
        metrics_rows = [
            [Paragraph("<b>Metric Dimension</b>", bold_body_style), Paragraph("<b>Value</b>", bold_body_style), Paragraph("<b>Reference Rating</b>", bold_body_style)],
            [Paragraph("Maintainability Index (MI)", body_style), Paragraph(f"{maintainability_index}%", bold_body_style), Paragraph("Normalized index based on code complexity & anomalies", body_style)],
            [Paragraph("Readability Index", body_style), Paragraph(f"{readability_index}%", bold_body_style), Paragraph("Score based on PEP8 conventions, docstrings & naming checks", body_style)],
            [Paragraph("Technical Debt Score", body_style), Paragraph(f"{technical_debt_score}%", bold_body_style), Paragraph("Inverse ratio representing estimated remediation effort", body_style)],
            [Paragraph("Risk Score", body_style), Paragraph(f"{risk_score}%", bold_body_style), Paragraph("Percentage representing the code risk factor (100 - Compliance)", body_style)],
            [Paragraph("Security Compliance Score", body_style), Paragraph(f"{security_compliance_score}%", bold_body_style), Paragraph("Vulnerability prevention alignment to standard rules", body_style)]
        ]
        metrics_table = Table(metrics_rows, colWidths=[200, 100, 240])
        metrics_table.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#f1f5f9')),
            ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#cbd5e1')),
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
            ('TOPPADDING', (0,0), (-1,-1), 5),
            ('BOTTOMPADDING', (0,0), (-1,-1), 5),
            ('LEFTPADDING', (0,0), (-1,-1), 8),
        ]))
        story.append(metrics_table)
        story.append(Spacer(1, 10))

        # 6. COMPLIANCE STANDARDS CHECKLIST
        story.append(Paragraph("Security Compliance Standards Checks", section_style))
        compliance_rows = [
            [Paragraph("<b>Standard</b>", bold_body_style), Paragraph("<b>Status</b>", bold_body_style), Paragraph("<b>Criteria Checked</b>", bold_body_style)],
            [
                Paragraph("OWASP Top 10 Standards", body_style),
                Paragraph(f"<font color='{'green' if owasp_status == 'Compliant' else 'red'}'><b>{owasp_status}</b></font>", body_style),
                Paragraph("Scans for injection, auth bypasses, and data exposure", body_style)
            ],
            [
                Paragraph("CWE Common Weaknesses", body_style),
                Paragraph(f"<font color='{'green' if cwe_status == 'Compliant' else 'red'}'><b>{cwe_status}</b></font>", body_style),
                Paragraph("Scans for buffer bounds, loose typing, and hardcoded credentials", body_style)
            ],
            [
                Paragraph("Secure Coding Standards", body_style),
                Paragraph(f"<font color='{'green' if coding_standard_status == 'Compliant' else 'red'}'><b>{coding_standard_status}</b></font>", body_style),
                Paragraph("Validates overall codebase quality, error catches, and readability", body_style)
            ]
        ]
        compliance_table = Table(compliance_rows, colWidths=[180, 100, 260])
        compliance_table.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#f1f5f9')),
            ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#cbd5e1')),
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
            ('TOPPADDING', (0,0), (-1,-1), 5),
            ('BOTTOMPADDING', (0,0), (-1,-1), 5),
            ('LEFTPADDING', (0,0), (-1,-1), 8),
        ]))
        story.append(compliance_table)
        story.append(Spacer(1, 14))

        # 7. DETAILED REMEDIATION GUIDE
        story.append(Paragraph("Remediation & Recommendation Details", section_style))
        
        if not issues:
            story.append(Paragraph("No coding issues found. Code satisfies quality metrics.", body_style))
        else:
            for idx, issue in enumerate(issues, 1):
                severity = issue.get('severity', 'Medium')
                category = issue.get('category', 'Warning')
                line_no = issue.get('line', 'N/A')
                code_id = issue.get('code', 'AURA-01')
                msg = issue.get('message', '')
                explanation = issue.get('explanation', '')
                impact_text = issue.get('impact', 'Exposes code architecture to runtime bugs or inefficiencies.')
                recomm = issue.get('recommendation', '')
                fix_sample = issue.get('fix_example', '')

                severity_colors = {'Critical': '#ef4444', 'High': '#f97316', 'Medium': '#f59e0b', 'Low': '#3b82f6'}
                sev_color = severity_colors.get(severity, '#3b82f6')

                story.append(Paragraph(f"<b>Issue #{idx}: {msg}</b> (Line {line_no})", bold_body_style))
                
                # Meta categories line
                meta_line = [
                    [
                        Paragraph(f"<b>Severity:</b> <font color='{sev_color}'><b>{severity}</b></font>", body_style),
                        Paragraph(f"<b>Category:</b> {category}", body_style),
                        Paragraph(f"<b>Check Rule:</b> {code_id}", body_style)
                    ]
                ]
                meta_table = Table(meta_line, colWidths=[170, 170, 180])
                meta_table.setStyle(TableStyle([
                    ('VALIGN', (0,0), (-1,-1), 'TOP'),
                    ('BOTTOMPADDING', (0,0), (-1,-1), 2),
                    ('TOPPADDING', (0,0), (-1,-1), 2),
                ]))
                story.append(meta_table)
                story.append(Spacer(1, 3))

                # Technical info
                story.append(Paragraph(f"<b>Explanation:</b> {explanation}", body_style))
                story.append(Paragraph(f"<b>Impact Risk:</b> <font color='#ef4444'>{impact_text}</font>", body_style))
                story.append(Paragraph(f"<b>Fix Recommendation:</b> {recomm}", body_style))
                
                # Code blocks
                if fix_sample:
                    formatted_code = format_code_for_pdf(fix_sample)
                    story.append(Paragraph(formatted_code, code_style))

                story.append(Spacer(1, 10))
            
        doc.build(story)
        buffer.seek(0)
        
        clean_filename = scan['filename'].replace(' ', '_').replace('.', '_')
        download_name = f"aura_report_{clean_filename}_{scan['id']}.pdf"
        
        return send_file(
            buffer,
            mimetype='application/pdf',
            as_attachment=True,
            download_name=download_name
        )
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        return f"Error generating PDF: {str(e)}", 500

@app.route('/api/scan-repo', methods=['POST'])
def api_scan_repo():
    data = request.get_json() or {}
    path = data.get('path', '').strip()
    
    if not path:
        return jsonify({'error': 'Scan target path or repository URL is required.'}), 400
        
    try:
        is_git_url = path.startswith('http://') or path.startswith('https://') or path.startswith('git@')
        if is_git_url:
            results = scan_github_repository(path)
        else:
            results = scan_directory(path)
            
        if not results:
            return jsonify({'error': 'No supported source code files found at the target path.'}), 400
            
        filename = results.get('project_name', os.path.basename(path.rstrip('/\\')))
        if not filename:
            filename = "repository_scan"
            
        scan_id = save_scan(
            filename=filename,
            language='repository',
            code=path,
            quality_score=results['quality_score'],
            security_score=results['security_score'],
            maintainability_score=results['maintainability_score'],
            performance_score=results['performance_score'],
            overall_score=results['overall_score'],
            errors_count=results['errors_count'],
            warnings_count=results['warnings_count'],
            suggestions_count=results['suggestions_count'],
            issues=results['issues'],
            is_repo_scan=1,
            project_name=filename,
            repo_url=path if is_git_url else None,
            metrics_json=json.dumps({
                'maintainability_index': results['maintainability_index'],
                'readability_index': results['readability_index'],
                'technical_debt_score': results['technical_debt_score'],
                'risk_score': results['risk_score'],
                'security_compliance_score': results['security_compliance_score'],
                'total_files': results['total_files'],
                'total_loc': results['total_loc'],
                'language_distribution': results['language_distribution'],
                'scan_duration': results['scan_duration'],
                'analyzer_version': results['analyzer_version'],
                'rules_executed': results['rules_executed'],
                'audit_timestamp': results['audit_timestamp'],
                'executive_recommendation': results['executive_recommendation'],
                'compliance_status': results['compliance_status'],
                'vulnerabilities_found': results['vulnerabilities_found'],
                'critical_findings': results['critical_findings']
            }),
            heatmap_json=json.dumps(results['heatmap'])
        )
        
        results['scan_id'] = scan_id
        return jsonify(results)
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'error': f'Repository scan failed: {str(e)}'}), 500

@app.route('/api/download-excel/<int:scan_id>', methods=['GET'])
def api_download_excel(scan_id):
    scan = get_scan_by_id(scan_id)
    if not scan:
        return "Scan report not found", 404
        
    try:
        import openpyxl
        from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
        from openpyxl.utils import get_column_letter
        
        wb = openpyxl.Workbook()
        
        # Sheet 1: Executive Summary
        ws1 = wb.active
        ws1.title = "Executive Summary"
        ws1.views.sheetView[0].showGridLines = True
        
        # Styles
        title_font = Font(name='Segoe UI', size=16, bold=True, color='1E3A8A')
        header_font = Font(name='Segoe UI', size=11, bold=True, color='FFFFFF')
        header_fill = PatternFill(start_color='1E293B', end_color='1E293B', fill_type='solid')
        sub_fill = PatternFill(start_color='F1F5F9', end_color='F1F5F9', fill_type='solid')
        bold_font = Font(name='Segoe UI', size=10, bold=True)
        regular_font = Font(name='Segoe UI', size=10)
        
        ws1['A1'] = "AURA SecureCode Auditor - Executive Scan Summary"
        ws1['A1'].font = title_font
        ws1.row_dimensions[1].height = 30
        
        # Metadata
        ws1['A3'] = "Project / Repository Name:"
        ws1['A3'].font = bold_font
        ws1['B3'] = scan.get('project_name', scan.get('filename', 'N/A'))
        ws1['B3'].font = regular_font
        
        ws1['A4'] = "Target Platform / Path:"
        ws1['A4'].font = bold_font
        ws1['B4'] = scan.get('repo_url') or scan.get('code') or 'Local Scan'
        ws1['B4'].font = regular_font
        
        ws1['A5'] = "Scan Date:"
        ws1['A5'].font = bold_font
        ws1['B5'] = scan.get('timestamp', 'N/A')
        ws1['B5'].font = regular_font
        
        # Metrics Table
        ws1['A7'] = "Security & Quality KPI Scores"
        ws1['A7'].font = Font(name='Segoe UI', size=12, bold=True, color='0F172A')
        
        ws1['A8'] = "Audit Score Dimension"
        ws1['B8'] = "Score / Rating"
        for col in ('A8', 'B8'):
            ws1[col].font = header_font
            ws1[col].fill = header_fill
            ws1[col].alignment = Alignment(horizontal='center')
            
        metrics_rows = [
            ("Overall Audit Score", f"{scan['overall_score']}%"),
            ("Security Compliance Score", f"{scan['security_score']}%"),
            ("Code Quality Index", f"{scan['quality_score']}%"),
            ("Maintainability Rating", f"{scan['maintainability_score']}%"),
            ("Performance Rating", f"{scan['performance_score']}%"),
        ]
        
        for idx, (label, val) in enumerate(metrics_rows, 9):
            ws1.cell(row=idx, column=1, value=label).font = bold_font
            cell_v = ws1.cell(row=idx, column=2, value=val)
            cell_v.font = regular_font
            cell_v.alignment = Alignment(horizontal='center')
            ws1.cell(row=idx, column=1).fill = sub_fill
            
        # Sheet 2: Findings Details
        ws2 = wb.create_sheet(title="Audit Findings")
        ws2.views.sheetView[0].showGridLines = True
        
        headers = ["File Location", "Line", "Severity", "Rule Check ID", "Vulnerability Details", "OWASP Top 10", "CWE Mapping", "CVSS Score", "CVSS Vector"]
        ws2.row_dimensions[1].height = 24
        
        for col_idx, header in enumerate(headers, 1):
            cell = ws2.cell(row=1, column=col_idx, value=header)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = Alignment(horizontal='center', vertical='center')
            
        issues = json.loads(scan['issues_json'])
        for idx, issue in enumerate(issues, 2):
            compliance = issue.get('compliance', {})
            ws2.cell(row=idx, column=1, value=issue.get('file_path', scan['filename'])).font = regular_font
            ws2.cell(row=idx, column=2, value=issue.get('line', 'N/A')).font = regular_font
            
            sev_cell = ws2.cell(row=idx, column=3, value=issue.get('severity', 'Medium'))
            sev_cell.font = bold_font
            sev_cell.alignment = Alignment(horizontal='center')
            
            sev = issue.get('severity', 'Medium')
            if sev == 'Critical':
                sev_cell.fill = PatternFill(start_color='FEE2E2', end_color='FEE2E2', fill_type='solid')
                sev_cell.font = Font(name='Segoe UI', size=10, bold=True, color='991B1B')
            elif sev == 'High':
                sev_cell.fill = PatternFill(start_color='FFEDD5', end_color='FFEDD5', fill_type='solid')
                sev_cell.font = Font(name='Segoe UI', size=10, bold=True, color='9A3412')
            elif sev == 'Medium':
                sev_cell.fill = PatternFill(start_color='FEF3C7', end_color='FEF3C7', fill_type='solid')
                sev_cell.font = Font(name='Segoe UI', size=10, bold=True, color='92400E')
            else:
                sev_cell.fill = PatternFill(start_color='EFF6FF', end_color='EFF6FF', fill_type='solid')
                sev_cell.font = Font(name='Segoe UI', size=10, bold=True, color='1E40AF')
                
            ws2.cell(row=idx, column=4, value=issue.get('code', 'AURA-01')).font = regular_font
            ws2.cell(row=idx, column=5, value=issue.get('message', '')).font = regular_font
            ws2.cell(row=idx, column=6, value=compliance.get('owasp', 'N/A')).font = regular_font
            ws2.cell(row=idx, column=7, value=compliance.get('cwe', 'N/A')).font = regular_font
            
            score_cell = ws2.cell(row=idx, column=8, value=compliance.get('cvss_score', 0))
            score_cell.font = regular_font
            score_cell.alignment = Alignment(horizontal='center')
            
            ws2.cell(row=idx, column=9, value=compliance.get('cvss_vector', 'N/A')).font = regular_font
            
        # Resize column widths dynamically
        for ws in (ws1, ws2):
            for col in ws.columns:
                max_len = 0
                col_letter = get_column_letter(col[0].column)
                for cell in col:
                    if cell.value:
                        max_len = max(max_len, len(str(cell.value)))
                ws.column_dimensions[col_letter].width = max(max_len + 3, 12)
                
        excel_buffer = BytesIO()
        wb.save(excel_buffer)
        excel_buffer.seek(0)
        
        clean_name = scan.get('filename', 'aura_scan').replace(' ', '_').replace('.', '_')
        download_name = f"aura_audit_{clean_name}_{scan['id']}.xlsx"
        
        return send_file(
            excel_buffer,
            mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            as_attachment=True,
            download_name=download_name
        )
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        return f"Error compiling Excel report: {str(e)}", 500

@app.route('/api/download-json/<int:scan_id>', methods=['GET'])
def api_download_json(scan_id):
    scan = get_scan_by_id(scan_id)
    if not scan:
        return "Scan report not found", 404
        
    try:
        scan_dict = dict(scan)
        scan_dict['issues'] = json.loads(scan_dict['issues_json'])
        if scan_dict.get('metrics_json'):
            scan_dict['metrics'] = json.loads(scan_dict['metrics_json'])
        if scan_dict.get('heatmap_json'):
            scan_dict['heatmap'] = json.loads(scan_dict['heatmap_json'])
            
        json_buffer = BytesIO()
        json_buffer.write(json.dumps(scan_dict, indent=4).encode('utf-8'))
        json_buffer.seek(0)
        
        clean_name = scan['filename'].replace(' ', '_').replace('.', '_')
        download_name = f"aura_report_{clean_name}_{scan['id']}.json"
        
        return send_file(
            json_buffer,
            mimetype='application/json',
            as_attachment=True,
            download_name=download_name
        )
    except Exception as e:
        return f"Error downloading JSON report: {str(e)}", 500

@app.route('/api/download-html/<int:scan_id>', methods=['GET'])
def api_download_html(scan_id):
    scan = get_scan_by_id(scan_id)
    if not scan:
        return "Scan report not found", 404
        
    try:
        issues = json.loads(scan['issues_json'])
        metrics = {}
        if scan.get('metrics_json'):
            metrics = json.loads(scan['metrics_json'])
            
        results = {
            'overall_score': scan['overall_score'],
            'security_score': scan['security_score'],
            'maintainability_index': metrics.get('maintainability_index', 100),
            'total_files': metrics.get('total_files', 1),
            'total_loc': metrics.get('total_loc', 0),
            'errors_count': scan['errors_count'],
            'warnings_count': scan['warnings_count'],
            'risk_rating': determine_risk_rating(scan['overall_score']),
            'issues': issues
        }
        
        html_report = generate_standalone_html(results)
        
        html_buffer = BytesIO()
        html_buffer.write(html_report.encode('utf-8'))
        html_buffer.seek(0)
        
        clean_name = scan['filename'].replace(' ', '_').replace('.', '_')
        download_name = f"aura_report_{clean_name}_{scan['id']}.html"
        
        return send_file(
            html_buffer,
            mimetype='text/html',
            as_attachment=True,
            download_name=download_name
        )
    except Exception as e:
        import traceback
        traceback.print_exc()
        return f"Error generating HTML report: {str(e)}", 500

@app.route('/api/scan/<int:scan_id>', methods=['GET'])
def api_scan_details(scan_id):
    scan = get_scan_by_id(scan_id)
    if not scan:
        return jsonify({'error': 'Scan record not found.'}), 404
    try:
        scan_dict = dict(scan)
        scan_dict['issues'] = json.loads(scan_dict['issues_json'])
        if scan_dict.get('metrics_json'):
            scan_dict['metrics'] = json.loads(scan_dict['metrics_json'])
        else:
            scan_dict['metrics'] = {}
        if scan_dict.get('heatmap_json'):
            scan_dict['heatmap'] = json.loads(scan_dict['heatmap_json'])
        else:
            scan_dict['heatmap'] = []
        return jsonify(scan_dict)
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/compare/<int:scan_id_1>/<int:scan_id_2>', methods=['GET'])
def api_compare_scans(scan_id_1, scan_id_2):
    scan1 = get_scan_by_id(scan_id_1)
    scan2 = get_scan_by_id(scan_id_2)
    if not scan1 or not scan2:
        return jsonify({'error': 'One or both scan records not found.'}), 404
        
    try:
        issues1 = json.loads(scan1['issues_json'])
        issues2 = json.loads(scan2['issues_json'])
        
        def make_key(issue):
            return (issue.get('file_path', ''), issue.get('line', 1), issue.get('code', ''))
            
        keys1 = {make_key(x): x for x in issues1}
        keys2 = {make_key(x): x for x in issues2}
        
        new_keys = set(keys2.keys()) - set(keys1.keys())
        resolved_keys = set(keys1.keys()) - set(keys2.keys())
        unchanged_keys = set(keys1.keys()) & set(keys2.keys())
        
        new_issues = [keys2[k] for k in new_keys]
        resolved_issues = [keys1[k] for k in resolved_keys]
        unchanged_issues = [keys1[k] for k in unchanged_keys]
        
        return jsonify({
            'project_name': scan2.get('project_name') or scan2.get('filename', 'N/A'),
            'scan_1_id': scan_id_1,
            'scan_2_id': scan_id_2,
            'scan_1_score': scan1['overall_score'],
            'scan_2_score': scan2['overall_score'],
            'scan_1_date': scan1['timestamp'],
            'scan_2_date': scan2['timestamp'],
            'new_issues_count': len(new_issues),
            'resolved_issues_count': len(resolved_issues),
            'unchanged_issues_count': len(unchanged_issues),
            'new_issues': new_issues,
            'resolved_issues': resolved_issues,
            'delta_overall_score': scan2['overall_score'] - scan1['overall_score']
        })
    except Exception as e:
        return jsonify({'error': f'Comparison failed: {str(e)}'}), 500

if __name__ == '__main__':
    app.run(debug=True, host='127.0.0.1', port=5000)
