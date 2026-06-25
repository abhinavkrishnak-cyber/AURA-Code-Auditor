import re

def analyze_cpp(code):
    lines = code.split('\n')
    issues = []
    
    # Track complexity metrics
    loop_count = 0
    max_nesting = 0
    current_nesting = 0
    cyclomatic_complexity = 1
    
    allocations = []
    deallocations = set()
    
    # 1. First pass to track allocations vs deallocations
    for idx, line in enumerate(lines, 1):
        stripped = line.strip()
        if stripped.startswith('//') or stripped.startswith('*'):
            continue
            
        # Nesting depth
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

        new_match = re.search(r'\b(\w+)\s*\*?\s+(\w+)\s*=\s*(new\s+|malloc|calloc)\b', stripped)
        if new_match:
            ptr_type, ptr_var, alloc_type = new_match.groups()
            allocations.append((ptr_var, alloc_type.strip(), idx))
            
        delete_match = re.search(r'\bdelete(\s*\[\s*\])?\s+(\w+)', stripped)
        if delete_match:
            deallocations.add(delete_match.group(2))
        free_match = re.search(r'\bfree\s*\(\s*(\w+)\s*\)', stripped)
        if free_match:
            deallocations.add(free_match.group(1))

    # Output memory leak issues
    for ptr_var, alloc_type, line_no in allocations:
        if ptr_var not in deallocations:
            issues.append({
                'category': 'Performance',
                'line': line_no,
                'severity': 'Medium',
                'code': 'CPP-P001',
                'message': f"Memory Leak Risk: Raw memory allocated ('{alloc_type}') to '{ptr_var}' is never freed.",
                'explanation': f"The variable '{ptr_var}' was dynamically allocated using '{alloc_type}', but there is no matching 'delete' or 'free()' in this scope. This causes system memory leakages.",
                'recommendation': "Deallocate dynamic memory when out of scope, or use modern C++ smart pointers (std::unique_ptr or std::shared_ptr) to automate scope collections.",
                'fix_example': "std::unique_ptr<int[]> array(new int[50]);\n// Memory will be automatically released when array variable goes out of scope.",
                'impact': "Degrades systems memory allocations, eventually causing sudden process terminations via Out-Of-Memory limits."
            })

    null_ptrs = set()
    in_block_comment = False
    
    # 2. Line by line checkers
    for idx, line in enumerate(lines, 1):
        stripped = line.strip()
        
        if '/*' in stripped:
            in_block_comment = True
        if '*/' in stripped:
            in_block_comment = False
            continue
        if in_block_comment or stripped.startswith('//') or stripped.startswith('*'):
            continue

        # Variable naming checks (should follow snake_case in C/C++ style)
        # Match pointer or variable assignments
        naming_match = re.search(r'\b(int|double|float|char|bool|auto|int\*|double\*|char\*)\s+(\w+)\s*=', stripped)
        if naming_match:
            v_type, v_name = naming_match.groups()
            # If variable contains capital letters and is not a constant
            if any(c.isupper() for c in v_name) and not v_name.isupper() and len(v_name) > 2:
                issues.append({
                    'category': 'Best Practice',
                    'line': idx,
                    'severity': 'Low',
                    'code': 'CPP-B008',
                    'message': f"Variable '{v_name}' violates snake_case convention.",
                    'explanation': "C/C++ variable definitions should follow lowercase snake_case conventions to match core programming guidelines.",
                    'recommendation': "Rename the variable to follow snake_case formatting.",
                    'fix_example': "int active_connections = 5;",
                    'impact': "Violates coding standards, reducing readability."
                })

        # 1. Dangerous gets() usage
        if 'gets(' in stripped:
            issues.append({
                'category': 'Security',
                'line': idx,
                'severity': 'Critical',
                'code': 'CPP-S001',
                'message': "Severe Vulnerability: Deprecated gets() function usage.",
                'explanation': "gets() does not perform boundary checks on inputs. Calling gets() is a critical security vulnerability that enables stack buffer overflows and Remote Code Execution.",
                'recommendation': "Replace gets() with fgets(buffer, sizeof(buffer), stdin) or C++ std::getline.",
                'fix_example': "std::string name;\nstd::getline(std::cin, name);",
                'impact': "Enables attackers to hijack program instruction pointers, resulting in full remote code execution."
            })

        # 2. strcpy and strcat
        if 'strcpy(' in stripped or 'strcat(' in stripped:
            func = 'strcpy' if 'strcpy' in stripped else 'strcat'
            issues.append({
                'category': 'Security',
                'line': idx,
                'severity': 'High',
                'code': 'CPP-S002',
                'message': f"Vulnerability: Unsafe string copy via {func}().",
                'explanation': f"The function '{func}()' does not limit copying actions based on destination buffer boundaries, exposing the stack to buffer overflow exploitation.",
                'recommendation': "Use boundary-safe alternatives like strncpy() / strncat() or std::string.",
                'fix_example': "strncpy(dest, src, sizeof(dest) - 1);\ndest[sizeof(dest) - 1] = '\\0';",
                'impact': "Allows stack memory overwrites, causing memory corruption crashes and exploitation risks."
            })

        # 3. sprintf
        if 'sprintf(' in stripped:
            issues.append({
                'category': 'Security',
                'line': idx,
                'severity': 'High',
                'code': 'CPP-S004',
                'message': "Vulnerability: Buffer overflow risk via sprintf().",
                'explanation': "sprintf() does not constrain character counts written to target destination strings. If formatting data is larger than target arrays, memory corrupts.",
                'recommendation': "Use snprintf() which limits write bytes to target dimensions.",
                'fix_example': "snprintf(buffer, sizeof(buffer), \"User: %s\", username);",
                'impact': "Causes buffer overflows when string variables exceed fixed dimension sizes."
            })

        # 4. C-style casts
        cast_match = re.search(r'\(\s*([a-zA-Z_][a-zA-Z0-9_]*\s*\*?\s*)\)\s*([a-zA-Z_][a-zA-Z0-9_]*)', stripped)
        if cast_match:
            cast_type, cast_var = cast_match.groups()
            if cast_type.strip() not in ('return', 'if', 'while', 'switch', 'sizeof', 'throw'):
                issues.append({
                    'category': 'Best Practice',
                    'line': idx,
                    'severity': 'Low',
                    'code': 'CPP-B002',
                    'message': "Avoid C-style explicit casts.",
                    'explanation': "C-style casts bypass static validation checks, potentially hiding runtime data conversions. They make code hard to read and compile.",
                    'recommendation': "Use explicit C++ cast operators: static_cast, reinterpret_cast, or const_cast.",
                    'fix_example': "double* d_ptr = reinterpret_cast<double*>(int_array);",
                    'impact': "Disables standard compiler static checks, masking risky cast operations."
                })

        # 5. Hardcoded credentials
        if re.search(r'(?i)(password|secret|token|apikey|api_key|credentials)\s*=\s*[\'"][^\'"]+[\'"]', stripped):
            issues.append({
                'category': 'Security',
                'line': idx,
                'severity': 'Critical',
                'code': 'CPP-S003',
                'message': "Hardcoded credential/secret exposed.",
                'explanation': "Hardcoding system tokens or API passwords exposes resources to leaks.",
                'recommendation': "Load keys from external configs or compile scripts using secure build variables.",
                'fix_example': "const char* api_key = std::getenv(\"AURA_API_KEY\");",
                'impact': "Allows credential leakage, enabling unauthorized system accesses."
            })

        # 6. Null pointer dereference
        null_assign = re.search(r'\b(\w+)\s*=\s*(nullptr|NULL|0)\b', stripped)
        if null_assign:
            null_ptrs.add(null_assign.group(1))
            
        for ptr in list(null_ptrs):
            if re.search(rf'\b{ptr}->|\*{ptr}\b', stripped):
                issues.append({
                    'category': 'Error',
                    'line': idx,
                    'severity': 'High',
                    'code': 'CPP-E002',
                    'message': f"Potential Null Pointer Dereference on '{ptr}'.",
                    'explanation': f"The pointer variable '{ptr}' was previously initialized to a null reference (nullptr or NULL) and is dereferenced here without check validations, causing immediate segmentation fault crashes.",
                    'recommendation': "Always verify that pointer targets are not null (nullptr) before calling member attributes or values.",
                    'fix_example': "if (ptr != nullptr) {\n    ptr->execute();\n}",
                    'impact': "Triggers immediate kernel segmentation faults, crashing the process."
                })
                null_ptrs.remove(ptr)

    complexity_details = {
        'cyclomatic_complexity': cyclomatic_complexity,
        'loop_count': loop_count,
        'max_nesting_depth': max_nesting,
        'average_complexity': cyclomatic_complexity
    }

    issues.sort(key=lambda x: x['line'])
    return issues, complexity_details
