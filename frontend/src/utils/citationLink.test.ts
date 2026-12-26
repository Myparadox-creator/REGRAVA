import { describe, expect, it } from "vitest";
import { citationLabel, citationUrl, isLiveRepo } from "./citationLink";
describe("citationLink", () => {
  it("builds exact and range URLs", () => {
    expect(citationUrl("owner/repo", { file: "src/a b.ts", line: 10 })).toBe("https://github.com/owner/repo/blob/HEAD/src/a%20b.ts#L10");
    expect(citationUrl("owner/repo", { file: "src/a.ts", line: 10, end_line: 12 })).toContain("#L10-L12");
    expect(citationUrl("owner/repo", { file: "src/a.ts", line: 10 }, "abc123")).toBe("https://github.com/owner/repo/blob/abc123/src/a.ts#L10");
  });
  it("null for demo", () => { expect(isLiveRepo("demo-org/x")).toBe(false); expect(citationUrl("demo-org/x", { file: "a.ts", line: 1 })).toBeNull(); });
  it("labels", () => { expect(citationLabel({ file: "a.ts", line: 3, end_line: 5 })).toBe("a.ts:3-5"); });
});
