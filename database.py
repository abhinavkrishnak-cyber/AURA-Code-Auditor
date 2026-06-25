import sqlite3
import json
import os
from datetime import datetime, timedelta

DATABASE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'reviewer.db')

def get_db_connection():
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Check if table exists and has project_name column (migration check)
    try:
        cursor.execute("SELECT project_name FROM scans LIMIT 1")
    except sqlite3.OperationalError:
        # Recreate scans table with new columns
        cursor.execute("DROP TABLE IF EXISTS scans")
        
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS scans (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            filename TEXT NOT NULL,
            language TEXT NOT NULL,
            code TEXT NOT NULL,
            quality_score INTEGER NOT NULL,
            security_score INTEGER NOT NULL,
            maintainability_score INTEGER NOT NULL,
            performance_score INTEGER NOT NULL,
            overall_score INTEGER NOT NULL,
            errors_count INTEGER DEFAULT 0,
            warnings_count INTEGER DEFAULT 0,
            suggestions_count INTEGER DEFAULT 0,
            issues_json TEXT NOT NULL,
            
            -- Repository Scan Fields
            is_repo_scan INTEGER DEFAULT 0,
            project_name TEXT,
            repo_url TEXT,
            metrics_json TEXT,
            heatmap_json TEXT,
            
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    conn.commit()
    conn.close()

def save_scan(filename, language, code, quality_score, security_score, maintainability_score, performance_score, overall_score, errors_count, warnings_count, suggestions_count, issues, is_repo_scan=0, project_name=None, repo_url=None, metrics_json=None, heatmap_json=None):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO scans (
            filename, language, code, 
            quality_score, security_score, maintainability_score, performance_score, overall_score,
            errors_count, warnings_count, suggestions_count, issues_json,
            is_repo_scan, project_name, repo_url, metrics_json, heatmap_json
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (
        filename,
        language,
        code,
        int(quality_score),
        int(security_score),
        int(maintainability_score),
        int(performance_score),
        int(overall_score),
        int(errors_count),
        int(warnings_count),
        int(suggestions_count),
        json.dumps(issues),
        is_repo_scan,
        project_name,
        repo_url,
        metrics_json,
        heatmap_json
    ))
    conn.commit()
    scan_id = cursor.lastrowid
    conn.close()
    return scan_id

def get_scans(limit=100):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT id, filename, language, 
               quality_score, security_score, maintainability_score, performance_score, overall_score,
               errors_count, warnings_count, suggestions_count, timestamp
        FROM scans
        ORDER BY timestamp DESC
        LIMIT ?
    ''', (limit,))
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

def get_scan_by_id(scan_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM scans WHERE id = ?', (scan_id,))
    row = cursor.fetchone()
    conn.close()
    if row:
        scan_dict = dict(row)
        scan_dict['issues'] = json.loads(scan_dict['issues_json'])
        return scan_dict
    return None

def get_stats():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Total scans
    cursor.execute('SELECT COUNT(*) FROM scans')
    total_scans = cursor.fetchone()[0]
    
    # Total distinct projects
    cursor.execute('SELECT COUNT(DISTINCT(project_name)) FROM scans WHERE project_name IS NOT NULL AND project_name != ""')
    total_projects = cursor.fetchone()[0]
    if total_projects == 0:
        cursor.execute('SELECT COUNT(DISTINCT(filename)) FROM scans')
        total_projects = cursor.fetchone()[0]
    
    if total_scans == 0:
        conn.close()
        return {
            'total_scans': 0,
            'total_projects': 0,
            'avg_quality_score': 0,
            'avg_security_score': 0,
            'avg_maintainability_score': 0,
            'avg_performance_score': 0,
            'avg_overall_score': 0,
            'avg_readability_score': 0,
            'avg_complexity_score': 0,
            'language_distribution': {},
            'issues_trend': [],
            'avg_scores_by_lang': {}
        }
        
    # Average scores
    cursor.execute('''
        SELECT AVG(quality_score), AVG(security_score), 
               AVG(maintainability_score), AVG(performance_score), AVG(overall_score) 
        FROM scans
    ''')
    avg_quality, avg_security, avg_maint, avg_perf, avg_overall = cursor.fetchone()
    
    # Calculate average complexity and readability from issues_json
    cursor.execute('SELECT issues_json FROM scans')
    rows = cursor.fetchall()
    total_readability = 0
    total_complexity = 0
    scans_with_issues = len(rows)
    
    severity_counts = {'Critical': 0, 'High': 0, 'Medium': 0, 'Low': 0}
    owasp_counts = {}
    cwe_counts = {}
    
    from analyzer import calculate_readability_score
    for row in rows:
        try:
            issues = json.loads(row[0])
        except:
            issues = []
        readability = calculate_readability_score(issues)
        total_readability += readability
        
        comp_score = 100
        for issue in issues:
            code = issue.get('code', '')
            msg = issue.get('message', '').lower()
            sev = issue.get('severity', 'Medium')
            if sev in severity_counts:
                severity_counts[sev] += 1
            else:
                severity_counts['Medium'] += 1
                
            if code == 'PY-M001' or 'complexity' in msg:
                comp_score -= 15
            if 'nested loop' in msg:
                comp_score -= 10
                
            # Track OWASP / CWE metrics
            compliance = issue.get('compliance', {})
            owasp = compliance.get('owasp')
            cwe = compliance.get('cwe')
            if owasp:
                owasp_counts[owasp] = owasp_counts.get(owasp, 0) + 1
            if cwe:
                cwe_counts[cwe] = cwe_counts.get(cwe, 0) + 1
                
        comp_score = max(10, comp_score)
        total_complexity += comp_score

    avg_readability = total_readability / scans_with_issues if scans_with_issues > 0 else 100
    avg_complexity = total_complexity / scans_with_issues if scans_with_issues > 0 else 100
    
    # Scans by language
    cursor.execute('SELECT language, COUNT(*) FROM scans GROUP BY language')
    lang_dist = {row[0]: row[1] for row in cursor.fetchall()}
    
    # Avg scores by language
    cursor.execute('''
        SELECT language, AVG(quality_score), AVG(security_score), 
               AVG(maintainability_score), AVG(performance_score), AVG(overall_score)
        FROM scans 
        GROUP BY language
    ''')
    avg_scores_by_lang = {
        row[0]: {
            'quality': round(row[1], 1), 
            'security': round(row[2], 1),
            'maintainability': round(row[3], 1),
            'performance': round(row[4], 1),
            'overall': round(row[5], 1)
        } 
        for row in cursor.fetchall()
    }
    
    # Get last 7 days daily counts
    today = datetime.now()
    dates = [(today - timedelta(days=i)).strftime('%Y-%m-%d') for i in range(6, -1, -1)]
    
    issues_trend = []
    for d in dates:
        cursor.execute('''
            SELECT COUNT(*), SUM(errors_count), SUM(warnings_count), SUM(suggestions_count), AVG(security_score)
            FROM scans
            WHERE date(timestamp) = ?
        ''', (d,))
        count, errors, warnings, suggestions, avg_sec = cursor.fetchone()
        issues_trend.append({
            'date': d,
            'scans_count': count or 0,
            'errors': errors or 0,
            'warnings': warnings or 0,
            'suggestions': suggestions or 0,
            'security_score': round(avg_sec or 100, 1)
        })
        
    conn.close()
    return {
        'total_scans': total_scans,
        'total_projects': total_projects,
        'avg_quality_score': round(avg_quality or 0, 1),
        'avg_security_score': round(avg_security or 0, 1),
        'avg_maintainability_score': round(avg_maint or 0, 1),
        'avg_performance_score': round(avg_perf or 0, 1),
        'avg_overall_score': round(avg_overall or 0, 1),
        'avg_readability_score': round(avg_readability, 1),
        'avg_complexity_score': round(avg_complexity, 1),
        'language_distribution': lang_dist,
        'avg_scores_by_lang': avg_scores_by_lang,
        'issues_trend': issues_trend,
        'severity_counts': severity_counts,
        'owasp_counts': owasp_counts,
        'cwe_counts': cwe_counts
    }
