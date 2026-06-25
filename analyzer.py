import os
import subprocess
import tempfile
import json
import re

# Import modular language analyzers
from python_analyzer import analyze_python
from javascript_analyzer import analyze_javascript
from typescript_analyzer import analyze_typescript
from java_analyzer import analyze_java
from cpp_analyzer import analyze_cpp

def calculate_technical_debt(issues):
    total_mins = 0
    for issue in issues:
        category = issue.get('category', 'Warning')
        severity = issue.get('severity', 'Medium')
        
        if severity == 'Critical':
            total_mins += 120  # +2 hours
        elif category == 'Performance':
            total_mins += 60   # +1 hour
        elif severity == 'High' or category == 'Error':
            total_mins += 60   # +1 hour
        elif severity == 'Medium' or category == 'Warning':
            total_mins += 30   # +30 minutes
        else:
            total_mins += 15   # +15 minutes for Low/Best Practice
            
    if total_mins == 0:
        return 0, "0m"
    elif total_mins < 60:
        return total_mins, f"{total_mins}m"
    else:
        hours = total_mins // 60
        mins = total_mins % 60
        if mins == 0:
            return total_mins, f"{hours}h"
        else:
            return total_mins, f"{hours}h {mins}m"

def determine_complexity_rating(complexity_score):
    if complexity_score >= 85:
        return "Low"
    elif complexity_score >= 60:
        return "Medium"
    return "High"

def calculate_readability_score(issues):
    readability = 100
    for issue in issues:
        code = issue.get('code', '')
        msg = issue.get('message', '').lower()
        
        # 1. Long lines (-5)
        if code == 'PY-B010' or 'line too long' in msg:
            readability -= 5
        # 2. Bad naming (-5)
        elif code in ('PY-B008', 'JS-B008', 'JAVA-B008', 'CPP-B008') or 'naming convention' in msg or 'convention' in msg or 'camelcase' in msg or 'snake_case' in msg or 'camelcase' in msg:
            readability -= 5
        # 3. Print debug (-3)
        elif code in ('PY-B005', 'JS-B005', 'JAVA-B005') or 'print statement' in msg or 'console.log' in msg or 'system.out.print' in msg or 'system.out.println' in msg:
            readability -= 3
        # 4. Hardcoded secrets (-5)
        elif code in ('PY-S002', 'JS-S003', 'JAVA-S001', 'CPP-S003') or 'hardcoded' in msg or 'secret' in msg or 'credential' in msg:
            readability -= 5
        # 5. Generic exception (-5)
        elif code == 'PY-B007' or 'generic exception' in msg:
            readability -= 5
        # 6. Dynamic command/eval execution (-10)
        elif code in ('PY-S001', 'PY-S004', 'PY-S005', 'JS-S001', 'CPP-S001') or 'eval(' in msg or 'os.system' in msg or 'subprocess' in msg or 'shell' in msg or 'gets(' in msg:
            readability -= 10
            
    return max(10, min(100, readability))

def determine_risk_rating(score):
    if score >= 80:
        return "Low Risk"
    elif score >= 60:
        return "Moderate Risk"
    elif score >= 40:
        return "High Risk"
    return "Critical"

def determine_executive_recommendation(score):
    if score >= 80:
        return "Approved for Production"
    elif score >= 60:
        return "Requires Review"
    return "Deployment Blocked"

def determine_compliance_status(score, issues):
    critical_security = sum(1 for x in issues if x.get('category') == 'Security' and x.get('severity') == 'Critical')
    if score < 60 or critical_security > 0:
        return "Non-Compliant"
    elif score >= 80:
        return "Compliant"
    else:
        return "Warning"

COMPLIANCE_MAP = {
    # Python
    'PY-S001': {'owasp': 'A03:2021-Injection', 'cwe': 'CWE-95', 'cvss_score': 9.8, 'cvss_vector': 'CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:C/C:H/I:H/A:H'},
    'PY-S002': {'owasp': 'A07:2021-Identification Failures', 'cwe': 'CWE-798', 'cvss_score': 8.9, 'cvss_vector': 'CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:N'},
    'PY-S003': {'owasp': 'A03:2021-Injection', 'cwe': 'CWE-89', 'cvss_score': 8.8, 'cvss_vector': 'CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H'},
    'PY-S004': {'owasp': 'A03:2021-Injection', 'cwe': 'CWE-78', 'cvss_score': 9.8, 'cvss_vector': 'CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:C/C:H/I:H/A:H'},
    'PY-S005': {'owasp': 'A03:2021-Injection', 'cwe': 'CWE-78', 'cvss_score': 9.8, 'cvss_vector': 'CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:C/C:H/I:H/A:H'},
    'PY-E002': {'owasp': 'A04:2021-Insecure Design', 'cwe': 'CWE-369', 'cvss_score': 4.0, 'cvss_vector': 'CVSS:3.1/AV:N/AC:H/PR:N/UI:N/S:U/C:N/I:N/A:L'},
    'PY-W001': {'owasp': 'A04:2021-Insecure Design', 'cwe': 'CWE-391', 'cvss_score': 4.3, 'cvss_vector': 'CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:N/I:N/A:L'},
    'PY-W002': {'owasp': 'A04:2021-Insecure Design', 'cwe': 'CWE-835', 'cvss_score': 7.5, 'cvss_vector': 'CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:N/I:N/A:H'},
    'PY-B007': {'owasp': 'A04:2021-Insecure Design', 'cwe': 'CWE-397', 'cvss_score': 3.3, 'cvss_vector': 'CVSS:3.1/AV:N/AC:H/PR:N/UI:N/S:U/C:N/I:N/A:L'},
    'PY-B005': {'owasp': 'A09:2021-Security Logging', 'cwe': 'CWE-489', 'cvss_score': 3.3, 'cvss_vector': 'CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:L/I:N/A:N'},
    'PY-B006': {'owasp': 'A04:2021-Insecure Design', 'cwe': 'CWE-248', 'cvss_score': 5.3, 'cvss_vector': 'CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:N/I:N/A:L'},
    
    # JS / TS
    'JS-S001': {'owasp': 'A03:2021-Injection', 'cwe': 'CWE-95', 'cvss_score': 9.8, 'cvss_vector': 'CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:C/C:H/I:H/A:H'},
    'JS-S002': {'owasp': 'A03:2021-Injection', 'cwe': 'CWE-79', 'cvss_score': 6.1, 'cvss_vector': 'CVSS:3.1/AV:N/AC:L/PR:N/UI:R/S:C/C:L/I:L/A:N'},
    'JS-S003': {'owasp': 'A07:2021-Identification Failures', 'cwe': 'CWE-798', 'cvss_score': 8.9, 'cvss_vector': 'CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:N'},
    'JS-S006': {'owasp': 'A03:2021-Injection', 'cwe': 'CWE-79', 'cvss_score': 6.1, 'cvss_vector': 'CVSS:3.1/AV:N/AC:L/PR:N/UI:R/S:C/C:L/I:L/A:N'},
    'JS-S007': {'owasp': 'A02:2021-Cryptographic Failures', 'cwe': 'CWE-922', 'cvss_score': 7.5, 'cvss_vector': 'CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:N/A:N'},
    
    'TS-S001': {'owasp': 'A03:2021-Injection', 'cwe': 'CWE-95', 'cvss_score': 9.8, 'cvss_vector': 'CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:C/C:H/I:H/A:H'},
    'TS-S002': {'owasp': 'A03:2021-Injection', 'cwe': 'CWE-79', 'cvss_score': 6.1, 'cvss_vector': 'CVSS:3.1/AV:N/AC:L/PR:N/UI:R/S:C/C:L/I:L/A:N'},
    'TS-S003': {'owasp': 'A07:2021-Identification Failures', 'cwe': 'CWE-798', 'cvss_score': 8.9, 'cvss_vector': 'CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:N'},
    'TS-S006': {'owasp': 'A03:2021-Injection', 'cwe': 'CWE-79', 'cvss_score': 6.1, 'cvss_vector': 'CVSS:3.1/AV:N/AC:L/PR:N/UI:R/S:C/C:L/I:L/A:N'},
    'TS-S007': {'owasp': 'A02:2021-Cryptographic Failures', 'cwe': 'CWE-922', 'cvss_score': 7.5, 'cvss_vector': 'CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:N/A:N'},
    'TS-B009': {'owasp': 'A04:2021-Insecure Design', 'cwe': 'CWE-1061', 'cvss_score': 2.0, 'cvss_vector': 'CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:N/I:N/A:N'},

    # Java
    'JAVA-S001': {'owasp': 'A07:2021-Identification Failures', 'cwe': 'CWE-798', 'cvss_score': 8.9, 'cvss_vector': 'CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:N'},
    'JAVA-S003': {'owasp': 'A03:2021-Injection', 'cwe': 'CWE-89', 'cvss_score': 8.8, 'cvss_vector': 'CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H'},
    'JAVA-W001': {'owasp': 'A04:2021-Insecure Design', 'cwe': 'CWE-391', 'cvss_score': 4.3, 'cvss_vector': 'CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:N/I:N/A:L'},
    'JAVA-W002': {'owasp': 'A04:2021-Insecure Design', 'cwe': 'CWE-597', 'cvss_score': 5.3, 'cvss_vector': 'CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:N/I:L/A:N'},
    'JAVA-B005': {'owasp': 'A09:2021-Security Logging', 'cwe': 'CWE-489', 'cvss_score': 3.3, 'cvss_vector': 'CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:L/I:N/A:N'},
    'JAVA-P001': {'owasp': 'A04:2021-Insecure Design', 'cwe': 'CWE-400', 'cvss_score': 7.5, 'cvss_vector': 'CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:N/I:N/A:H'},

    # C / C++
    'CPP-S001': {'owasp': 'A06:2021-Vulnerable Components', 'cwe': 'CWE-120', 'cvss_score': 9.8, 'cvss_vector': 'CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H'},
    'CPP-S002': {'owasp': 'A06:2021-Vulnerable Components', 'cwe': 'CWE-120', 'cvss_score': 9.8, 'cvss_vector': 'CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H'},
    'CPP-S003': {'owasp': 'A07:2021-Identification Failures', 'cwe': 'CWE-798', 'cvss_score': 8.9, 'cvss_vector': 'CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:N'},
    'CPP-S004': {'owasp': 'A06:2021-Vulnerable Components', 'cwe': 'CWE-120', 'cvss_score': 8.8, 'cvss_vector': 'CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H'},
    'CPP-E002': {'owasp': 'A04:2021-Insecure Design', 'cwe': 'CWE-476', 'cvss_score': 7.5, 'cvss_vector': 'CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:N/I:N/A:H'},
    'CPP-P001': {'owasp': 'A04:2021-Insecure Design', 'cwe': 'CWE-401', 'cvss_score': 5.5, 'cvss_vector': 'CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:N/I:N/A:L'}
}

def analyze_code(code, language, filename=None):
    import time
    from datetime import datetime
    start_time = time.time()

    if not filename:
        exts = {
            'python': 'main.py',
            'javascript': 'index.js',
            'typescript': 'index.ts',
            'java': 'Main.java',
            'cpp': 'main.cpp'
        }
        filename = 'temp_code' + exts.get(language, '.txt')

    issues = []
    tools_used = ["AURA Static Analyzer"]

    complexity_details = {
        'cyclomatic_complexity': 1,
        'loop_count': 0,
        'max_nesting_depth': 0,
        'average_complexity': 1
    }

    # 1. Run local heuristics analyzer
    if language == 'python':
        heuristic_issues, complexity_details = analyze_python(code)
    elif language == 'javascript':
        heuristic_issues, complexity_details = analyze_javascript(code)
    elif language == 'typescript':
        heuristic_issues, complexity_details = analyze_typescript(code)
    elif language == 'java':
        heuristic_issues, complexity_details = analyze_java(code)
    elif language == 'cpp':
        heuristic_issues, complexity_details = analyze_cpp(code)
    else:
        heuristic_issues = []

    # 2. Run external command line linters to enrich data if available
    external_issues = []
    if language == 'python':
        ext_issues, ext_tools = run_external_python_linters(code, filename)
        external_issues.extend(ext_issues)
        tools_used.extend(ext_tools)
    elif language in ('javascript', 'typescript'):
        ext_issues, ext_tools = run_external_javascript_linters(code, filename)
        external_issues.extend(ext_issues)
        tools_used.extend(ext_tools)
    elif language == 'cpp':
        ext_issues, ext_tools = run_external_cpp_linters(code, filename)
        external_issues.extend(ext_issues)
        tools_used.extend(ext_tools)

    # 3. Merge findings
    issues = merge_issue_lists(heuristic_issues, external_issues)
    issues.sort(key=lambda x: x.get('line', 1))

    # 4. Calculate redesign scores
    security_score = 100
    quality_score = 100
    performance_score = 100

    errors_count = 0
    warnings_count = 0
    suggestions_count = 0

    critical_security_count = 0
    high_security_count = 0
    missing_documentation_count = 0
    missing_error_handling_count = 0
    long_functions_count = 0
    nested_loops_count = 0
    complex_functions_count = 0

    for issue in issues:
        category = issue.get('category', 'Warning')
        severity = issue.get('severity', 'Medium')
        code_id = issue.get('code', '')
        msg = issue.get('message', '').lower()

        # Update indicators counts
        if category == 'Error' or severity == 'High':
            errors_count += 1
        elif category == 'Warning' or severity == 'Medium':
            warnings_count += 1
        elif category in ('Best Practice', 'Performance') or severity == 'Low':
            suggestions_count += 1

        # A: Security Score
        if category == 'Security':
            if severity == 'Critical':
                security_score -= 25
            elif severity == 'High':
                security_score -= 15
            elif severity == 'Medium':
                security_score -= 10
            elif severity == 'Low':
                security_score -= 5

        # B: Quality Score
        if category == 'Error' or (category == 'Security' and severity in ('Critical', 'High')):
            quality_score -= 15
        elif category == 'Warning' or (category == 'Security' and severity == 'Medium'):
            quality_score -= 10
        elif category in ('Best Practice', 'Performance') or (category == 'Security' and severity == 'Low'):
            quality_score -= 5

        # Maintainability breakdown counts (exact user criteria mapping)
        if category == 'Security' and severity == 'Critical':
            critical_security_count += 1
        elif category == 'Security' and severity == 'High':
            high_security_count += 1
        
        if code_id == 'PY-B009' or 'docstring' in msg or 'documentation' in msg or 'missing documentation' in msg or 'missing docstring' in msg:
            missing_documentation_count += 1
            
        if code_id in ('PY-W001', 'JAVA-W001') or 'empty except' in msg or 'empty catch' in msg or 'missing exception handling' in msg or 'missing error handling' in msg:
            missing_error_handling_count += 1
            
        if code_id == 'PY-B002' or 'too long' in msg or 'long function' in msg or 'length exceeds' in msg:
            long_functions_count += 1
            
        if code_id in ('PY-P002', 'JAVA-P002', 'JS-P001', 'CPP-P002', 'TS-P001') or 'nested loop' in msg:
            nested_loops_count += 1
            
        if code_id in ('PY-M001', 'JS-M001', 'JAVA-M001', 'CPP-M001', 'TS-M001') or 'complexity' in msg or 'complex' in msg:
            complex_functions_count += 1

        # D: Performance Score
        if code_id in ('PY-P002', 'JAVA-P002', 'JS-P001') or 'nested loop' in msg:
            performance_score -= 10
        elif 'unnecessary loop' in msg:
            performance_score -= 5
        elif 'repeated computation' in msg:
            performance_score -= 10
        elif code_id in ('CPP-P001', 'JAVA-P001') or 'leak' in msg:
            performance_score -= 15
        elif 'inefficient lookup' in msg or 'inefficient search' in msg:
            performance_score -= 10

    # C: Maintainability Score Calculation (using exactly the requested formula)
    maintainability_score = (
        100
        - (critical_security_count * 10)
        - (high_security_count * 5)
        - (missing_documentation_count * 5)
        - (missing_error_handling_count * 5)
        - (long_functions_count * 10)
        - (nested_loops_count * 10)
        - (complex_functions_count * 15)
    )

    # Bounds check individual scores
    security_score = max(0, min(100, security_score))
    quality_score = max(0, min(100, quality_score))
    maintainability_score = max(0, min(100, maintainability_score))
    performance_score = max(0, min(100, performance_score))

    # Overall Score Formula
    overall_score = (
        security_score * 0.40 +
        quality_score * 0.25 +
        maintainability_score * 0.20 +
        performance_score * 0.15
    )
    overall_score = int(round(overall_score))
    overall_score = max(0, min(100, overall_score))

    risk_rating = determine_risk_rating(overall_score)
    debt_mins, tech_debt_str = calculate_technical_debt(issues)

    # Complexity Score Calculation
    cyclomatic_complexity = complexity_details.get('cyclomatic_complexity', 1)
    loop_count = complexity_details.get('loop_count', 0)
    max_nesting_depth = complexity_details.get('max_nesting_depth', 0)
    
    complexity_score = 100
    if cyclomatic_complexity > 10:
        complexity_score -= 30
    elif cyclomatic_complexity > 7:
        complexity_score -= 15
    elif cyclomatic_complexity > 4:
        complexity_score -= 5

    if loop_count > 5:
        complexity_score -= 20
    elif loop_count > 2:
        complexity_score -= 10
    elif loop_count > 0:
        complexity_score -= 5

    if max_nesting_depth > 3:
        complexity_score -= 30
    elif max_nesting_depth > 2:
        complexity_score -= 15
    elif max_nesting_depth > 1:
        complexity_score -= 5

    complexity_score = max(10, min(100, complexity_score))
    complexity_rating = determine_complexity_rating(complexity_score)
    
    readability_score = calculate_readability_score(issues)

    # Enrich issues with compliance mappings
    for issue in issues:
        code_id = issue.get('code', '')
        compliance = COMPLIANCE_MAP.get(code_id, {
            'owasp': 'A04:2021-Insecure Design',
            'cwe': 'CWE-398',
            'cvss_score': 3.3,
            'cvss_vector': 'CVSS:3.1/AV:L/AC:L/PR:L/UI:N/S:U/C:N/I:L/A:N'
        })
        issue['compliance'] = compliance

    duration = time.time() - start_time

    return {
        'quality_score': int(quality_score),
        'security_score': int(security_score),
        'maintainability_score': int(maintainability_score),
        'performance_score': int(performance_score),
        'overall_score': int(overall_score),
        'risk_rating': risk_rating,
        'tech_debt_str': tech_debt_str,
        'complexity_rating': complexity_rating,
        'complexity_score': int(complexity_score),
        'complexity_details': complexity_details,
        'readability_score': readability_score,
        'errors_count': errors_count,
        'warnings_count': warnings_count,
        'suggestions_count': suggestions_count,
        'issues': issues,
        'tools_used': list(set(tools_used)),
        
        # New compliance metrics
        'maintainability_index': int(maintainability_score),
        'readability_index': int(readability_score),
        'technical_debt_score': int(max(0, 100 - (debt_mins // 6))),
        'risk_score': 100 - overall_score,
        'security_compliance_score': int(security_score),
        
        # Scan metadata
        'scan_duration': round(duration, 3),
        'analyzer_version': "v2.4.0",
        'rules_executed': 45,
        'audit_timestamp': datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        'executive_recommendation': determine_executive_recommendation(overall_score),
        'compliance_status': determine_compliance_status(overall_score, issues)
    }

def merge_issue_lists(primary, secondary):
    merged = list(primary)
    primary_lines_and_codes = {(x.get('line'), x.get('code')): x for x in primary}

    for issue in secondary:
        line = issue.get('line')
        code = issue.get('code')
        if (line, code) in primary_lines_and_codes:
            continue
        if any(x.get('line') == line and x.get('category') == issue.get('category') for x in primary):
            continue
        merged.append(issue)

    return merged

# ==========================================
# EXTERNAL PYTHON LINTERS WRAPPER
# ==========================================
def run_external_python_linters(code, filename):
    issues = []
    tools = []
    
    with tempfile.TemporaryDirectory() as tmpdir:
        filepath = os.path.join(tmpdir, filename)
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(code)
            
        try:
            result = subprocess.run(
                ['flake8', filepath, '--format=%(row)d:%(col)d:%(code)s:%(text)s'],
                capture_output=True, text=True, check=False
            )
            if result.stdout:
                tools.append("Flake8")
                for line in result.stdout.strip().split('\n'):
                    match = re.match(r'(\d+):(\d+):([A-Z0-9]+):(.*)', line)
                    if match:
                        l_num, col, err_code, text = match.groups()
                        category = "Warning"
                        severity = "Medium"
                        if err_code.startswith('E9') or err_code.startswith('F82'):
                            category = "Error"
                            severity = "High"
                        elif err_code.startswith('W'):
                            category = "Best Practice"
                            severity = "Low"
                            
                        issues.append({
                            'category': category,
                            'line': int(l_num),
                            'severity': severity,
                            'code': err_code,
                            'message': f"Flake8 Style: {text.strip()}",
                            'explanation': f"Flake8 check standard style formatting warning: [{err_code}] {text.strip()}.",
                            'recommendation': "Modify syntax line variables according to PEP8 styling standards.",
                            'fix_example': "# Align styling rules",
                            'impact': "Slightly reduces code layout consistency and general readability."
                        })
        except FileNotFoundError:
            pass

        try:
            result = subprocess.run(
                ['pylint', '--output-format=json', filepath],
                capture_output=True, text=True, check=False
            )
            if result.stdout:
                tools.append("Pylint")
                try:
                    pylint_data = json.loads(result.stdout)
                    for item in pylint_data:
                        msg_type = item.get('type')
                        category = "Warning"
                        severity = "Medium"
                        if msg_type in ('error', 'fatal'):
                            category = "Error"
                            severity = "High"
                        elif msg_type == 'convention':
                            category = "Best Practice"
                            severity = "Low"
                        elif msg_type == 'refactor':
                            category = "Performance"
                            severity = "Low"
                            
                        issues.append({
                            'category': category,
                            'line': item.get('line', 1),
                            'severity': severity,
                            'code': item.get('message-id', 'PYL-W01'),
                            'message': f"Pylint: {item.get('message')}",
                            'explanation': f"Pylint diagnostic check: [{item.get('symbol')}] {item.get('message')}.",
                            'recommendation': "Review code structure according to Pylint guidelines.",
                            'fix_example': "# Pylint suggestion fix",
                            'impact': "Increases technical debt and risks introduction of code smells."
                        })
                except json.JSONDecodeError:
                    pass
        except FileNotFoundError:
            pass

        try:
            result = subprocess.run(
                ['bandit', '-f', 'json', filepath],
                capture_output=True, text=True, check=False
            )
            if result.stdout:
                tools.append("Bandit")
                try:
                    bandit_data = json.loads(result.stdout)
                    for result_item in bandit_data.get('results', []):
                        severity_map = {'HIGH': 'Critical', 'MEDIUM': 'High', 'LOW': 'Medium'}
                        severity = severity_map.get(result_item.get('issue_severity'), 'Medium')
                        issues.append({
                            'category': "Security",
                            'line': result_item.get('line_number', 1),
                            'severity': severity,
                            'code': result_item.get('test_id'),
                            'message': f"Bandit Security: {result_item.get('issue_text')}",
                            'explanation': f"Bandit security scanner warning: {result_item.get('issue_text')}. Severity: {result_item.get('issue_severity')}.",
                            'recommendation': "Refactor logic according to security guidelines.",
                            'fix_example': "# Secure configuration fix",
                            'impact': "Exposes the deployment to security vulnerabilities and access leaks."
                        })
                except json.JSONDecodeError:
                    pass
        except FileNotFoundError:
            pass
            
    return issues, tools

# ==========================================
# EXTERNAL JAVASCRIPT LINTER WRAPPER
# ==========================================
def run_external_javascript_linters(code, filename):
    issues = []
    tools = []
    
    with tempfile.TemporaryDirectory() as tmpdir:
        filepath = os.path.join(tmpdir, filename)
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(code)
            
        try:
            result = subprocess.run(
                ['npx', 'eslint', '--format=json', filepath],
                shell=True, capture_output=True, text=True, check=False
            )
            out = result.stdout or result.stderr
            if out and out.strip().startswith('['):
                tools.append("ESLint")
                try:
                    eslint_data = json.loads(out)
                    for file_entry in eslint_data:
                        for msg in file_entry.get('messages', []):
                            severity_val = msg.get('severity')
                            category = "Warning"
                            severity = "Medium"
                            if severity_val == 2:
                                category = "Error"
                                severity = "High"
                                
                            rule_id = msg.get('ruleId', 'eslint')
                            if "security" in rule_id.lower():
                                category = "Security"
                                severity = "High"
                            
                            issues.append({
                                'category': category,
                                'line': msg.get('line', 1),
                                'severity': severity,
                                'code': rule_id,
                                'message': msg.get('message'),
                                'explanation': f"ESLint diagnostic rule violation [{rule_id}]: {msg.get('message')}.",
                                'recommendation': "Refactor JavaScript instructions to meet ESLint standards.",
                                'fix_example': "# JS lint correction",
                                'impact': "Degrades code standard compliance and quality score."
                            })
                except json.JSONDecodeError:
                    pass
        except Exception:
            pass
            
    return issues, tools

# ==========================================
# EXTERNAL C/C++ LINTER WRAPPER
# ==========================================
def run_external_cpp_linters(code, filename):
    issues = []
    tools = []
    
    with tempfile.TemporaryDirectory() as tmpdir:
        filepath = os.path.join(tmpdir, filename)
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(code)
            
        try:
            result = subprocess.run(
                ['cppcheck', '--enable=all', '--xml', filepath],
                capture_output=True, text=True, check=False
            )
            stderr_content = result.stderr
            if '<results' in stderr_content or '<error' in stderr_content:
                tools.append("Cppcheck")
                errors = re.findall(r'<error\s+id="([^"]+)"\s+severity="([^"]+)"\s+msg="([^"]+)"[^>]*>', stderr_content)
                for err_id, cpp_severity, msg in errors:
                    line_match = re.search(rf'id="{err_id}".*?line="(\d+)"', stderr_content)
                    l_num = int(line_match.group(1)) if line_match else 1
                    
                    category = "Warning"
                    severity = "Medium"
                    if cpp_severity == 'error':
                        category = "Error"
                        severity = "High"
                    elif cpp_severity in ('warning', 'style'):
                        category = "Best Practice"
                        severity = "Low"
                    elif cpp_severity == 'performance':
                        category = "Performance"
                        severity = "Medium"
                        
                    if err_id in ('bufferAccessOutOfBounds', 'memleak', 'nullPointer', 'uninitvar'):
                        category = "Security" if err_id != 'memleak' else "Performance"
                        severity = "High"
                        
                    issues.append({
                        'category': category,
                        'line': l_num,
                        'severity': severity,
                        'code': err_id,
                        'message': msg,
                        'explanation': f"Cppcheck engine warning [{err_id}]: {msg}.",
                        'recommendation': "Modify pointer reference syntax logic safely.",
                        'fix_example': "# Safe C++ variables fix",
                        'impact': "Risks potential program crashes, pointer corruptions, or memory leakages."
                    })
        except FileNotFoundError:
            pass
            
    return issues, tools
