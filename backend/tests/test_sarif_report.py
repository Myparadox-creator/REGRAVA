import json, subprocess, sys
from app.analyzer.report_builder import ReportBuilder
from app.models.analysis import AnalysisResult
from app.models.finding import ChangedFileRef, Finding

def _result():
    findings=[
        Finding(id="f1", category="secrets", severity="high", title="Hardcoded key sk-live-1234567890abcdef", summary="token=supersecretvalue123", confidence="high", recommendation="Rotate it", changed_file=ChangedFileRef(path="app/config.py", line=12)),
        Finding(id="f2", category="injection", severity="medium", title="SQL injection", summary="desc", confidence="high", recommendation="fix", changed_file=ChangedFileRef(path="app/db.py", line=40)),
        Finding(id="f3", category="configuration", severity="low", title="Weak config", summary="desc", confidence="high", recommendation="fix", changed_file=ChangedFileRef(path="app/main.py", line=5)),
        Finding(id="f4", category="configuration", severity="info", title="Note", summary="desc", confidence="high", recommendation="fix"),
    ]
    return AnalysisResult(analysis_id="a1", target_name="demo", base_ref="base", head_ref="head", status="completed", created_at="2026-12-26T00:00:00Z", findings=findings)

def test_sarif_structure_and_levels():
    data=json.loads(ReportBuilder.to_sarif(_result()))
    assert data["version"]=="2.1.0" and "sarif-2.1.0" in data["$schema"]
    run=data["runs"][0]
    rules=run["tool"]["driver"]["rules"]
    assert {r["id"] for r in rules}=={"regrava/secrets","regrava/injection","regrava/configuration"}
    levels=[r["level"] for r in run["results"]]
    assert levels==["error","warning","note","note"]
    loc=run["results"][0]["locations"][0]["physicalLocation"]
    assert loc["artifactLocation"]["uri"]=="app/config.py"
    assert loc["region"]["startLine"]==12

def test_sarif_redacts_secrets():
    out=ReportBuilder.to_sarif(_result())
    assert "sk-live-1234567890abcdef" not in out
    assert "supersecretvalue123" not in out
    assert "[REDACTED]" in out

def test_cli_sarif_demo():
    backend_dir=__file__.rsplit("/tests/",1)[0]
    proc=subprocess.run([sys.executable,"-m","app.cli","analyze","--demo","breaking","--format","sarif"],capture_output=True,text=True,cwd=backend_dir)
    assert proc.returncode in (0,1), proc.stderr
    data=json.loads(proc.stdout[proc.stdout.index("{"):])
    assert data["version"]=="2.1.0"
    assert data["runs"][0]["results"]
