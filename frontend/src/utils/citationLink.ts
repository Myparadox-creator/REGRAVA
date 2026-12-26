export interface CitationSource { file: string; line?: number; end_line?: number; }
export function isLiveRepo(repo?: string | null): repo is string { return !!repo && /^[\w.-]+\/[\w.-]+$/.test(repo) && !repo.startsWith("demo-org/"); }
export function citationLabel(src: CitationSource): string { return src.file + (src.line ? ":" + src.line : "") + (src.end_line && src.end_line !== src.line ? "-" + src.end_line : ""); }
export function citationUrl(repo: string | null | undefined, src: CitationSource, ref?: string | null): string | null {
  if (!isLiveRepo(repo)) return null;
  const anchor = src.line ? "#L" + src.line + (src.end_line && src.end_line !== src.line ? "-L" + src.end_line : "") : "";
  return "https://github.com/" + repo + "/blob/" + (ref?.trim() ? ref.trim().split("/").map(encodeURIComponent).join("/") : "HEAD") + "/" + src.file.split("/").map(encodeURIComponent).join("/") + anchor;
}
