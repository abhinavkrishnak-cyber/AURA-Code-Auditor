import re

def analyze_javascript(code):
    lines = code.split('\n')
    issues = []
    
    # Track complexity metrics
    loop_count = 0
    max_nesting = 0
    current_nesting = 0
    cyclomatic_complexity = 1
    
    inside_loop = False
    
    for idx, line in enumerate(lines, 1):
        stripped = line.strip()
        if stripped.startswith('//') or stripped.startswith('/*') or stripped.startswith('*'):
            continue
            
        # Count curly brace levels for nesting
        open_braces = stripped.count('{')
        close_braces = stripped.count('}')
        current_nesting += open_braces - close_braces
        if current_nesting > max_nesting:
            max_nesting = current_nesting

        # Complexity branches: if, for, while, catch, case
        branches = len(re.findall(r'\b(if|for|while|catch|case)\b', stripped))
        cyclomatic_complexity += branches

        if any(x in stripped for x in ('for (', 'while (', '.forEach(', '.map(')):
            loop_count += 1
            inside_loop = True

        # 1. Bad naming (snake_case in JS variable/function declarations)
        bad_name_match = re.search(r'\b(let|const|var|function)\s+([a-zA-Z0-9_]+)', stripped)
        if bad_name_match:
            declaration_type, name = bad_name_match.groups()
            # If name has underscore, it violates standard JS camelCase naming
            # Exclude double underscores or all caps constants
            if '_' in name and not name.isupper() and not name.startswith('__'):
                issues.append({
                    'category': 'Best Practice',
                    'line': idx,
                    'severity': 'Low',
                    'code': 'JS-B008',
                    'message': f"Variable/Function '{name}' violates camelCase convention.",
                    'explanation': "JavaScript variables and function declarations should follow camelCase naming conventions to ensure consistency with standard browser APIs.",
                    'recommendation': "Rename the variable/function using camelCase convention.",
                    'fix_example': "const processPaymentAmount = 100;",
                    'impact': "Violates styling consistency rules, raising cognitive overhead for code reviews."
                })

        # 2. Scoping var usage
        if re.search(r'\bvar\s+[a-zA-Z0-9_$]+', stripped):
            issues.append({
                'category': 'Best Practice',
                'line': idx,
                'severity': 'Low',
                'code': 'JS-B001',
                'message': "Avoid legacy 'var' declaration.",
                'explanation': "Using 'var' binds variables to function scopes rather than block scopes, causing hoisting side-effects and global leaks.",
                'recommendation': "Replace 'var' declarations with block-scoped 'let' or constant 'const'.",
                'fix_example': "const limit = 100;\nlet counter = 0;",
                'impact': "Allows variable hoisting side-effects and global variable leaks, causing collision errors."
            })

        # 3. Loose equality comparisons (== / !=)
        if re.search(r'\b[^=]+==[^=]+', stripped) and '===' not in stripped:
            if not any(x in stripped for x in ('//', '/*', '===', '===')):
                issues.append({
                    'category': 'Best Practice',
                    'line': idx,
                    'severity': 'Low',
                    'code': 'JS-B002',
                    'message': "Loose equality operator '==' detected.",
                    'explanation': "Loose equality comparison (==) does automatic type-coercion, which can cause unexpected logic bugs (e.g., false == '0' is true).",
                    'recommendation': "Use strict equality operator (===) to compare both type and value.",
                    'fix_example': "if (status === 'completed') {\n    // do work\n}",
                    'impact': "Triggers implicit type conversion bugs that are difficult to track (e.g. false == '0' evaluates to true)."
                })
        elif re.search(r'\b[^=]+!=[^=]+', stripped) and '!==' not in stripped:
            if not any(x in stripped for x in ('//', '/*', '!--')):
                issues.append({
                    'category': 'Best Practice',
                    'line': idx,
                    'severity': 'Low',
                    'code': 'JS-B002',
                    'message': "Loose inequality operator '!=' detected.",
                    'explanation': "Loose inequality comparison (!=) does type-coercion, leading to type evaluation logic mismatches.",
                    'recommendation': "Use strict inequality operator (!==) instead.",
                    'fix_example': "if (count !== 0) {\n    // do work\n}",
                    'impact': "Triggers implicit type conversion bugs that are difficult to track."
                })

        # 4. Dynamic evaluations (eval)
        if re.search(r'\beval\s*\(', stripped):
            issues.append({
                'category': 'Security',
                'line': idx,
                'severity': 'Critical',
                'code': 'JS-S001',
                'message': "Dangerous dynamic execution via eval().",
                'explanation': "eval() executes strings as raw code in the current execution context. This opens a critical remote code injection vector if strings contain untrusted user inputs.",
                'recommendation': "Avoid eval(). Use static lookup tables, JSON.parse() for serialization, or design static function mappings.",
                'fix_example': "const runOperation = (opName, data) => {\n    const operations = { add: (x) => x + 1 };\n    return operations[opName](data);\n}",
                'impact': "Allows execution of arbitrary command inputs in the browser window, leading to RCE vulnerabilities."
            })

        # 5. innerHTML DOM vulnerabilities
        if 'innerHTML' in stripped:
            issues.append({
                'category': 'Security',
                'line': idx,
                'severity': 'Critical',
                'code': 'JS-S002',
                'message': "Vulnerability: Cross-Site Scripting (XSS) risk via innerHTML.",
                'explanation': "Assigning unescaped text containing user variables directly to innerHTML parses raw tags, enabling persistent Cross-Site Scripting (XSS) scripts.",
                'recommendation': "Use safe text assignment elements like 'textContent' or 'innerText', or build safe nodes via document.createElement.",
                'fix_example': "const element = document.getElementById('output');\nelement.textContent = userMessage;",
                'impact': "Enables Cross-Site Scripting (XSS) attacks, allowing malicious actors to hijack browser session states."
            })

        # 6. console.log statements
        if 'console.log' in stripped:
            issues.append({
                'category': 'Best Practice',
                'line': idx,
                'severity': 'Low',
                'code': 'JS-B005',
                'message': "Console logging left in production code.",
                'explanation': "console.log prints runtime details to browser inspector panels. Leaving these statements in production code slows execution and can leak system state objects.",
                'recommendation': "Remove console.log() statements before pushing to production or use wrapper logging libraries.",
                'fix_example': "// console.log(debugData); // remove or comment out",
                'impact': "Clogs the inspector log stream and risks leaking sensitive data objects in public builds."
            })

        # 7. Hardcoded secrets
        if re.search(r'(?i)(password|secret|token|jwt|apikey|api_key|credentials)\s*[:=]\s*[\'"][^\'"]+[\'"]', stripped):
            issues.append({
                'category': 'Security',
                'line': idx,
                'severity': 'Critical',
                'code': 'JS-S003',
                'message': "Hardcoded password/token/key exposed.",
                'explanation': "Hardcoding authorization tokens, keys, or passwords inside client-side JS files exposes them directly to anyone inspecting the webpage source.",
                'recommendation': "Never store credentials in client-side code. Retrieve them via secure HTTP requests or perform auth steps on the backend.",
                'fix_example': "// Retrieve token from backend session endpoint\nconst token = await fetchAuthSession();",
                'impact': "Exposes credentials directly in client source files, allowing anyone to read and misuse them."
            })

        # 8. Dynamic XSS Risks: document.write()
        if 'document.write' in stripped:
            issues.append({
                'category': 'Security',
                'line': idx,
                'severity': 'High',
                'code': 'JS-S006',
                'message': "Vulnerability: XSS risk via document.write().",
                'explanation': "document.write() writes elements directly into the DOM tree. If variables contain scripts, they will evaluate, triggering Cross-Site Scripting attacks.",
                'recommendation': "Use structured DOM updates like appendChild, textContent, or modern template frameworks.",
                'fix_example': "const parent = document.getElementById('root');\nconst child = document.createElement('div');\nchild.textContent = username;\nparent.appendChild(child);",
                'impact': "Forces unsafe element parsing, causing client-side DOM-based Cross-Site Scripting vulnerabilities."
            })

        # 9. Insecure localStorage usage
        local_storage_match = re.search(r'localStorage\.setItem\s*\(\s*[\'"]([^\'"]+)[\'"]', stripped)
        if local_storage_match:
            key_name = local_storage_match.group(1).lower()
            if any(x in key_name for x in ('token', 'jwt', 'password', 'secret', 'auth', 'key', 'session')):
                issues.append({
                    'category': 'Security',
                    'line': idx,
                    'severity': 'High',
                    'code': 'JS-S007',
                    'message': f"Insecure storage of sensitive key '{local_storage_match.group(1)}' in localStorage.",
                    'explanation': "localStorage is accessible to any script running on the same domain. Storing sensitive authentication tokens or passwords there is high risk.",
                    'recommendation': "Store session identifiers inside HTTP-Only Cookies, preventing access from JavaScript interfaces.",
                    'fix_example': "// Backend sets Cookie:\n// Set-Cookie: token=value; Secure; HttpOnly; SameSite=Strict",
                    'impact': "Exposes authentication credentials to simple cross-site scripting payload extractions."
                })

        # 10. Inefficient search inside loops
        if inside_loop and any(x in stripped for x in ('.indexOf', '.includes', '.find', '.findIndex')):
            issues.append({
                'category': 'Performance',
                'line': idx,
                'severity': 'Medium',
                'code': 'JS-P001',
                'message': "Inefficient lookup/search within a loop.",
                'explanation': "Calling search operations (.includes, .indexOf) inside loop bodies creates O(N^2) complexity, leading to browser rendering freezing on larger arrays.",
                'recommendation': "Cache lookups in a Set or Key-Map outside the loop, reducing item verification to O(1) time.",
                'fix_example': "const lookupSet = new Set(targetArray);\nfor (let i = 0; i < items.length; i++) {\n    if (lookupSet.has(items[i].id)) { ... }\n}",
                'impact': "Increases computational complexity to O(N^2) or worse, causing browser thread freezing on large datasets."
            })
            
        if stripped == '}' or stripped == '});':
            inside_loop = False

    complexity_details = {
        'cyclomatic_complexity': cyclomatic_complexity,
        'loop_count': loop_count,
        'max_nesting_depth': max_nesting,
        'average_complexity': cyclomatic_complexity
    }

    issues.sort(key=lambda x: x['line'])
    return issues, complexity_details
