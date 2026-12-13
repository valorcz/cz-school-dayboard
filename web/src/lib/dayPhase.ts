import {
  WEEKDAYS_CS,
  addDaysIso,
  eventTouchesDay,
  formatTimeOnly,
  parseIsoDateOnly,
} from "./dates";
import type {
  DashboardData,
  ExamItem,
  FamilyEvent,
  HomeworkItem,
  Lesson,
  MessageSummary,
  SchoolEvent,
  WeatherDaily,
  WeatherHourSlot,
} from "./types";
import { derivePackingHints, type PackingHint } from "./weather";

export type DayPhase = "morning" | "afternoon" | "evening" | "night";
export type TabId = "now" | "timetable" | "tasks" | "messages" | "archive" | "school";
export type NowCardKey = "schedule" | "weather" | "tasks" | "inbox";

export interface PhaseMeta {
  id: DayPhase;
  label: string;
  shortLabel: string;
  focusHint: string;
}

export const PHASE_INFO: Record<DayPhase, PhaseMeta> = {
  morning: {
    id: "morning",
    label: "Ráno před školou",
    shortLabel: "Ráno",
    focusHint: "Co obléct, co sbalit a jak začíná dnešní den",
  },
  afternoon: {
    id: "afternoon",
    label: "Odpoledne po škole",
    shortLabel: "Odpoledne",
    focusHint: "Vyzvednutí, změny v rozvrhu, úkoly a nové zprávy",
  },
  evening: {
    id: "evening",
    label: "Večer · příprava na zítra",
    shortLabel: "Večer",
    focusHint: "Co připravit do aktovky a jaké bude zítra počasí",
  },
  night: {
    id: "night",
    label: "Noční klid · zítřek",
    shortLabel: "Noc",
    focusHint: "Klidný přehled na zítřejší ráno",
  },
};

export function getAutoDayPhase(hour: number): DayPhase {
  if (hour >= 5 && hour < 9) return "morning";
  if (hour >= 9 && hour < 17) return "afternoon";
  if (hour >= 17 && hour < 22) return "evening";
  return "night";
}

export type CombinedUpcomingEvent =
  | { kind: "school"; event: SchoolEvent }
  | { kind: "family"; event: FamilyEvent };

export interface DayBriefing {
  phase: DayPhase;
  cardOrder: NowCardKey[];
  focusDayIso: string | null;
  focusDayTitle: string;
  tomorrowIso: string;
  isFocusToday: boolean;
  isFocusTomorrow: boolean;
  focusLessons: Lesson[];
  activeFocusLessons: Lesson[];
  remainingLessonsToday: Lesson[];
  pickupTime: string | null;
  firstLessonTime: string | null;
  changedOrCancelled: Lesson[];
  todayEvents: SchoolEvent[];
  tomorrowEvents: SchoolEvent[];
  focusEvents: SchoolEvent[];
  todayFamilyEvents: FamilyEvent[];
  tomorrowFamilyEvents: FamilyEvent[];
  focusFamilyEvents: FamilyEvent[];
  weatherDateIso: string;
  focusWeather: WeatherDaily | null;
  focusHourly: WeatherHourSlot[];
  packingHints: PackingHint[];
  openHomework: HomeworkItem[];
  dueSoonHomework: HomeworkItem[];
  upcomingExams: ExamItem[];
  upcomingEvents: SchoolEvent[];
  upcomingFamilyEvents: FamilyEvent[];
  upcomingCombinedEvents: CombinedUpcomingEvent[];
  unreadMessages: MessageSummary[];
  highlightMessages: MessageSummary[];
  unpaidAmount: number;
  errorsEntries: [string, string][];
}

function formatDayHeadline(iso: string, todayIso: string, tomorrowIso: string): string {
  const dt = parseIsoDateOnly(iso);
  const wd = WEEKDAYS_CS[(dt.getDay() + 6) % 7];
  const datePart = `${wd} ${dt.getDate()}.${dt.getMonth() + 1}.`;
  if (iso === todayIso) return `Dnes · ${datePart}`;
  if (iso === tomorrowIso) return `Zítra · ${datePart}`;
  return `Nejbližší výuka · ${datePart}`;
}

export function buildDayBriefing(
  data: DashboardData,
  todayIso: string,
  now: Date,
  phase: DayPhase,
): DayBriefing {
  const tomorrowIso = addDaysIso(todayIso, 1);
  const lessonsByDay = new Map<string, Lesson[]>();
  const sourceLessons =
    data.timetable_history?.lessons && data.timetable_history.lessons.length > 0
      ? data.timetable_history.lessons
      : (data.timetable.lessons ?? []);
  for (const lesson of sourceLessons) {
    if (!lesson.start) continue;
    const key = lesson.start.slice(0, 10);
    const list = lessonsByDay.get(key) ?? [];
    list.push(lesson);
    lessonsByDay.set(key, list);
  }
  for (const [key, list] of lessonsByDay) {
    lessonsByDay.set(
      key,
      list.toSorted((a, b) => a.start.localeCompare(b.start)),
    );
  }

  const allScheduledDays = [...lessonsByDay.keys()].sort();
  const isPrepForTomorrow = phase === "evening" || phase === "night";

  let focusDayIso: string | null = null;
  if (isPrepForTomorrow) {
    const futureAfterToday = allScheduledDays.filter((d) => d > todayIso);
    focusDayIso =
      futureAfterToday[0] ??
      (lessonsByDay.has(todayIso) ? todayIso : null) ??
      allScheduledDays[allScheduledDays.length - 1] ??
      tomorrowIso;
  } else {
    const fromTodayOnward = allScheduledDays.filter((d) => d >= todayIso);
    focusDayIso =
      fromTodayOnward[0] ?? allScheduledDays[allScheduledDays.length - 1] ?? todayIso;
  }

  const focusLessons = focusDayIso ? (lessonsByDay.get(focusDayIso) ?? []) : [];
  const activeFocusLessons = focusLessons.filter((l) => !l.is_cancelled);
  const changedOrCancelled = focusLessons.filter((l) => l.is_cancelled || l.is_changed);

  const nowTimeHhMm = `${String(now.getHours()).padStart(2, "0")}:${String(now.getMinutes()).padStart(2, "0")}`;
  const todayLessons = lessonsByDay.get(todayIso) ?? [];
  const remainingLessonsToday = todayLessons.filter(
    (l) => !l.is_cancelled && formatTimeOnly(l.end) > nowTimeHhMm,
  );

  const firstLessonTime =
    activeFocusLessons.length > 0 ? formatTimeOnly(activeFocusLessons[0].start) : null;
  const pickupTime =
    activeFocusLessons.length > 0
      ? formatTimeOnly(activeFocusLessons[activeFocusLessons.length - 1].end)
      : null;

  const todayEvents = (data.events ?? [])
    .filter((ev) => eventTouchesDay(ev, todayIso))
    .toSorted((a, b) => a.start.localeCompare(b.start) || a.id.localeCompare(b.id));

  const tomorrowEvents = (data.events ?? [])
    .filter((ev) => eventTouchesDay(ev, tomorrowIso))
    .toSorted((a, b) => a.start.localeCompare(b.start) || a.id.localeCompare(b.id));

  const focusEvents = focusDayIso
    ? (data.events ?? [])
        .filter((ev) => eventTouchesDay(ev, focusDayIso))
        .toSorted((a, b) => a.start.localeCompare(b.start) || a.id.localeCompare(b.id))
    : [];

  const familyEvents = data.family_calendar?.events ?? [];
  const todayFamilyEvents = familyEvents
    .filter((ev) => eventTouchesDay(ev, todayIso))
    .toSorted((a, b) => a.start.localeCompare(b.start) || a.id.localeCompare(b.id));
  const tomorrowFamilyEvents = familyEvents
    .filter((ev) => eventTouchesDay(ev, tomorrowIso))
    .toSorted((a, b) => a.start.localeCompare(b.start) || a.id.localeCompare(b.id));
  const focusFamilyEvents = focusDayIso
    ? familyEvents
        .filter((ev) => eventTouchesDay(ev, focusDayIso))
        .toSorted((a, b) => a.start.localeCompare(b.start) || a.id.localeCompare(b.id))
    : [];

  const om = data.weather?.open_meteo;
  const dailyList = om?.daily ?? [];
  const hourlyMap = om?.hourly_by_date ?? {};
  const preferredWeatherIso = isPrepForTomorrow
    ? focusDayIso && dailyList.some((d) => d.date === focusDayIso)
      ? focusDayIso
      : tomorrowIso
    : todayIso;
  const focusWeather =
    dailyList.find((d) => d.date === preferredWeatherIso) ??
    dailyList.find((d) => d.date >= todayIso) ??
    dailyList[0] ??
    null;
  const weatherDateIso = focusWeather?.date ?? preferredWeatherIso;
  const focusHourly = hourlyMap[weatherDateIso] ?? [];
  const packingHints = derivePackingHints(focusWeather);

  const openHomework = (data.homework ?? [])
    .filter((hw) => !hw.done)
    .toSorted((a, b) => (a.due ?? "9999").localeCompare(b.due ?? "9999"));
  const soonCutoffIso = addDaysIso(todayIso, 3);
  const dueSoonHomework = openHomework.filter((hw) => {
    if (!hw.due) return false;
    const dueIso = hw.due.slice(0, 10);
    return dueIso >= todayIso && dueIso <= soonCutoffIso;
  });

  const upcomingExams = (data.exams ?? [])
    .filter((ex) => !ex.start || ex.start.slice(0, 10) >= todayIso)
    .toSorted((a, b) => (a.start ?? "9999").localeCompare(b.start ?? "9999"));

  const upcomingEvents = (data.events ?? [])
    .filter((ev) => (ev.end || ev.start).slice(0, 10) >= todayIso)
    .toSorted((a, b) => a.start.localeCompare(b.start) || a.id.localeCompare(b.id));

  const upcomingFamilyEvents = familyEvents
    .filter((ev) => (ev.end || ev.start).slice(0, 10) >= todayIso)
    .toSorted((a, b) => a.start.localeCompare(b.start) || a.id.localeCompare(b.id));

  const upcomingCombinedEvents: CombinedUpcomingEvent[] = [
    ...upcomingEvents.map((event) => ({ kind: "school" as const, event })),
    ...upcomingFamilyEvents.map((event) => ({ kind: "family" as const, event })),
  ].toSorted(
    (a, b) => a.event.start.localeCompare(b.event.start) || a.event.id.localeCompare(b.event.id),
  );

  const inbox = data.inbox ?? [];
  const unreadMessages = inbox.filter((m) => m.unread);
  const highlightMessages = (unreadMessages.length > 0 ? unreadMessages : inbox).slice(0, 3);

  const unpaidAmount = Number(data.payments?.remaining ?? 0);
  const errorsEntries = Object.entries(data.errors ?? {}).sort(([a], [b]) =>
    a.localeCompare(b),
  );

  const cardOrder: NowCardKey[] =
    phase === "morning"
      ? ["weather", "schedule", "tasks", "inbox"]
      : phase === "afternoon"
        ? ["schedule", "inbox", "weather", "tasks"]
        : ["schedule", "tasks", "weather", "inbox"];

  return {
    phase,
    cardOrder,
    focusDayIso,
    focusDayTitle: focusDayIso
      ? formatDayHeadline(focusDayIso, todayIso, tomorrowIso)
      : "Žádné hodiny",
    tomorrowIso,
    isFocusToday: focusDayIso === todayIso,
    isFocusTomorrow: focusDayIso === tomorrowIso,
    focusLessons,
    activeFocusLessons,
    remainingLessonsToday,
    pickupTime,
    firstLessonTime,
    changedOrCancelled,
    todayEvents,
    tomorrowEvents,
    focusEvents,
    todayFamilyEvents,
    tomorrowFamilyEvents,
    focusFamilyEvents,
    weatherDateIso,
    focusWeather,
    focusHourly,
    packingHints,
    openHomework,
    dueSoonHomework,
    upcomingExams,
    upcomingEvents,
    upcomingFamilyEvents,
    upcomingCombinedEvents,
    unreadMessages,
    highlightMessages,
    unpaidAmount: Number.isFinite(unpaidAmount) ? unpaidAmount : 0,
    errorsEntries,
  };
}
