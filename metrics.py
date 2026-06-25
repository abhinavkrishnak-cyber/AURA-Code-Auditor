import re
import math

def calculate_halstead(code, language):
    """
    Calculates Halstead metrics for a given code block.
    """
    # Strip comments to prevent counting comment words as operands
    if language in ('javascript', 'typescript', 'java', 'cpp'):
        code = re.sub(r'//.*', '', code)
        code = re.sub(r'/\*.*?\*/', '', code, flags=re.DOTALL)
    elif language == 'python':
        code = re.sub(r'#.*', '', code)
        code = re.sub(r'"""(.*?)"""', '', code, flags=re.DOTALL)
        code = re.sub(r"'''(.*?)'''", '', code, flags=re.DOTALL)

    # Common operators patterns
    operators_patterns = [
        r'\+', r'\-', r'\*', r'/', r'%', r'==', r'!=', r'<=', r'>=', r'<', r'>', r'=',
        r'\+\+', r'\-\-', r'\+=', r'\-=', r'\*=', r'/=', r'&=', r'\|=', r'\^=',
        r'&&', r'\|\|', r'!', r'&', r'\|', r'\^', r'~', r'<<', r'>>',
        r'\bif\b', r'\belse\b', r'\bfor\b', r'\bwhile\b', r'\breturn\b', r'\bswitch\b', r'\bcase\b',
        r'\btry\b', r'\bcatch\b', r'\bexcept\b', r'\bthrow\b', r'\bbreak\b', r'\bcontinue\b'
    ]
    
    # Count operators
    flat_operators = []
    for pat in operators_patterns:
        matches = re.findall(pat, code)
        if matches:
            flat_operators.extend(matches)
            
    total_operators = len(flat_operators)
    unique_operators = len(set(flat_operators))
    
    if unique_operators == 0:
        unique_operators = 1
    if total_operators == 0:
        total_operators = 1

    # Extract literals as operands
    # Double/single quoted strings
    strings = re.findall(r'"[^"\\]*(?:\\.[^"\\]*)*"|\'[^\'\\]*(?:\\.[^\'\\]*)*\'', code)
    # Numbers
    numbers = re.findall(r'\b\d+(?:\.\d+)?\b', code)
    
    # Identifiers (words not matching keywords)
    keywords = {
        'python': {'if', 'else', 'elif', 'for', 'while', 'return', 'import', 'from', 'as', 'def', 'class', 'try', 'except', 'finally', 'pass', 'break', 'continue', 'in', 'is', 'not', 'and', 'or', 'None', 'True', 'False'},
        'javascript': {'if', 'else', 'for', 'while', 'return', 'import', 'export', 'from', 'function', 'class', 'const', 'let', 'var', 'try', 'catch', 'finally', 'break', 'continue', 'new', 'this', 'null', 'undefined', 'true', 'false', 'typeof'},
        'typescript': {'if', 'else', 'for', 'while', 'return', 'import', 'export', 'from', 'function', 'class', 'const', 'let', 'var', 'try', 'catch', 'finally', 'break', 'continue', 'new', 'this', 'null', 'undefined', 'true', 'false', 'typeof', 'interface', 'type', 'any', 'string', 'number', 'boolean', 'namespace', 'readonly', 'as'},
        'java': {'if', 'else', 'for', 'while', 'return', 'import', 'package', 'class', 'interface', 'public', 'private', 'protected', 'static', 'final', 'try', 'catch', 'finally', 'throw', 'throws', 'new', 'this', 'null', 'true', 'false', 'int', 'double', 'float', 'long', 'boolean', 'char', 'void'},
        'cpp': {'if', 'else', 'for', 'while', 'return', 'include', 'class', 'struct', 'public', 'private', 'protected', 'static', 'const', 'try', 'catch', 'throw', 'new', 'delete', 'this', 'nullptr', 'true', 'false', 'int', 'double', 'float', 'long', 'bool', 'char', 'void', 'namespace', 'using'}
    }
    
    lang_keys = keywords.get(language, keywords['python'])
    words = re.findall(r'\b[a-zA-Z_][a-zA-Z0-9_]*\b', code)
    identifiers = [w for w in words if w not in lang_keys]

    all_operands = strings + numbers + identifiers
    total_operands = len(all_operands)
    unique_operands = len(set(all_operands))
    
    if unique_operands == 0:
        unique_operands = 1
    if total_operands == 0:
        total_operands = 1

    n1, n2, N1, N2 = unique_operators, unique_operands, total_operators, total_operands
    
    vocabulary = n1 + n2
    length = N1 + N2
    volume = length * math.log2(vocabulary) if vocabulary > 0 else 0
    difficulty = (n1 / 2.0) * (N2 / n2)
    effort = difficulty * volume
    time = effort / 18.0
    bugs = volume / 3000.0

    return {
        'n1': n1,
        'n2': n2,
        'N1': N1,
        'N2': N2,
        'vocabulary': vocabulary,
        'length': length,
        'volume': round(volume, 2),
        'difficulty': round(difficulty, 2),
        'effort': round(effort, 2),
        'time_seconds': round(time, 2),
        'time_minutes': round(time / 60.0, 2),
        'bugs': round(bugs, 4)
    }

def calculate_complexity_fallback(code, language):
    """
    Fallback Cyclomatic Complexity parser utilizing regex patterns.
    """
    lines = code.split('\n')
    complexity = 1
    for line in lines:
        stripped = line.strip()
        if stripped.startswith('//') or stripped.startswith('#') or stripped.startswith('/*') or stripped.startswith('*'):
            continue
        # Check decision branches
        branches = re.findall(r'\b(if|for|while|catch|elif|switch|case)\b', stripped)
        complexity += len(branches)
        if language in ('javascript', 'typescript', 'java', 'cpp'):
            # Logical AND/OR operators also represent binary choices
            operators = re.findall(r'(&&|\|\|)', stripped)
            complexity += len(operators)
    return complexity

def calculate_maintainability_index(volume, complexity, loc, file_issues=[]):
    """
    Calculates the Maintainability Index (MI) based on custom issue deductions:
    - Base = 100
    - Critical Security Issue = -10
    - High Security Issue = -5
    - Missing Documentation = -5
    - Missing Error Handling = -5
    - Long Functions = -10
    - Nested Loops = -10
    - Complex Functions = -15
    """
    deductions = 0
    for issue in file_issues:
        category = issue.get('category', 'Warning')
        severity = issue.get('severity', 'Medium')
        code = issue.get('code', '')
        msg = issue.get('message', '').lower()
        
        if category == 'Security' and severity == 'Critical':
            deductions += 10
        elif category == 'Security' and severity == 'High':
            deductions += 5
        elif code == 'PY-B009' or 'docstring' in msg or 'documentation' in msg or 'missing documentation' in msg or 'missing docstring' in msg:
            deductions += 5
        elif code in ('PY-W001', 'JAVA-W001') or 'empty except' in msg or 'empty catch' in msg or 'missing exception' in msg or 'missing error handling' in msg:
            deductions += 5
        elif code == 'PY-B002' or 'too long' in msg or 'long function' in msg:
            deductions += 10
        elif code in ('PY-P002', 'JAVA-P002', 'JS-P001', 'CPP-P002', 'TS-P001') or 'nested loop' in msg:
            deductions += 10
        elif code in ('PY-M001', 'JS-M001', 'JAVA-M001', 'CPP-M001', 'TS-M001') or 'complexity' in msg or 'complex' in msg:
            deductions += 15
            
    final_mi = max(0, min(100, 100 - deductions))
    return float(final_mi)
