"""
Unit tests for REGRAVA SecurityAnalyzer.
Validates detection and evidence generation for:
- Secrets & Credentials (with redaction verification)
- SQL Injection & Command Injection
- XSS & Dynamic Execution
- Missing Resource Ownership checks
- Path Traversal & SSRF
- Insecure CORS policies
"""

import pytest

from app.analyzer.security_analyzer import SecurityAnalyzer
from app.models.finding import FindingCategory, Severity


def test_secret_scanning_and_redaction():
    analyzer = SecurityAnalyzer()
    code = """
AWS_SECRET = "AKIA1234567890ABCDEF"
GITHUB_TOKEN = "ghp_1234567890abcdefghijklmnopqrstuvwx"
STRIPE_KEY = "sk-live-1234567890abcdef1234567890abcdef"
"""
    findings = analyzer.analyze_file("backend/config.py", code)
    assert len(findings) >= 3

    categories = [f.category for f in findings]
    assert all(c == FindingCategory.SECRETS for c in categories)

    # Check secret redaction - full secret should never appear in evidence or symbol
    for f in findings:
        assert f.severity == Severity.HIGH
        assert "AKIA1234567890ABCDEF" not in f.changed_file.symbol
        assert "ghp_1234567890abcdefghijklmnopqrstuvwx" not in f.changed_file.symbol
        assert "****" in f.changed_file.symbol


def test_sql_injection_detection():
    analyzer = SecurityAnalyzer()
    code = """
def get_user(cursor, user_id):
    query = f"SELECT * FROM users WHERE id = '{user_id}'"
    cursor.execute(query)
"""
    findings = analyzer.analyze_file("backend/db.py", code)
    sqli = [f for f in findings if f.category == FindingCategory.INJECTION and "SQL" in f.title]
    assert len(sqli) == 1
    assert sqli[0].severity == Severity.HIGH
    assert sqli[0].changed_file.line == 3
    assert "f-string" in sqli[0].evidence[0] or "interpolation" in sqli[0].evidence[0]


def test_command_injection_detection():
    analyzer = SecurityAnalyzer()
    code = """
import subprocess

def run_backup(path):
    subprocess.run(f"tar -czf backup.tar.gz {path}", shell=True)
"""
    findings = analyzer.analyze_file("backend/tasks.py", code)
    cmd = [f for f in findings if f.category == FindingCategory.INJECTION and "Command" in f.title]
    assert len(cmd) == 1
    assert cmd[0].severity == Severity.HIGH
    assert cmd[0].changed_file.line == 5


def test_xss_detection():
    analyzer = SecurityAnalyzer()
    code = """
import React from 'react';

export const CommentView = ({ htmlContent }: { htmlContent: string }) => {
  return <div dangerouslySetInnerHTML={{ __html: htmlContent }} />;
};
"""
    findings = analyzer.analyze_file("frontend/src/CommentView.tsx", code)
    xss = [f for f in findings if f.category == FindingCategory.INJECTION and "Cross-Site Scripting" in f.title]
    assert len(xss) == 1
    assert xss[0].severity == Severity.HIGH


def test_missing_resource_ownership_check():
    analyzer = SecurityAnalyzer()
    code = """
from fastapi import FastAPI
app = FastAPI()

@app.get("/api/users/{user_id}/profile")
def get_profile(user_id: int):
    # Missing ownership validation
    return {"profile_id": user_id, "email": "test@example.com"}
"""
    findings = analyzer.analyze_file("backend/routes.py", code)
    auth_findings = [f for f in findings if f.category == FindingCategory.AUTHENTICATION]
    assert len(auth_findings) == 1
    assert "user_id" in auth_findings[0].title
    assert auth_findings[0].severity == Severity.HIGH


def test_path_traversal_detection():
    analyzer = SecurityAnalyzer()
    code = """
def get_file(filename: str):
    with open(f"/app/uploads/{filename}", "r") as f:
        return f.read()
"""
    findings = analyzer.analyze_file("backend/files.py", code)
    traversal = [f for f in findings if f.category == FindingCategory.INPUT_VALIDATION and "Path Traversal" in f.title]
    assert len(traversal) == 1
    assert traversal[0].severity == Severity.HIGH


def test_ssrf_detection():
    analyzer = SecurityAnalyzer()
    code = """
import httpx

async def fetch_remote(user_url: str):
    async with httpx.AsyncClient() as client:
        return await client.get(user_url)
"""
    findings = analyzer.analyze_file("backend/proxy.py", code)
    ssrf = [f for f in findings if f.category == FindingCategory.INPUT_VALIDATION and "SSRF" in f.title]
    assert len(ssrf) == 1


def test_insecure_cors_detection():
    analyzer = SecurityAnalyzer()
    code = """
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
)
"""
    findings = analyzer.analyze_file("backend/main.py", code)
    cors = [f for f in findings if f.category == FindingCategory.CONFIGURATION and "CORS" in f.title]
    assert len(cors) == 1
    assert cors[0].severity == Severity.HIGH


def test_sql_injection_format_and_concatenation():
    analyzer = SecurityAnalyzer()
    code_format = """
def get_user_format(cursor, user_id):
    query = "SELECT * FROM users WHERE id = '{}'".format(user_id)
    cursor.execute(query)
"""
    findings_fmt = analyzer.analyze_file("backend/db_format.py", code_format)
    sqli_fmt = [f for f in findings_fmt if f.category == FindingCategory.INJECTION and "SQL" in f.title]
    assert len(sqli_fmt) >= 1

    code_concat = """
def get_user_concat(cursor, user_id):
    query = "SELECT * FROM users WHERE id = '" + str(user_id) + "'"
    cursor.execute(query)
"""
    findings_concat = analyzer.analyze_file("backend/db_concat.py", code_concat)
    sqli_concat = [f for f in findings_concat if f.category == FindingCategory.INJECTION and "SQL" in f.title]
    assert len(sqli_concat) >= 1


def test_dependency_cve_version_parsing():
    analyzer = SecurityAnalyzer()
    # Safe versions - must NOT be flagged
    safe_reqs = """
requests==2.32.3
cryptography==42.0.0
flask>=3.0.0
"""
    findings_safe = analyzer.analyze_file("requirements.txt", safe_reqs)
    dep_safe = [f for f in findings_safe if f.category == FindingCategory.DEPENDENCY]
    assert len(dep_safe) == 0

    # Vulnerable versions - MUST be flagged
    vuln_reqs = """
requests==2.30.0
urllib3<1.26.17
cryptography<=40.0.0
"""
    findings_vuln = analyzer.analyze_file("requirements.txt", vuln_reqs)
    dep_vuln = [f for f in findings_vuln if f.category == FindingCategory.DEPENDENCY]
    assert len(dep_vuln) == 3


def _dynamic_execution_symbols(code):
    findings = SecurityAnalyzer().analyze_file("backend/loader.py", code)
    return [f.changed_file.symbol for f in findings if f.id.startswith("SEC-DYN")]


@pytest.mark.parametrize("code, symbol", [
    ("eval(expr)", "eval"),
    ("exec(source)", "exec"),
    ("import builtins\nbuiltins.eval(expr)", "eval"),
    ("import pickle\npickle.loads(data)", "pickle.loads"),
    ("import pickle\npickle.load(f)", "pickle.load"),
    ("import _pickle\n_pickle.loads(data)", "pickle.loads"),
    ("import marshal\nmarshal.loads(data)", "marshal.loads"),
    ("import marshal\nmarshal.load(f)", "marshal.load"),
    ("import shelve\nshelve.open(path)", "shelve.open"),
    ("import cloudpickle\ncloudpickle.loads(data)", "cloudpickle.loads"),
    ("import dill\ndill.loads(data)", "dill.loads"),
    # The same functions under an imported name
    ("import pickle as p\np.loads(data)", "pickle.loads"),
    ("from pickle import loads\nloads(data)", "pickle.loads"),
    ("from pickle import load as read\nread(f)", "pickle.load"),
    ("from pickle import *\nloads(data)", "pickle.loads"),
    ("from _pickle import *\nloads(data)", "pickle.loads"),
    # yaml.load is only safe with an explicit safe loader
    ("import yaml\nyaml.load(data)", "yaml.load"),
    ("import yaml\nyaml.load(data, Loader=yaml.Loader)", "yaml.load"),
    ("import yaml\nyaml.load(data, yaml.FullLoader)", "yaml.load"),
    ("import yaml\nyaml.unsafe_load(data)", "yaml.unsafe_load"),
    ("import yaml\nyaml.unsafe_load_all(data)", "yaml.unsafe_load_all"),
    ("import yaml\nyaml.load_all(data, Loader=yaml.UnsafeLoader)", "yaml.load_all"),
    ("import yaml\nfrom other import SafeLoader\nyaml.load(data, Loader=SafeLoader)", "yaml.load"),
    # A name that is bound somewhere else does not hide the real call
    ("def load(eval):\n    return eval\neval(expr)", "eval"),
    ("import pickle\ndef read(data):\n    value = pickle.loads(data)\n    return value", "pickle.loads"),
    ("def read(data):\n    import pickle\n    return pickle.loads(data)", "pickle.loads"),
    ("def read(data):\n    yaml = importlib.import_module('yaml')\n    return yaml.load(data)", "yaml.load"),
    ("class Model:\n    def eval(self):\n        return eval(self.code)", "eval"),
])
def test_dynamic_execution_detection(code, symbol):
    assert _dynamic_execution_symbols(code) == [symbol]


@pytest.mark.parametrize("code", [
    "import json\njson.loads(data)",
    "import toml\ntoml.loads(data)",
    "from json import loads\nloads(data)",
    "import ast\nast.literal_eval(data)",
    "import yaml\nyaml.safe_load(data)",
    "import yaml\nyaml.load(data, Loader=yaml.SafeLoader)",
    "import yaml\nyaml.load(data, yaml.CSafeLoader)",
    "from yaml import load, CSafeLoader as FastLoader\nload(data, Loader=FastLoader)",
    "import yaml\nyaml.load_all(data, Loader=yaml.SafeLoader)",
    "from yaml import *\nload(data, Loader=SafeLoader)",
    # A parameter or local name hides the builtin or the import
    "def run(eval, expr):\n    return eval(expr)",
    "import pickle\ndef read(pickle, data):\n    return pickle.loads(data)",
    "import pickle\ndef read(data):\n    pickle = make_reader()\n    return pickle.loads(data)",
    "def outer(exec):\n    def inner(source):\n        return exec(source)\n    return inner",
    "run = lambda eval, expr: eval(expr)",
    "def exec(command):\n    return command\nexec('ls')",
    # Methods that only share a name with the builtins or with pickle
    "model.eval()",
    "session.exec(statement)",
    "self.pickle.loads(data)",
    "YAML().load(data)",
])
def test_safe_calls_are_not_dynamic_execution(code):
    assert _dynamic_execution_symbols(code) == []
