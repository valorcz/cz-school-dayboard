import type { SchoolEvent } from "./types";

export const WEEKDAYS_CS = [
  "Pondělí",
  "Úterý",
  "Středa",
  "Čtvrtek",
  "Pátek",
  "Sobota",
  "Neděle",
] as const;

export const WEEKDAYS_SHORT_CS = ["Po", "Út", "St", "Čt", "Pá", "So", "Ne"] as const;

export const MONTHS_NOM_CS = [
  "Leden",
  "Únor",
  "Březen",
  "Duben",
  "Květen",
  "Červen",
  "Červenec",
  "Srpen",
  "Září",
  "Říjen",
  "Listopad",
  "Prosinec",
] as const;

export const MONTHS_GEN_CS = [
  "ledna",
  "února",
  "března",
  "dubna",
  "května",
  "června",
  "července",
  "srpna",
  "září",
  "října",
  "listopadu",
  "prosince",
] as const;

export function toIsoDate(d: Date): string {
  return [
    d.getFullYear(),
    String(d.getMonth() + 1).padStart(2, "0"),
    String(d.getDate()).padStart(2, "0"),
  ].join("-");
}

export function parseIsoDateOnly(raw: string): Date {
  const datePart = raw.slice(0, 10);
  const [y, m, d] = datePart.split("-").map(Number);
  return new Date(y, m - 1, d);
}

export function addDaysIso(iso: string, days: number): string {
  const d = parseIsoDateOnly(iso);
  d.setDate(d.getDate() + days);
  return toIsoDate(d);
}

export function csWeekdayIndex(d: Date): number {
  return (d.getDay() + 6) % 7;
}

export function formatDayShort(iso: string): string {
  const d = parseIsoDateOnly(iso);
  return `${WEEKDAYS_SHORT_CS[csWeekdayIndex(d)]} ${d.getDate()}.${d.getMonth() + 1}.`;
}

export function formatLongDate(d: Date): string {
  return `${WEEKDAYS_CS[csWeekdayIndex(d)]} ${d.getDate()}. ${MONTHS_GEN_CS[d.getMonth()]} ${d.getFullYear()}`;
}

export function formatClock(d: Date): string {
  return [
    String(d.getHours()).padStart(2, "0"),
    String(d.getMinutes()).padStart(2, "0"),
    String(d.getSeconds()).padStart(2, "0"),
  ].join(":");
}

export function formatDateTimeCs(raw?: string | null): string {
  if (!raw) return "-";
  const d = parseIsoDateOnly(raw);
  const datePart = `${d.getDate()}.${d.getMonth() + 1}.${d.getFullYear()}`;
  if (!raw.includes("T")) return datePart;
  return `${datePart} ${raw.slice(11, 16)}`;
}

export function formatTimeOnly(raw?: string | null): string {
  if (!raw) return "-";
  if (raw.includes("T")) return raw.slice(11, 16);
  return raw.slice(0, 5);
}

export function czechGreeting(hour: number): string {
  if (hour >= 5 && hour < 9) return "Dobré ráno! Káva, aktovka a vyrážíme.";
  if (hour >= 9 && hour < 12) return "Krásné dopoledne! Tady je rychlý školní přehled.";
  if (hour >= 12 && hour < 17) return "Dobré odpoledne! Mrkněte, co nás ještě čeká.";
  if (hour >= 17 && hour < 22) return "Dobrý večer! Připravte si věci na zítřek v klidu.";
  return "Klidnou noc! Zítra bude všechno připravené.";
}

export type RelativeKind = "today" | "soon" | "upcoming" | "later" | "past";

export function relativeDateBadge(
  startRaw: string,
  todayIso: string,
  endRaw?: string | null,
): { text: string; kind: RelativeKind } {
  const startDay = parseIsoDateOnly(startRaw);
  const endDay = parseIsoDateOnly(endRaw || startRaw);
  const todayDay = parseIsoDateOnly(todayIso);
  const msPerDay = 86_400_000;

  if (endDay < todayDay) {
    const ago = Math.round((todayDay.getTime() - endDay.getTime()) / msPerDay);
    return { text: ago === 1 ? "Včera" : `Před ${ago} dny`, kind: "past" };
  }
  if (startDay <= todayDay && todayDay <= endDay) {
    return { text: "Dnes", kind: "today" };
  }
  const delta = Math.round((startDay.getTime() - todayDay.getTime()) / msPerDay);
  if (delta === 1) return { text: "Zítra", kind: "soon" };
  if (delta <= 7) {
    return { text: delta <= 4 ? `Za ${delta} dny` : `Za ${delta} dní`, kind: "soon" };
  }
  if (delta <= 14) return { text: `Za ${delta} dní`, kind: "upcoming" };
  return { text: `Za ${delta} dní`, kind: "later" };
}

export function effectiveEndDayIso(ev: { start: string; end?: string | null }): string {
  const startDay = ev.start.slice(0, 10);
  const rawEnd = ev.end || ev.start;
  let endDay = rawEnd.slice(0, 10);
  if (rawEnd.includes("T") && rawEnd.slice(11, 16) === "00:00" && endDay > startDay) {
    endDay = addDaysIso(endDay, -1);
  }
  return endDay >= startDay ? endDay : startDay;
}

export function eventTouchesDay(ev: { start: string; end?: string | null }, dayIso: string): boolean {
  const s = ev.start.slice(0, 10);
  const e = effectiveEndDayIso(ev);
  return s <= dayIso && dayIso <= e;
}

export function eventOverlapsPeriod(
  ev: SchoolEvent,
  dayIso: string,
  periodStart: string,
  periodEnd: string,
): boolean {
  if (!ev.start.includes("T") && !(ev.end || "").includes("T")) {
    return false;
  }
  if (!eventTouchesDay(ev, dayIso)) return false;
  const sDay = ev.start.slice(0, 10);
  const eDay = (ev.end || ev.start).slice(0, 10);
  const effStart = sDay === dayIso && ev.start.includes("T") ? formatTimeOnly(ev.start) : "00:00";
  const effEnd = eDay === dayIso && (ev.end || "").includes("T") ? formatTimeOnly(ev.end) : "23:59";
  return effStart < periodEnd && effEnd > periodStart;
}

export function eventTimeLabel(ev: SchoolEvent): string {
  if (!ev.start.includes("T") && !(ev.end || "").includes("T")) {
    return "Celý den";
  }
  return `${formatTimeOnly(ev.start)}–${formatTimeOnly(ev.end || ev.start)}`;
}

export function formatAmount(raw: string | number | null | undefined, currency = ""): string {
  if (raw === null || raw === undefined || raw === "") return "-";
  const num = Number(raw);
  if (Number.isNaN(num)) return `${raw} ${currency}`.trim();
  const formatted = new Intl.NumberFormat("cs-CZ", {
    maximumFractionDigits: Number.isInteger(num) ? 0 : 2,
  }).format(num);
  return currency ? `${formatted}\u00a0${currency}` : formatted;
}
