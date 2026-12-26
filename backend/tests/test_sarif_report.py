import json
from app.analyzer.report_builder import ReportBuilder
from app.cli import run_cli
from app.models.analysis import AnalysisResult
from app.models.finding import ChangedFileRef, Finding

def _result():
    findings=[
        Finding(id="f1", category="secrets", severity="high", title="Hardcoded key sk-live-1234567890abcdef", summary="token=supersecretvalue123", confidence="high", recommendation="Rotate github_pat_1234567890abcdef", changed_file=ChangedFileRef(path="app/config.py", line=12, symbol="key = 'sk-ant-1234567890abcdef'")),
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
    assert [r["ruleId"] for r in run["results"]]==["regrava/secrets","regrava/injection","regrava/configuration","regrava/configuration"]
    levels=[r["level"] for r in run["results"]]
    assert levels==["error","warning","note","note"]
    loc=run["results"][0]["locations"][0]["physicalLocation"]
    assert loc["artifactLocation"]["uri"]=="app/config.py"
    assert loc["region"]["startLine"]==12

def test_sarif_redacts_secrets():
    out=ReportBuilder.to_sarif(_result())
    assert "sk-live-1234567890abcdef" not in out
    assert "sk-ant-1234567890abcdef" not in out
    assert "github_pat_1234567890abcdef" not in out
    assert "supersecretvalue123" not in out
    assert "[REDACTED]" in out

def test_cli_sarif_demo(capsys):
    code=run_cli(["analyze","--demo","breaking","--format","sarif"])
    captured=capsys.readouterr()
    assert code in (0,1), captured.err
    data=json.loads(captured.out[captured.out.index("{"):])
    assert data["version"]=="2.1.0"
    assert data["runs"][0]["results"]
