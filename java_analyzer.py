import re

def analyze_java(code):
    lines = code.split('\n')
    issues = []
    
    # Track complexity metrics
    loop_count = 0
    max_nesting = 0
    current_nesting = 0
    cyclomatic_complexity = 1
    
    resources_opened = []
    resources_closed = set()
    
    # 1. First pass to track open/closed handles
    for idx, line in enumerate(lines, 1):
        stripped = line.strip()
        if stripped.startswith('//') or stripped.startswith('*'):
            continue
            
        # Nesting checks
        open_braces = stripped.count('{')
        close_braces = stripped.count('}')
        current_nesting += open_braces - close_braces
        if current_nesting > max_nesting:
            max_nesting = current_nesting
            
        # Complexity branches
        branches = len(re.findall(r'\b(if|for|while|catch|switch|case)\b', stripped))
        cyclomatic_complexity += branches

        if any(x in stripped for x in ('for (', 'while (', 'for(' , 'while(')):
            loop_count += 1

        resource_match = re.search(r'\b(Scanner|BufferedReader|BufferedWriter|FileInputStream|FileOutputStream|FileReader|FileWriter|Connection|Statement|PreparedStatement|ResultSet)\s+(\w+)\s*=\s*new\s+', stripped)
        if resource_match:
            res_type, res_var = resource_match.groups()
            if not (stripped.startswith('try') and '(' in stripped):
                resources_opened.append((res_type, res_var, idx))
                
        close_match = re.search(r'\b(\w+)\.close\s*\(', stripped)
        if close_match:
            resources_closed.add(close_match.group(1))

    # Output resource leak warnings
    for res_type, res_var, line_no in resources_opened:
        if res_var not in resources_closed:
            issues.append({
                'category': 'Performance',
                'line': line_no,
                'severity': 'Medium',
                'code': 'JAVA-P001',
                'message': f"Potential Resource Leak: Unclosed resource '{res_var}' of type '{res_type}'.",
                'explanation': f"The resource variable '{res_var}' was initialized but is never closed. Leaving open system connections, file handles, or network sockets causes memory exhaustion issues.",
                'recommendation': "Implement Java's Try-With-Resources statement to guarantee closing the resource, or invoke .close() inside a finally block.",
                'fix_example': "try (Scanner scanner = new Scanner(new File(\"data.txt\"))) {\n    // do work\n}",
                'impact': "Causes gradual consumption of file descriptors and server sockets, leading to memory exhaustion crashes."
            })

    # Track nested loops
    loop_depth = 0
    
    # 2. Line by line checkers
    in_block_comment = False
    
    for idx, line in enumerate(lines, 1):
        stripped = line.strip()
        
        if '/*' in stripped:
            in_block_comment = True
        if '*/' in stripped:
            in_block_comment = False
            continue
        if in_block_comment or stripped.startswith('//') or stripped.startswith('*'):
            continue

        # Track nested loops
        if any(x in stripped for x in ('for (', 'while (', 'for(' , 'while(')):
            loop_depth += 1
            if loop_depth > 1:
                issues.append({
                    'category': 'Performance',
                    'line': idx,
                    'severity': 'Medium',
                    'code': 'JAVA-P002',
                    'message': "Performance Risk: Nested loop structure detected in Java code.",
                    'explanation': "Nesting loops increases computational complexity to O(N^2) or worse, multiplying execution delays with larger datasets.",
                    'recommendation': "Avoid nesting loops. Refactor calculations by caching lookups inside hash maps (Map<K,V>) or hash sets.",
                    'fix_example': "Map<Integer, User> userMap = new HashMap<>();\n// prefill Map to look up users in O(1) inside loop",
                    'impact': "Reduces processing efficiency exponentially, causing major lag and memory bottlenecks on large loops."
                })
        if stripped == '}' or stripped == '};':
            if loop_depth > 0:
                loop_depth -= 1

        # 1. Variable naming check (should be camelCase in Java)
        var_naming_match = re.search(r'\b(int|double|float|long|boolean|char|String|Scanner|BufferedReader|FileInputStream|Connection|PreparedStatement|ResultSet)\s+(\w+)', stripped)
        if var_naming_match:
            v_type, v_name = var_naming_match.groups()
            # If variable contains underscore (except constants) or starts with capital
            if '_' in v_name and not v_name.isupper():
                issues.append({
                    'category': 'Best Practice',
                    'line': idx,
                    'severity': 'Low',
                    'code': 'JAVA-B008',
                    'message': f"Variable '{v_name}' violates camelCase naming convention.",
                    'explanation': "Java variable definitions should be written in camelCase (starts with lowercase, camel casing) to match official coding conventions.",
                    'recommendation': "Rename the variable to follow lower camelCase format.",
                    'fix_example': "int activeUsersCount = 5;",
                    'impact': "Violates coding standards, reducing readability index."
                })

        # 2. Hardcoded Credentials
        if re.search(r'(?i)(password|secret|token|apikey|api_key|credentials)\s*=\s*[\'"][^\'"]+[\'"]', stripped):
            issues.append({
                'category': 'Security',
                'line': idx,
                'severity': 'Critical',
                'code': 'JAVA-S001',
                'message': "Hardcoded credential secret key exposed.",
                'explanation': "Storing authentication secrets in source code poses high security leakage risks to code repositories.",
                'recommendation': "Inject configuration secrets via environmental system properties or secure database vaults.",
                'fix_example': "String dbPassword = System.getenv(\"DB_PASSWORD\");",
                'impact': "Allows exposure of master passwords to anybody with repository code read capabilities."
            })

        # 3. Empty catch block check
        if 'catch' in stripped and '{' in stripped and '}' in stripped:
            if re.search(r'catch\s*\([^)]+\)\s*\{\s*\}', stripped):
                issues.append({
                    'category': 'Warning',
                    'line': idx,
                    'severity': 'Medium',
                    'code': 'JAVA-W001',
                    'message': "Empty catch exception block detected.",
                    'explanation': "Catching exceptions without writing logs, rethrowing, or handling the failure masks compilation bugs and halts diagnostic investigations.",
                    'recommendation': "Add log statements, print stack traces, or handle the error recovery code in the catch block.",
                    'fix_example': "try {\n    // code\n} catch (IOException e) {\n    logger.error(\"IO Failed: \", e);\n}",
                    'impact': "Silences operational errors, allowing failure states to cascade undetected throughout the thread execution."
                })
        elif 'catch' in stripped and idx < len(lines):
            next_line = lines[idx].strip()
            if next_line == '}':
                issues.append({
                    'category': 'Warning',
                    'line': idx,
                    'severity': 'Medium',
                    'code': 'JAVA-W001',
                    'message': "Empty catch exception block detected.",
                    'explanation': "Exceptions caught inside empty blocks silence errors. The developer will not know when things break.",
                    'recommendation': "Always log or rethrow caught exceptions.",
                    'fix_example': "catch (SQLException ex) {\n    ex.printStackTrace();\n}",
                    'impact': "Silences operational errors, allowing failure states to cascade undetected throughout the thread execution."
                })

        # 4. System.out.println logs
        if 'System.out.print' in stripped or 'System.err.print' in stripped:
            issues.append({
                'category': 'Best Practice',
                'line': idx,
                'severity': 'Low',
                'code': 'JAVA-B005',
                'message': "System.out.println() left in code.",
                'explanation': "System.out writes to standard console output without structure. It does not provide logging levels, rotation, formatting, or target routing controls.",
                'recommendation': "Implement a structured logger (like SLF4J + Logback or Log4j2) to manage diagnostic operations.",
                'fix_example': "private static final Logger logger = LoggerFactory.getLogger(MyClass.class);\nlogger.info(\"Initializing process... \");",
                'impact': "Clogs system output channels and degrades execution speeds by locking stdout streams."
            })

        # 5. String comparison with ==
        string_eq_match = re.search(r'==\s*".*?"|".*?"\s*==', stripped)
        if string_eq_match:
            issues.append({
                'category': 'Warning',
                'line': idx,
                'severity': 'Medium',
                'code': 'JAVA-W002',
                'message': "String comparison using comparison operator '==' instead of .equals().",
                'explanation': "The '==' operator in Java compares object references, not string values. String references created differently will return false even if content matches.",
                'recommendation': "Replace '==' with '.equals()' (or '.equalsIgnoreCase()') to compare actual content values.",
                'fix_example': "if (\"ADMIN\".equals(userRole)) {\n    // do work\n}",
                'impact': "Results in logical comparison mismatches since it verifies memory references rather than string characters."
            })

        # 6. SQL Injection risks
        if ('.executeQuery' in stripped or '.execute' in stripped) and '+' in stripped:
            if any(x in stripped.upper() for x in ('SELECT', 'INSERT', 'UPDATE', 'DELETE', 'WHERE')):
                issues.append({
                    'category': 'Security',
                    'line': idx,
                    'severity': 'Critical',
                    'code': 'JAVA-S003',
                    'message': "Vulnerability: Dynamic query concatenation causes SQL Injection risk.",
                    'explanation': "Concatenating SQL query statements with variable contents allows attackers to inject custom database syntax tags.",
                    'recommendation': "Replace statement concatenations with safe PreparedStatement query parameter markers (?).",
                    'fix_example': "String sql = \"SELECT * FROM users WHERE username = ?\";\nPreparedStatement pstmt = conn.prepareStatement(sql);\npstmt.setString(1, username);\nResultSet rs = pstmt.executeQuery();",
                    'impact': "Enables attackers to bypass access checks and extract, alter, or purge database tables."
                })

    complexity_details = {
        'cyclomatic_complexity': cyclomatic_complexity,
        'loop_count': loop_count,
        'max_nesting_depth': max_nesting,
        'average_complexity': cyclomatic_complexity
    }

    issues.sort(key=lambda x: x['line'])
    return issues, complexity_details
