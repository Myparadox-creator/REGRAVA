export type ReportFormat = "json" | "markdown";

function escapeMarkdown(value: string): string {
  return value.replace(/[\\`*_[\]{}()#+.!<>|~-]/g, "\\$&").replace(/\r?\n/g, "<br>");
}

function renderValue(value: unknown, depth: number): string[] {
  const indent = "  ".repeat(depth);
  if (value === null || value === undefined) return [indent + "- _None_"];
  if (Array.isArray(value)) {
    if (value.length === 0) return [indent + "- _No items_"];
    return value.flatMap((item, index) => {
      if (item !== null && typeof item === "object") {
        return [indent + "- **Item " + (index + 1) + "**", ...renderValue(item, depth + 1)];
      }
      return [indent + "- " + escapeMarkdown(String(item))];
    });
  }
  if (typeof value === "object") {
    const entries = Object.entries(value as Record<string, unknown>);
    if (entries.length === 0) return [indent + "- _No data_"];
    return entries.flatMap(([key, entry]) => {
      if (entry !== null && typeof entry === "object") {
        return [indent + "- **" + key + "**:", ...renderValue(entry, depth + 1)];
      }
      return [indent + "- **" + key + "**: " + escapeMarkdown(String(entry ?? ""))];
    });
  }
  return [indent + escapeMarkdown(String(value))];
}

export function buildMarkdownReport(title: string, data: unknown): string {
  return ["# " + title, "", "Generated: " + new Date().toISOString(), "", ...renderValue(data, 0), ""].join("\n");
}

export function buildJsonReport(data: unknown): string {
  return JSON.stringify(data, null, 2) + "\n";
}

export function downloadReport(filename: string, content: string, mimeType: string): void {
  const blob = new Blob([content], { type: mimeType });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

export function exportReport(format: ReportFormat, baseName: string, title: string, data: unknown): void {
  const stamp = new Date().toISOString().slice(0, 10);
  if (format === "json") {
    downloadReport(baseName + "-" + stamp + ".json", buildJsonReport(data), "application/json");
  } else {
    downloadReport(baseName + "-" + stamp + ".md", buildMarkdownReport(title, data), "text/markdown");
  }
}
