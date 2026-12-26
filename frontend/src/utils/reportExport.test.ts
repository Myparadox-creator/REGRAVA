import { describe, expect, it } from "vitest";
import { buildJsonReport, buildMarkdownReport } from "./reportExport";

describe("reportExport", () => {
  it("builds pretty JSON", () => {
    expect(JSON.parse(buildJsonReport({ findings: [{ id: 1 }] }))).toEqual({ findings: [{ id: 1 }] });
  });
  it("builds markdown with nested findings and escapes pipes", () => {
    const md = buildMarkdownReport("Findings Report", { findings: [{ title: "a|b", severity: "high" }] });
    expect(md).toContain("# Findings Report");
    expect(md).toContain("a\\\\|b");
    expect(md).toContain("**severity**: high");
  });
  it("renders empty states", () => {
    expect(buildMarkdownReport("Empty", { findings: [] })).toContain("_No items_");
  });
});
