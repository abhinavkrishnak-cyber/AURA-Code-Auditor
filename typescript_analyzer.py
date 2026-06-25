import re

def analyze_typescript(code):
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

        # 1. TypeScript specific: Avoid "any" type check
        # Match variables, parameters, or type assertions containing "any"
        if re.search(r':\s*any\b|as\s+any\b|<\s*any\s*>', stripped):
            issues.append({
                'category': 'Best Practice',
                'line': idx,
                'severity': 'Low',
                'code': 'TS-B009',
                'message': "Usage of type 'any' defeats type-safety standards.",
                'explanation': "Using 'any' turns off TypeScript type checking for that identifier, introducing potential runtime type crashes and namespace bugs.",
                'recommendation': "Specify structural types, type interfaces, unions, or use 'unknown' instead of 'any'.",
                'fix_example': "let configData: Record<string, unknown>;",
                'impact': "Bypasses TypeScript static validation, potentially hiding runtime bugs."
            })

        # 2. Bad naming (snake_case in TS variable/function declarations)
        bad_name_match = re.search(r'\b(let|const|var|function)\s+([a-zA-Z0-9_]+)', stripped)
        if bad_name_match:
            declaration_type, name = bad_name_match.groups()
            if '_' in name and not name.isupper() and not name.startswith('__'):
                issues.append({
                    'category': 'Best Practice',
                    'line': idx,
                    'severity': 'Low',
                    'code': 'TS-B008',
                    'message': f"Variable/Function '{name}' violates camelCase convention.",
                    'explanation': "TypeScript variables and functions should follow camelCase naming standards to preserve structural code consistency.",
                    'recommendation': "Rename the variable/function using camelCase format.",
                    'fix_example': "const calculateActiveCount = 10;",
                    'impact': "Reduces formatting structure and coding standard compliance."
                })

        # 3. Scoping var usage
        if re.search(r'\bvar\s+[a-zA-Z0-9_$]+', stripped):
            issues.append({
                'category': 'Best Practice',
                'line': idx,
                'severity': 'Low',
                'code': 'TS-B001',
                'message': "Avoid legacy 'var' declaration.",
                'explanation': "Using 'var' binds variables to functions rather than blocks, which can lead to hoisting bugs and namespace leaks.",
                'recommendation': "Replace 'var' with block-scoped 'let' or 'const'.",
                'fix_example': "let currentLimit = 50;",
                'impact': "Triggers hoisting conflicts and global scope leaks."
            })

        # 4. Loose equality comparisons (== / !=)
        if re.search(r'\b[^=]+==[^=]+', stripped) and '===' not in stripped:
            if not any(x in stripped for x in ('//', '/*', '===', '===')):
                issues.append({
                    'category': 'Best Practice',
                    'line': idx,
                    'severity': 'Low',
                    'code': 'TS-B002',
                    'message': "Loose equality operator '==' detected.",
                    'explanation': "Loose equality comparisons do automatic type coercion, causing dynamic and unexpected logical comparison bugs.",
                    'recommendation': "Use strict equality operator (===) instead.",
                    'fix_example': "if (status === 'active') { }",
                    'impact': "Introduces browser-specific dynamic comparison leaks."
                })

        # 5. Dynamic evaluations (eval)
        if re.search(r'\beval\s*\(', stripped):
            issues.append({
                'category': 'Security',
                'line': idx,
                'severity': 'Critical',
                'code': 'TS-S001',
                'message': "Dangerous dynamic execution via eval().",
                'explanation': "eval() executes strings as raw code, opening critical Remote Code Execution (RCE) vectors if user inputs are concatenated.",
                'recommendation': "Avoid eval(). Use static lookup maps or structured JSON.parse() serialization rules.",
                'fix_example': "const data = JSON.parse(rawText);",
                'impact': "Allows full script injection and browser context takeover."
            })

        # 6. innerHTML DOM vulnerabilities
        if 'innerHTML' in stripped:
            issues.append({
                'category': 'Security',
                'line': idx,
                'severity': 'Critical',
                'code': 'TS-S002',
                'message': "Vulnerability: Cross-Site Scripting (XSS) risk via innerHTML.",
                'explanation': "Assigning variables to innerHTML parses dynamic elements, enabling Cross-Site Scripting (XSS) script injections.",
                'recommendation': "Use safe text assignment elements like textContent or innerText.",
                'fix_example': "element.textContent = userMessage;",
                'impact': "Enables Cross-Site Scripting (XSS), exposing cookies and user session headers."
            })

        # 7. console.log statements
        if 'console.log' in stripped:
            issues.append({
                'category': 'Best Practice',
                'line': idx,
                'severity': 'Low',
                'code': 'TS-B005',
                'message': "Console logging left in production code.",
                'explanation': "console.log prints runtime details to inspector panels, slowing execution and potentially leaking sensitive state logs.",
                'recommendation': "Remove console.log() statements before pushing to production.",
                'fix_example': "// console.log(debugDetails);",
                'impact': "Clogs debug channels and leaks state properties."
            })

        # 8. Hardcoded secrets
        if re.search(r'(?i)(password|secret|token|jwt|apikey|api_key|credentials)\s*[:=]\s*[\'"][^\'"]+[\'"]', stripped):
            issues.append({
                'category': 'Security',
                'line': idx,
                'severity': 'Critical',
                'code': 'TS-S003',
                'message': "Hardcoded password/token/key exposed.",
                'explanation': "Hardcoding authorization tokens, keys, or passwords inside files exposes them to access leaks.",
                'recommendation': "Never store credentials in code. Load them dynamically via secure HTTP requests or backend calls.",
                'fix_example': "const token = await fetchSessionToken();",
                'impact': "Allows anyone viewing client source scripts to read and misuse master credentials."
            })

        # 9. Dynamic XSS Risks: document.write()
        if 'document.write' in stripped:
            issues.append({
                'category': 'Security',
                'line': idx,
                'severity': 'High',
                'code': 'TS-S006',
                'message': "Vulnerability: XSS risk via document.write().",
                'explanation': "document.write() writes directly to the DOM tree, leading to DOM-based XSS when user variables are injected.",
                'recommendation': "Use standard document.createElement and parentNode.appendChild rules.",
                'fix_example': "const div = document.createElement('div');\ndiv.textContent = name;\nparent.appendChild(div);",
                'impact': "Enables raw browser tag parsing, triggering client-side script hijacks."
            })

        # 10. Insecure localStorage usage
        local_storage_match = re.search(r'localStorage\.setItem\s*\(\s*[\'"]([^\'"]+)[\'"]', stripped)
        if local_storage_match:
            key_name = local_storage_match.group(1).lower()
            if any(x in key_name for x in ('token', 'jwt', 'password', 'secret', 'auth', 'key', 'session')):
                issues.append({
                    'category': 'Security',
                    'line': idx,
                    'severity': 'High',
                    'code': 'TS-S007',
                    'message': f"Insecure storage of sensitive key '{local_storage_match.group(1)}' in localStorage.",
                    'explanation': "localStorage is accessible by any script in the same domain. Storing authentication tokens or passwords there is high risk.",
                    'recommendation': "Store session identifiers inside HTTP-Only Cookies.",
                    'fix_example': "// Secure Cookie set by backend:\n// Set-Cookie: jwt=token; HttpOnly; Secure",
                    'impact': "Enables session extraction via standard cross-site scripting payload injections."
                })

        # 11. Inefficient search inside loops
        if inside_loop and any(x in stripped for x in ('.indexOf', '.includes', '.find', '.findIndex')):
            issues.append({
                'category': 'Performance',
                'line': idx,
                'severity': 'Medium',
                'code': 'TS-P001',
                'message': "Inefficient lookup/search within a loop.",
                'explanation': "Calling search operations like includes inside loops creates O(N^2) complexity, locking execution threads.",
                'recommendation': "Cache lookup elements in a Set or Key-Map outside the loop block.",
                'fix_example': "const lookup = new Set(arr);\nif (lookup.has(item)) { }",
                'impact': "Forces O(N^2) computation delays, freezing browser rendering on large arrays."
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
