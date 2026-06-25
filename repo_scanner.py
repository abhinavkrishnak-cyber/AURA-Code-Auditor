import os
import re
import shutil
import tempfile
import urllib.request
import zipfile
import json
import subprocess
from analyzer import analyze_code
from metrics import calculate_halstead, calculate_complexity_fallback, calculate_maintainability_index

SUPPORTED_EXTENSIONS = {
    '.py': 'python',
    '.js': 'javascript',
    '.ts': 'typescript',
    '.java': 'java',
    '.cpp': 'cpp',
    '.cc': 'cpp',
    '.h': 'cpp',
    '.hpp': 'cpp'
}

EXCLUDED_DIRS = {
    '.git', '.github', '.venv', 'venv', 'node_modules', 'target', 'build', 'bin', 'obj',
    '__pycache__', 'dist', '.gemini', 'artifacts', 'brain', 'scratch', 'static'
}

def scan_directory(dir_path):
    """
    Recursively scans the local path directory, compiling file metrics and issues list.
    """
    import time
    from datetime import datetime
    start_time = time.time()

    results = []
    total_loc = 0
    language_distribution = {}
    
    # Store aggregated metrics
    repo_issues = []
    heatmap_data = []
    
    for root, dirs, files in os.walk(dir_path):
        # Exclude hidden or build directories inplace
        dirs[:] = [d for d in dirs if d not in EXCLUDED_DIRS and not d.startswith('.')]
        
        for file in files:
            ext = os.path.splitext(file)[1].lower()
            if ext in SUPPORTED_EXTENSIONS:
                language = SUPPORTED_EXTENSIONS[ext]
                abs_path = os.path.join(root, file)
                rel_path = os.path.relpath(abs_path, dir_path).replace('\\', '/')
                
                try:
                    with open(abs_path, 'r', encoding='utf-8', errors='ignore') as f:
                        code_content = f.read()
                except Exception:
                    continue
                
                loc = len(code_content.split('\n'))
                total_loc += loc
                
                # Update language count
                language_distribution[language] = language_distribution.get(language, 0) + 1
                
                # Audit the file using modular static analyzer
                analysis = analyze_code(code_content, language, file)
                
                # Extract issue metrics
                file_issues = analysis.get('issues', [])
                for issue in file_issues:
                    issue['file_path'] = rel_path
                    repo_issues.append(issue)
                    
                # Calculate Halstead and Maintainability metrics
                halstead = calculate_halstead(code_content, language)
                complexity = analysis.get('complexity_score', 100)
                # Parse fallback complexity if AST fails or is low
                comp_score = calculate_complexity_fallback(code_content, language)
                mi = calculate_maintainability_index(halstead['volume'], comp_score, loc, file_issues)
                
                file_summary = {
                    'file_path': rel_path,
                    'language': language,
                    'loc': loc,
                    'overall_score': analysis.get('overall_score', 100),
                    'security_score': analysis.get('security_score', 100),
                    'quality_score': analysis.get('quality_score', 100),
                    'maintainability_score': analysis.get('maintainability_score', 100),
                    'performance_score': analysis.get('performance_score', 100),
                    'readability_score': analysis.get('readability_score', 100),
                    'halstead': halstead,
                    'cyclomatic_complexity': comp_score,
                    'maintainability_index': mi,
                    'issues_count': len(file_issues)
                }
                results.append(file_summary)
                
                if len(file_issues) > 0:
                    heatmap_data.append({
                        'file_path': rel_path,
                        'issues_count': len(file_issues),
                        'loc': loc,
                        'density': round(len(file_issues) / (loc / 100.0) if loc > 0 else 0, 2)
                    })
                    
    if not results:
        return None
        
    # Aggregate repository scores
    total_files = len(results)
    avg_overall = sum(x['overall_score'] for x in results) / total_files
    avg_security = sum(x['security_score'] for x in results) / total_files
    avg_quality = sum(x['quality_score'] for x in results) / total_files
    avg_maint = sum(x['maintainability_score'] for x in results) / total_files
    avg_perf = sum(x['performance_score'] for x in results) / total_files
    avg_mi = sum(x['maintainability_index'] for x in results) / total_files
    avg_readability = sum(x['readability_score'] for x in results) / total_files
    
    # Sort heatmap
    heatmap_data.sort(key=lambda x: x['issues_count'], reverse=True)
    
    # Map overall status
    from analyzer import determine_risk_rating, determine_executive_recommendation, determine_compliance_status
    risk_rating = determine_risk_rating(avg_overall)
    exec_recom = determine_executive_recommendation(avg_overall)
    compliance_status = determine_compliance_status(avg_overall, repo_issues)
    
    # Calculate tech debt string
    from analyzer import calculate_technical_debt
    debt_mins, tech_debt_str = calculate_technical_debt(repo_issues)
    
    # Recalculate indicator counts
    errors = sum(1 for x in repo_issues if x.get('category') == 'Error' or x.get('severity') == 'High')
    warnings = sum(1 for x in repo_issues if x.get('category') == 'Warning' or x.get('severity') == 'Medium')
    suggestions = sum(1 for x in repo_issues if x.get('category') in ('Best Practice', 'Performance') or x.get('severity') == 'Low')
    
    duration = time.time() - start_time
    vuls_found = sum(1 for x in repo_issues if x.get('category') == 'Security')
    critical_findings = sum(1 for x in repo_issues if x.get('severity') == 'Critical')

    return {
        'total_loc': total_loc,
        'total_files': total_files,
        'language_distribution': language_distribution,
        'overall_score': int(round(avg_overall)),
        'security_score': int(round(avg_security)),
        'quality_score': int(round(avg_quality)),
        'maintainability_score': int(round(avg_maint)),
        'performance_score': int(round(avg_perf)),
        'maintainability_index': round(avg_mi, 1),
        'risk_rating': risk_rating,
        'tech_debt_str': tech_debt_str,
        'errors_count': errors,
        'warnings_count': warnings,
        'suggestions_count': suggestions,
        'files_summary': results,
        'issues': repo_issues,
        'heatmap': heatmap_data[:15],
        
        # New compliance metrics
        'readability_index': round(avg_readability, 1),
        'technical_debt_score': int(max(0, 100 - (debt_mins // 6))),
        'risk_score': int(100 - avg_overall),
        'security_compliance_score': int(round(avg_security)),
        
        # Scan metadata
        'scan_duration': round(duration, 3),
        'analyzer_version': "v2.4.0",
        'rules_executed': 45 * total_files,
        'audit_timestamp': datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        'executive_recommendation': exec_recom,
        'compliance_status': compliance_status,
        
        # Repository Summary Section helper fields
        'vulnerabilities_found': vuls_found,
        'critical_findings': critical_findings
    }

def scan_github_repository(repo_url):
    """
    Downloads and scans a GitHub repository by fetching its head zip archive or cloning.
    """
    # Clean URL format (e.g. https://github.com/owner/name)
    repo_url = repo_url.strip()
    match = re.search(r'github\.com/([^/]+)/([^/]+)', repo_url)
    if not match:
        raise ValueError("Invalid GitHub repository URL structure.")
        
    owner, repo_name = match.groups()
    repo_name = repo_name.replace('.git', '')
    
    # Create target temporary folder
    temp_dir = tempfile.mkdtemp(prefix='aura_repo_')
    
    try:
        # Attempt ZIP extraction (faster, clientless offline fallback checks)
        zip_url = f"https://github.com/{owner}/{repo_name}/archive/refs/heads/main.zip"
        zip_path = os.path.join(temp_dir, 'repo.zip')
        
        try:
            req = urllib.request.Request(
                zip_url,
                headers={'User-Agent': 'Mozilla/5.0'}
            )
            with urllib.request.urlopen(req, timeout=10) as response, open(zip_path, 'wb') as out_file:
                shutil.copyfileobj(response, out_file)
                
            with zipfile.ZipFile(zip_path, 'r') as zip_ref:
                zip_ref.extractall(temp_dir)
                
            # Find extracted folder name
            extracted_folder = [d for d in os.listdir(temp_dir) if os.path.isdir(os.path.join(temp_dir, d))][0]
            scan_path = os.path.join(temp_dir, extracted_folder)
            
        except Exception:
            # Fallback to master branch zip
            try:
                zip_url = f"https://github.com/{owner}/{repo_name}/archive/refs/heads/master.zip"
                with urllib.request.urlopen(zip_url, timeout=10) as response, open(zip_path, 'wb') as out_file:
                    shutil.copyfileobj(response, out_file)
                with zipfile.ZipFile(zip_path, 'r') as zip_ref:
                    zip_ref.extractall(temp_dir)
                extracted_folder = [d for d in os.listdir(temp_dir) if os.path.isdir(os.path.join(temp_dir, d))][0]
                scan_path = os.path.join(temp_dir, extracted_folder)
            except Exception:
                # Fallback to local git clone
                scan_path = os.path.join(temp_dir, repo_name)
                result = subprocess.run(
                    ['git', 'clone', '--depth', '1', repo_url, scan_path],
                    capture_output=True, text=True, check=True
                )
                
        # Perform static analysis scan on code files
        audit_results = scan_directory(scan_path)
        if audit_results:
            audit_results['project_name'] = f"{owner}/{repo_name}"
            audit_results['repo_url'] = repo_url
            
        return audit_results
        
    finally:
        # Reclaim local folder path space
        try:
            shutil.rmtree(temp_dir)
        except Exception:
            pass
