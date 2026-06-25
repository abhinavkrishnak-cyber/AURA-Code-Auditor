import ast
import re

class PythonComplexityVisitor(ast.NodeVisitor):
    def __init__(self):
        self.max_depth = 0
        self.current_depth = 0
        self.loop_count = 0
        self.func_complexities = []

    def visit_FunctionDef(self, node):
        # Calculate Cyclomatic Complexity of this function
        complexity = 1
        for child in ast.walk(node):
            if isinstance(child, (ast.If, ast.For, ast.While, ast.ExceptHandler)):
                complexity += 1
            elif isinstance(child, ast.BoolOp):
                complexity += len(child.values) - 1
        self.func_complexities.append(complexity)
        self.generic_visit(node)

    def visit_For(self, node):
        self.loop_count += 1
        self.current_depth += 1
        if self.current_depth > self.max_depth:
            self.max_depth = self.current_depth
        self.generic_visit(node)
        self.current_depth -= 1

    def visit_While(self, node):
        self.loop_count += 1
        self.current_depth += 1
        if self.current_depth > self.max_depth:
            self.max_depth = self.current_depth
        self.generic_visit(node)
        self.current_depth -= 1

    def visit_If(self, node):
        self.current_depth += 1
        if self.current_depth > self.max_depth:
            self.max_depth = self.current_depth
        self.generic_visit(node)
        self.current_depth -= 1

class PythonAstVisitor(ast.NodeVisitor):
    def __init__(self, code_lines):
        self.code_lines = code_lines
        self.issues = []
        self.try_stack = 0  
        self.loop_stack = [] 
        self.function_scopes = [] 

    def calculate_complexity(self, func_node):
        complexity = 1
        for node in ast.walk(func_node):
            if isinstance(node, (ast.If, ast.For, ast.While, ast.ExceptHandler)):
                complexity += 1
            elif isinstance(node, ast.BoolOp):
                complexity += len(node.values) - 1
        return complexity

    def visit_FunctionDef(self, node):
        # 1. Long functions (>50 lines)
        func_len = node.end_lineno - node.lineno + 1
        if func_len > 50:
            self.issues.append({
                'category': 'Best Practice',
                'line': node.lineno,
                'severity': 'Low',
                'code': 'PY-B002',
                'message': f"Function '{node.name}' is too long ({func_len} lines).",
                'explanation': f"The function '{node.name}' contains {func_len} lines. Functions exceeding 50 lines are harder to read, maintain, and test.",
                'recommendation': "Refactor and split this function into smaller, single-responsibility helper functions.",
                'fix_example': "def helper_function():\n    # extract logical chunks here\n    pass\n\ndef main_function():\n    helper_function()",
                'impact': "Reduces code readability, heightens maintenance costs, and makes testing difficult."
            })

        # Naming convention: Function names should be snake_case
        if not re.match(r'^[a-z_][a-z0-9_]*$', node.name):
            self.issues.append({
                'category': 'Best Practice',
                'line': node.lineno,
                'severity': 'Low',
                'code': 'PY-B008',
                'message': f"Function name '{node.name}' violates snake_case convention.",
                'explanation': "Python Pep8 style guides recommend that function names use lowercase words separated by underscores to preserve readability.",
                'recommendation': "Rename the function using lowercase words and underscore separators.",
                'fix_example': "def calculate_data_metrics():\n    pass",
                'impact': "Violates styling consistency rules, raising cognitive overhead for code reviews."
            })

        # 2. Cyclomatic Complexity
        complexity = self.calculate_complexity(node)
        if complexity > 7:
            self.issues.append({
                'category': 'Best Practice',
                'line': node.lineno,
                'severity': 'High',
                'code': 'PY-M001',
                'message': f"High Cyclomatic Complexity ({complexity}) in function '{node.name}'.",
                'explanation': f"The function '{node.name}' has a cyclomatic complexity score of {complexity}, which exceeds the recommended limit of 7 decision branches.",
                'recommendation': "Simplify the conditional execution pathways by dividing logic into subroutines or using polymorphism.",
                'fix_example': "def handle_case_a():\n    pass\n\ndef main_logic(case):\n    dispatcher = {'A': handle_case_a}\n    dispatcher.get(case, lambda: None)()",
                'impact': "Significantly raises technical debt and makes variable code paths hard to trace."
            })

        # 3. Track scope for unused variables
        local_vars = set()
        for arg in node.args.posonlyargs + node.args.args + node.args.kwonlyargs:
            local_vars.add(arg.arg)
        if node.args.vararg:
            local_vars.add(node.args.vararg.arg)
        if node.args.kwarg:
            local_vars.add(node.args.kwarg.arg)

        self.function_scopes.append({
            'name': node.name,
            'defined': local_vars,
            'used': set(),
            'assignments': {}
        })

        self.generic_visit(node)

        scope = self.function_scopes.pop()
        unused = scope['defined'] - scope['used']
        unused = {v for v in unused if v not in ('self', 'cls') and not v.startswith('_')}
        for var in unused:
            line_no = scope['assignments'].get(var, node.lineno)
            self.issues.append({
                'category': 'Best Practice',
                'line': line_no,
                'severity': 'Low',
                'code': 'PY-B003',
                'message': f"Unused local variable '{var}' in function '{node.name}'.",
                'explanation': f"The variable '{var}' is declared or assigned in the function '{node.name}' but is never read or used.",
                'recommendation': "Remove the unused variable to improve readability and free up namespaces.",
                'fix_example': "def compute(x):\n    return x * 2",
                'impact': "Reduces source readability and adds namespace confusion."
            })

    def visit_ClassDef(self, node):
        # Class names should be CamelCase
        if not re.match(r'^[A-Z][a-zA-Z0-9]*$', node.name):
            self.issues.append({
                'category': 'Best Practice',
                'line': node.lineno,
                'severity': 'Low',
                'code': 'PY-B008',
                'message': f"Class name '{node.name}' violates CamelCase convention.",
                'explanation': "PEP8 recommends that class definitions use camel case where each word starts with a capital letter.",
                'recommendation': "Rename the class using CamelCase convention.",
                'fix_example': "class DataProcessor:\n    pass",
                'impact': "Violates style consistency rules, reducing readability."
            })
        self.generic_visit(node)

    def visit_Assign(self, node):
        for target in node.targets:
            if isinstance(target, ast.Name):
                if self.function_scopes:
                    self.function_scopes[-1]['defined'].add(target.id)
                    self.function_scopes[-1]['assignments'][target.id] = node.lineno
                
                # Check variable naming conventions (should be snake_case or UPPER_CASE constants)
                # Ignore short loop counters like i, j, k, _
                if len(target.id) > 2 and not (re.match(r'^[a-z_][a-z0-9_]*$', target.id) or re.match(r'^[A-Z_][A-Z0-9_]*$', target.id)):
                    self.issues.append({
                        'category': 'Best Practice',
                        'line': node.lineno,
                        'severity': 'Low',
                        'code': 'PY-B008',
                        'message': f"Variable name '{target.id}' violates snake_case convention.",
                        'explanation': "Variable names should be in lowercase with words separated by underscores to follow Python styling guidelines.",
                        'recommendation': "Rename the variable to snake_case format.",
                        'fix_example': "user_sessions_count = 10",
                        'impact': "Violates styling consistency rules, raising cognitive overhead for code reviews."
                    })
                    
            elif isinstance(target, (ast.Tuple, ast.List)):
                for elt in target.elts:
                    if isinstance(elt, ast.Name):
                        if self.function_scopes:
                            self.function_scopes[-1]['defined'].add(elt.id)
                            self.function_scopes[-1]['assignments'][elt.id] = node.lineno

        # Detect hardcoded credentials
        is_secret_name = False
        target_names = []
        for target in node.targets:
            if isinstance(target, ast.Name):
                target_names.append(target.id)
                if any(x in target.id.lower() for x in ('password', 'passwd', 'api_key', 'apikey', 'secret', 'token', 'private_key', 'auth_token', 'credentials')):
                    is_secret_name = True

        if is_secret_name and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
            self.issues.append({
                'category': 'Security',
                'line': node.lineno,
                'severity': 'Critical',
                'code': 'PY-S002',
                'message': f"Hardcoded credential/secret assigned to variables: {', '.join(target_names)}",
                'explanation': "Storing plain text passwords, keys, or API tokens in source files exposes critical configurations to source leaks and code viewers.",
                'recommendation': "Remove the raw credential and load it dynamically from environment variables or a vault config.",
                'fix_example': "import os\nAPI_KEY = os.getenv('API_KEY')",
                'impact': "Enables attackers to bypass authentication controls and compromise backend systems."
            })

        self.generic_visit(node)

    def visit_Name(self, node):
        if isinstance(node.ctx, ast.Load) and self.function_scopes:
            self.function_scopes[-1]['used'].add(node.id)
        self.generic_visit(node)

    def visit_arguments(self, node):
        for default in node.defaults + node.kw_defaults:
            if default is not None and isinstance(default, (ast.List, ast.Dict, ast.Set)):
                self.issues.append({
                    'category': 'Performance',
                    'line': default.lineno,
                    'severity': 'Medium',
                    'code': 'PY-P001',
                    'message': "Mutable default argument (list/dict/set) detected.",
                    'explanation': "Default arguments in Python are evaluated once when the function is defined. Using a mutable value creates a shared object across all invocations, leading to state leakage bugs.",
                    'recommendation': "Replace mutable defaults with None and initialize dynamically inside the function body.",
                    'fix_example': "def append_data(val, cache=None):\n    if cache is None:\n        cache = []\n    cache.append(val)\n    return cache",
                    'impact': "Creates state leakage bugs across independent function calls."
                })
        self.generic_visit(node)

    def visit_BinOp(self, node):
        if isinstance(node.op, (ast.Div, ast.FloorDiv, ast.Mod)):
            if isinstance(node.right, ast.Constant) and node.right.value == 0:
                self.issues.append({
                    'category': 'Error',
                    'line': node.lineno,
                    'severity': 'High',
                    'code': 'PY-E002',
                    'message': "Division by zero detected.",
                    'explanation': "Attempting to divide or modulo an operand by a literal zero will trigger a ZeroDivisionError crash at runtime.",
                    'recommendation': "Verify logic calculations and check that denominator factors are non-zero before operation.",
                    'fix_example': "if denominator != 0:\n    result = numerator / denominator\nelse:\n    result = 0",
                    'impact': "Causes immediate runtime process termination or unhandled exceptions."
                })
        self.generic_visit(node)

    def visit_Call(self, node):
        is_os_system = False
        if isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name):
            if node.func.value.id == 'os' and node.func.attr == 'system':
                is_os_system = True
        elif isinstance(node.func, ast.Name) and node.func.id == 'system':
            is_os_system = True
            
        if is_os_system:
            self.issues.append({
                'category': 'Security',
                'line': node.lineno,
                'severity': 'Critical',
                'code': 'PY-S004',
                'message': "Dangerous shell execution via os.system() detected.",
                'explanation': "Using os.system() executes commands in a subshell, making it highly vulnerable to command injection if variable user inputs are concatenated.",
                'recommendation': "Avoid os.system(). Use the subprocess module with shell=False, passing arguments as a safe parsed list.",
                'fix_example': "import subprocess\nsubprocess.run(['echo', user_input], shell=False)",
                'impact': "Enables malicious shell command execution, potentially exposing all server files."
            })

        is_subprocess = False
        func_name = ""
        if isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name):
            if node.func.value.id == 'subprocess' and node.func.attr in ('call', 'run', 'Popen', 'check_output'):
                is_subprocess = True
                func_name = f"subprocess.{node.func.attr}"
        elif isinstance(node.func, ast.Name) and node.func.id in ('call', 'run', 'Popen', 'check_output'):
            is_subprocess = True
            func_name = node.func.id

        if is_subprocess:
            for kw in node.keywords:
                if kw.arg == 'shell' and isinstance(kw.value, ast.Constant) and kw.value.value is True:
                    self.issues.append({
                        'category': 'Security',
                        'line': node.lineno,
                        'severity': 'Critical',
                        'code': 'PY-S005',
                        'message': f"Insecure shell command execution in {func_name}(..., shell=True).",
                        'explanation': "Setting shell=True passes command strings directly to the system shell. If combined with dynamic string parameters, it allows remote command injection.",
                        'recommendation': "Disable shell integration (shell=False) and pass arguments as a structured array/list.",
                        'fix_example': "import subprocess\nsubprocess.run(['ping', '-c', '4', host], shell=False)",
                        'impact': "Enables remote execution of arbitrary shell processes with application privileges."
                    })

        if isinstance(node.func, ast.Name) and node.func.id in ('eval', 'exec'):
            self.issues.append({
                'category': 'Security',
                'line': node.lineno,
                'severity': 'Critical',
                'code': 'PY-S001',
                'message': f"Use of dangerous evaluation function '{node.func.id}()'.",
                'explanation': f"Evaluating raw strings using '{node.func.id}()' executes arbitrary code under full privileges, enabling RCE bugs.",
                'recommendation': "Avoid eval/exec. Replace with static parser algorithms, lookup tables, or safe mathematical parsers like ast.literal_eval.",
                'fix_example': "import ast\n# For safe literal inputs:\ndata_dict = ast.literal_eval(safe_string)",
                'impact': "Enables full Remote Code Execution (RCE) vulnerabilities."
            })

        if isinstance(node.func, ast.Name) and node.func.id == 'print':
            self.issues.append({
                'category': 'Best Practice',
                'line': node.lineno,
                'severity': 'Low',
                'code': 'PY-B005',
                'message': "Debug print statement left in production code.",
                'explanation': "Using print() statements for logging fills stdout streams, slows down execution, and risks exposing sensitive variables to logs.",
                'recommendation': "Remove print statements and implement a structured logging module (e.g. logging) with configured debug levels.",
                'fix_example': "import logging\nlogging.basicConfig(level=logging.INFO)\nlogging.info('User action processed successfully')",
                'impact': "Clogs execution logs and slows down standard runtime operation."
            })

        is_db_execute = False
        if isinstance(node.func, ast.Attribute) and node.func.attr == 'execute':
            is_db_execute = True
            
        if is_db_execute and len(node.args) > 0:
            query_arg = node.args[0]
            has_injection_vector = False
            
            if isinstance(query_arg, ast.JoinedStr):
                has_injection_vector = True
            elif isinstance(query_arg, ast.BinOp) and isinstance(query_arg.op, ast.Mod):
                if isinstance(query_arg.left, ast.Constant) and isinstance(query_arg.left.value, str):
                    if any(x in query_arg.left.value.upper() for x in ('SELECT', 'INSERT', 'UPDATE', 'DELETE', 'WHERE')):
                        has_injection_vector = True
            elif isinstance(query_arg, ast.Call) and isinstance(query_arg.func, ast.Attribute) and query_arg.func.attr == 'format':
                if isinstance(query_arg.func.value, ast.Constant) and isinstance(query_arg.func.value.value, str):
                    if any(x in query_arg.func.value.value.upper() for x in ('SELECT', 'INSERT', 'UPDATE', 'DELETE', 'WHERE')):
                        has_injection_vector = True

            if has_injection_vector:
                self.issues.append({
                    'category': 'Security',
                    'line': node.lineno,
                    'severity': 'Critical',
                    'code': 'PY-S003',
                    'message': "Vulnerability: Dynamic query formatting causes SQL Injection risk.",
                    'explanation': "Formatting SQL statements dynamically via f-strings or interpolation bypasses statement sanitization, allowing database injections.",
                    'recommendation': "Use parameterized query binds (?, %s) provided by connection drivers to isolate text content from database commands.",
                    'fix_example': "cursor.execute('SELECT * FROM users WHERE username = ?', (user_input,))",
                    'impact': "Enables direct unauthorized database operations, data leakage, or data loss."
                })

        # Risky call check
        is_risky_call = False
        risky_details = ""
        if isinstance(node.func, ast.Name):
            if node.func.id == 'open':
                is_risky_call = True
                risky_details = "File I/O operations ('open')"
            elif node.func.id == 'input':
                is_risky_call = True
                risky_details = "Interactive user input query ('input')"
            elif node.func.id in ('int', 'float') and len(node.args) > 0 and isinstance(node.args[0], ast.Call) and isinstance(node.args[0].func, ast.Name) and node.args[0].func.id == 'input':
                is_risky_call = True
                risky_details = "Numeric type casting of user input"
        elif isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name):
            if node.func.value.id in ('requests', 'urllib', 'socket'):
                is_risky_call = True
                risky_details = f"Network operation via '{node.func.value.id}'"

        if is_risky_call and self.try_stack == 0:
            self.issues.append({
                'category': 'Best Practice',
                'line': node.lineno,
                'severity': 'Low',
                'code': 'PY-B006',
                'message': f"Risk operation without Try-Except wrapper ({risky_details}).",
                'explanation': f"{risky_details} can fail due to external runtime conditions (missing files, network timeouts, invalid input types), causing the application to crash if unhandled.",
                'recommendation': "Wrap runtime-dependent call structures inside try-except blocks to catch exceptions gracefully.",
                'fix_example': "try:\n    with open('config.txt') as f:\n        data = f.read()\nexcept FileNotFoundError:\n    data = 'default_configs'",
                'impact': "Leaves the app vulnerable to crash failures under anomalous runtime inputs."
            })

        self.generic_visit(node)

    def visit_Try(self, node):
        self.try_stack += 1
        self.generic_visit(node)
        self.try_stack -= 1

    def visit_ExceptHandler(self, node):
        # 1. Bare except blocks
        if node.type is None:
            self.issues.append({
                'category': 'Warning',
                'line': node.lineno,
                'severity': 'Medium',
                'code': 'PY-W001',
                'message': "Bare except block catches all exceptions.",
                'explanation': "A bare 'except:' catches all errors, masking logic errors and preventing clean system shutdowns.",
                'recommendation': "Capture specific exceptions (e.g. ValueError, FileNotFoundError) or catch 'except Exception:' to preserve system overrides.",
                'fix_example': "try:\n    value = int(input())\nexcept ValueError:\n    print('Invalid format! Use digits only.')",
                'impact': "Silences critical application errors, making diagnostics extremely difficult."
            })
        # 2. Generic Exception catching
        elif isinstance(node.type, ast.Name) and node.type.id == 'Exception':
            self.issues.append({
                'category': 'Best Practice',
                'line': node.lineno,
                'severity': 'Low',
                'code': 'PY-B007',
                'message': "Generic exception handler (Exception) used.",
                'explanation': "Catching 'Exception' is too broad. It silences all standard failures, hiding unexpected syntax bugs or reference errors.",
                'recommendation': "Catch specific subclass exceptions that the try block is expected to throw.",
                'fix_example': "try:\n    data = open_file()\nexcept FileNotFoundError:\n    data = None",
                'impact': "Obscures logical errors, increasing technical debt and complicating bug tracking."
            })
        self.generic_visit(node)

    def visit_For(self, node):
        self.loop_stack.append(node)
        if len(self.loop_stack) > 1:
            self.issues.append({
                'category': 'Performance',
                'line': node.lineno,
                'severity': 'Medium',
                'code': 'PY-P002',
                'message': f"Performance Risk: Nested loop structure detected ({len(self.loop_stack)} levels deep).",
                'explanation': "Nesting loops multiplies computational complexity to O(N^2) or higher, causing significant CPU delays with large inputs.",
                'recommendation': "Minimize loop nesting. Use lookup maps (dict), lookup sets, or refactor algorithms to flat maps.",
                'fix_example': "# Instead of O(N^2) scan:\n# use hash set precalculation:\nkeys_set = set(list_b)\ncommon = [x for x in list_a if x in keys_set]",
                'impact': "Reduces execution performance exponentially with larger inputs (O(N^2) or worse)."
            })
        self.generic_visit(node)
        self.loop_stack.pop()

    def visit_While(self, node):
        is_infinite = False
        if isinstance(node.test, ast.Constant):
            if node.test.value:
                is_infinite = True
        elif isinstance(node.test, ast.NameConstant) and node.test.value is True:
            is_infinite = True

        if is_infinite:
            self.issues.append({
                'category': 'Warning',
                'line': node.lineno,
                'severity': 'Medium',
                'code': 'PY-W002',
                'message': "Infinite loop structure (e.g., 'while True') detected.",
                'explanation': "Using an unconstrained loop conditional block creates infinite loops. If there is no explicit break condition inside the loop body, it locks system threads.",
                'recommendation': "Ensure there is a guaranteed exit condition ('break' or logic return) inside the loop block, or use counter iterators.",
                'fix_example': "while True:\n    token = get_next_token()\n    if token is None:\n        break\n    process(token)",
                'impact': "Causes thread-locking, leading to high CPU usage or system unresponsiveness."
            })

        self.loop_stack.append(node)
        if len(self.loop_stack) > 1:
            self.issues.append({
                'category': 'Performance',
                'line': node.lineno,
                'severity': 'Medium',
                'code': 'PY-P002',
                'message': f"Performance Risk: Nested loop structure detected ({len(self.loop_stack)} levels deep).",
                'explanation': "Nesting loops multiplies the computational complexity to O(N^2) or higher, causing significant CPU delays with large inputs.",
                'recommendation': "Minimize loop nesting. Use lookup maps (dict), lookup sets, or refactor algorithms to flat maps.",
                'fix_example': "# Instead of O(N^2) scan:\n# use hash set precalculation:\nkeys_set = set(list_b)\ncommon = [x for x in list_a if x in keys_set]",
                'impact': "Reduces execution performance exponentially with larger inputs (O(N^2) or worse)."
            })
        self.generic_visit(node)
        self.loop_stack.pop()

def analyze_python(code):
    lines = code.split('\n')
    issues = []
    
    # Track complexity metrics
    comp_visitor = PythonComplexityVisitor()
    try:
        root_temp = ast.parse(code)
        comp_visitor.visit(root_temp)
    except:
        pass
        
    # Calculate Complexity metrics variables
    avg_complexity = int(sum(comp_visitor.func_complexities) / len(comp_visitor.func_complexities)) if comp_visitor.func_complexities else 1
    complexity_details = {
        'cyclomatic_complexity': max(comp_visitor.func_complexities) if comp_visitor.func_complexities else 1,
        'loop_count': comp_visitor.loop_count,
        'max_nesting_depth': comp_visitor.max_depth,
        'average_complexity': avg_complexity
    }

    # 1. Run AST Static Checkers
    try:
        root = ast.parse(code)
        visitor = PythonAstVisitor(lines)
        visitor.visit(root)
        issues.extend(visitor.issues)
        
        # Check module docstring
        if ast.get_docstring(root) is None:
            issues.append({
                'category': 'Best Practice',
                'line': 1,
                'severity': 'Low',
                'code': 'PY-B009',
                'message': "Missing module-level docstring.",
                'explanation': "Documenting module headers with descriptive block docstrings helps code readers understand library targets.",
                'recommendation': "Add a string comment explaining module context at the beginning of the file.",
                'fix_example': "\"\"\"\nModule calculations utility.\nProvides analysis mathematical metrics rules.\n\"\"\"",
                'impact': "Reduces documentation completeness and code maintainability."
            })
            
    except SyntaxError as e:
        issues.append({
            'category': 'Error',
            'line': e.lineno or 1,
            'severity': 'High',
            'code': 'PY-E001',
            'message': f"Syntax Error: {e.msg}",
            'explanation': f"The compiler failed to parse the file: {e.msg}.",
            'recommendation': "Fix the syntax formatting error to compile python code successfully.",
            'fix_example': "# Ensure correct indentation, matching quotes and parentheses",
            'impact': "Causes immediate compilation failure, making the application completely unrunnable."
        })
        return issues, complexity_details

    # 2. Text-Based Line Scanning (API/credentials, long lines check)
    secret_patterns = [
        (r'(?i)(password|passwd|api_key|apikey|secret|token|private_key|auth_token|credentials)\s*[:=]\s*[\'"]([^\'"]+)[\'"]', 'PY-S002'),
    ]
    
    for idx, line in enumerate(lines, 1):
        stripped = line.strip()
        if stripped.startswith('#'):
            continue
            
        # Check PEP8 Line length (80 characters limit)
        if len(line) > 80:
            issues.append({
                'category': 'Best Practice',
                'line': idx,
                'severity': 'Low',
                'code': 'PY-B010',
                'message': f"Line too long ({len(line)} chars).",
                'explanation': "PEP8 style guidelines recommend keeping lines limited to 79 characters for readability on split displays.",
                'recommendation': "Wrap line segments or split statements across multiple lines.",
                'fix_example': "result_value = (\n    arg1 + arg2 + arg3\n)",
                'impact': "Decreases screen readability and layout scanning comfort."
            })

        for pattern, code_id in secret_patterns:
            match = re.search(pattern, stripped)
            if match:
                if not any(x['line'] == idx and x['code'] == 'PY-S002' for x in issues):
                    issues.append({
                        'category': 'Security',
                        'line': idx,
                        'severity': 'Critical',
                        'code': code_id,
                        'message': "Hardcoded credential/secret key pattern exposed.",
                        'explanation': "Hardcoded passwords or authentication secrets exposed inside repository code can easily be leaked in public logs or version control tags.",
                        'recommendation': "Store secrets in secure server configuration environments or load via process variables.",
                        'fix_example': "import os\nDB_PASS = os.environ.get('DB_PASSWORD')",
                        'impact': "Enables attackers to bypass authentication controls and compromise backend systems."
                    })

    issues.sort(key=lambda x: x['line'])
    return issues, complexity_details
