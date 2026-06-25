# AURA - Offline Multi-Language Code Auditor

AURA is a lightweight, high-performance, and secure local web application designed to analyze and audit source code across multiple programming languages. It runs **fully offline** without relying on external AI API keys, ensuring complete code privacy.

---

## Supported Languages & Tools

| Language | Primary Linters Supported | Fallback Diagnostics Provided |
| :--- | :--- | :--- |
| **Python** | Pylint, Flake8, Bandit | AST parsing syntax checks, PEP8 warnings, secret leaks, mutable defaults, SQL injection |
| **JavaScript** | ESLint | scoping (`var`), loose equality (`==`), unsafe evaluations (`eval()`), XSS risk (`innerHTML`), credential logs |
| **Java** | Checkstyle | naming standards, direct System streams, unbuffered file I/O, empty catch blocks, credentials |
| **C / C++** | Cppcheck | gets() buffer overflows, raw malloc leaks, C-style casts, namespace pollution, credential exposures |

---

## Features

1. **Cyberpunk Glassmorphism Dark UI**: Fully responsive frontend dashboard designed with glowing metric nodes and clear charts.
2. **Syntax Highlighted Editor**: Backed by CodeMirror 5 with material styling and bracket matching.
3. **Circular Visual Score Gauges**: Real-time calculated Quality and Security Scores.
4. **Interactive Line Anchors**: Click on code issues to jump directly to the target line in the editor.
5. **Downloadable PDF Reports**: Professional, stylized audits built on the fly using ReportLab.
6. **SQLite History Logging**: Saved scans and metric logs to track issues and code improvement over time.
7. **Chart.js Dashboard**: Visualizes scan distributions, daily audits, and issue trends.

---

## Windows Installation & Quick Start

### 1. Simple Quick Start (Automated)

Double-click the `run.bat` file in the project folder. This startup script will:
- Check for Python 3 installation.
- Create a sandboxed Python virtual environment (`venv`).
- Activate the virtual environment.
- Install and upgrade pip dependencies (`requirements.txt`).
- Launch the Flask server at `http://127.0.0.1:5000`.

### 2. Manual Step-by-Step Installation

1. Open PowerShell or Command Prompt in the project directory:
   ```cmd
   cd c:\Users\ASUS\OneDrive\Desktop\programs
   ```
2. Create the virtual environment:
   ```cmd
   python -m venv venv
   ```
3. Activate the environment:
   ```cmd
   call venv\Scripts\activate
   ```
4. Install python dependencies:
   ```cmd
   pip install -r requirements.txt
   ```
5. Start the web server:
   ```cmd
   python app.py
   ```
6. Open your web browser and navigate to: [http://127.0.0.1:5000](http://127.0.0.1:5000)

---

## Installing External Linters on Windows

By default, the backend operates in **Heuristic Fallback Mode**, scanning files using internal AST parser rules. To unlock the full power of native linters, install the CLI binaries on your host system:

### 1. Python Linters (Pylint, Flake8, Bandit)
These are already listed in `requirements.txt` and will install automatically when setup runs.

### 2. JavaScript Linter (ESLint)
1. Install [Node.js](https://nodejs.org/).
2. Open terminal and install ESLint globally:
   ```cmd
   npm install -g eslint
   ```

### 3. C/C++ Linter (Cppcheck)
1. Download the installer from the [Cppcheck Official Site](https://cppcheck.sourceforge.io/).
2. Run the installer and ensure you check **"Add to PATH"** during installation.
3. Verify by opening a new command prompt and running `cppcheck --version`.

### 4. Java Linter (Checkstyle)
1. Download the Checkstyle jar from [checkstyle.org](https://checkstyle.org/).
2. Configure a wrapper command script named `checkstyle.cmd` in your system path, pointing to:
   ```cmd
   java -jar path\to\checkstyle-10.x-all.jar %*
   ```
