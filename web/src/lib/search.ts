import { addDaysIso, csWeekdayIndex, parseIsoDateOnly, toIsoDate } from "./dates";

export function normalizeCs(text: string): string {
  return text
    .toLowerCase()
    .normalize("NFKD")
    .replace(/[\u0300-\u036f]/g, "");
}

export function matchesQuery(query: string, fields: Array<string | null | undefined>): boolean {
  const tokens = normalizeCs(query).trim().split(/\s+/).filter(Boolean);
  if (tokens.length === 0) return true;
  const hay = normalizeCs(fields.filter((f): f is string => typeof f === "string" && f.length > 0).join(" "));
  return tokens.every((tok) => hay.includes(tok));
}

export function extractSnippet(text: string, query: string, maxLen = 180): string {
  const clean = text.replace(/\s+/g, " ").trim();
  if (!clean) return "";
  if (clean.length <= maxLen) return clean;

  const tokens = normalizeCs(query).trim().split(/\s+/).filter(Boolean);
  if (tokens.length === 0) {
    return `${clean.slice(0, maxLen - 1).trimEnd()}…`;
  }

  // Find earliest matching token position in normalized string.
  // Because NFKD stripping may shift character indices slightly for combined chars,
  // search progressively on original text chunks or map normalized index conservatively.
  const normClean = normalizeCs(clean);
  let matchIdx = -1;
  for (const tok of tokens) {
    const idx = normClean.indexOf(tok);
    if (idx !== -1 && (matchIdx === -1 || idx < matchIdx)) {
      matchIdx = idx;
    }
  }

  if (matchIdx <= 0) {
    return `${clean.slice(0, maxLen - 1).trimEnd()}…`;
  }

  // Approximate character offset in clean using ratio (usually 1:1 for Czech NFC)
  const approxIdx = Math.min(
    clean.length - 1,
    Math.round((matchIdx / Math.max(1, normClean.length)) * clean.length),
  );
  const start = Math.max(0, approxIdx - Math.floor(maxLen * 0.35));
  const end = Math.min(clean.length, start + maxLen);
  const prefix = start > 0 ? "…" : "";
  const suffix = end < clean.length ? "…" : "";
  return `${prefix}${clean.slice(start, end).trim()}${suffix}`;
}

export function mondayOfIso(isoDate: string): string {
  const anchor = parseIsoDateOnly(isoDate);
  return addDaysIso(toIsoDate(anchor), -csWeekdayIndex(anchor));
}
