import {
  addDaysIso,
  csWeekdayIndex,
  effectiveEndDayIso,
  formatDayShort,
  formatTimeOnly,
  parseIsoDateOnly,
  toIsoDate,
} from "./dates";
import { mondayOfIso } from "./search";
import type { FamilyEvent, Lesson, SchoolEvent } from "./types";

export type CalendarViewMode = "week" | "cards" | "month";

export type UnifiedCalendarEvent =
  | { kind: "school"; event: SchoolEvent }
  | { kind: "family"; event: FamilyEvent };

export type CalendarInspectItem =
  | { kind: "lesson"; lesson: Lesson; periodNum?: string }
  | { kind: "school-event"; event: SchoolEvent }
  | { kind: "family-event"; event: FamilyEvent };

export interface BannerBar {
  id: string;
  item: UnifiedCalendarEvent;
  startCol: number;
  spanCols: number;
  row: number;
  continuesBefore: boolean;
  continuesAfter: boolean;
  timeHint: string;
}

export interface PositionedBlock {
  id: string;
  item: CalendarInspectItem;
  startMin: number;
  endMin: number;
  visualEndMin: number;
  lane: number;
  laneCount: number;
}

export interface DayCardEvent {
  item: UnifiedCalendarEvent;
  startMin: number;
  endMin: number;
  timeLabel: string;
  overlapMinutes: number;
  gapMinutes: number | null;
}

export interface DayCardModel {
  dayIso: string;
  bannerEvents: UnifiedCalendarEvent[];
  lessons: Array<{ lesson: Lesson; periodNum?: string }>;
  schoolStartMin: number | null;
  schoolEndMin: number | null;
  pickupTime: string | null;
  beforeSchoolEvents: DayCardEvent[];
  duringSchoolEvents: DayCardEvent[];
  afterSchoolEvents: DayCardEvent[];
}

export interface MonthWeekRow {
  days: string[];
  bannerBars: BannerBar[];
}

/** Parse "HH:MM" or ISO datetime "YYYY-MM-DDTHH:MM..." into minutes from midnight (0..1440). */
export function timeToMinutes(raw: string): number {
  if (!raw) return 0;
  const hhmm = raw.includes("T") ? raw.slice(11, 16) : raw.slice(0, 5);
  const [hStr, mStr] = hhmm.split(":");
  const h = Number(hStr);
  const m = Number(mStr);
  if (!Number.isFinite(h) || !Number.isFinite(m)) return 0;
  return Math.max(0, Math.min(24 * 60, h * 60 + m));
}

/** Format minutes from midnight (0..1440) as "HH:MM". */
export function minutesToHhmm(mins: number): string {
  const clamped = Math.max(0, Math.min(24 * 60, Math.round(mins)));
  const h = Math.floor(clamped / 60);
  const m = clamped % 60;
  return `${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}`;
}

export function isAllDayEvent(ev: SchoolEvent | FamilyEvent): boolean {
  if ("all_day" in ev && ev.all_day === true) return true;
  return !ev.start.includes("T") && !(ev.end || "").includes("T");
}

export function isMultiDayEvent(ev: SchoolEvent | FamilyEvent): boolean {
  return ev.start.slice(0, 10) !== effectiveEndDayIso(ev);
}

/** All-day and multi-day events render as horizontal spanning bars in the top banner. */
export function isBannerEvent(ev: SchoolEvent | FamilyEvent): boolean {
  return isAllDayEvent(ev) || isMultiDayEvent(ev);
}

export function eventTouchesRange(
  ev: SchoolEvent | FamilyEvent,
  startIso: string,
  endIso: string,
): boolean {
  const s = ev.start.slice(0, 10);
  const e = effectiveEndDayIso(ev);
  return s <= endIso && e >= startIso;
}

export function formatEventSpanLabel(ev: SchoolEvent | FamilyEvent): string {
  const allDay = isAllDayEvent(ev);
  const startDay = ev.start.slice(0, 10);
  const endDay = effectiveEndDayIso(ev);
  if (startDay === endDay) {
    if (allDay) return "Celý den";
    const sTime = formatTimeOnly(ev.start);
    const eTime = formatTimeOnly(ev.end || ev.start);
    return sTime === eTime ? sTime : `${sTime}–${eTime}`;
  }
  const startPart =
    !allDay && ev.start.includes("T")
      ? `${formatDayShort(startDay)} ${formatTimeOnly(ev.start)}`
      : formatDayShort(startDay);
  const rawEnd = ev.end || ev.start;
  const hasTimedEnd =
    !allDay && rawEnd.includes("T") && rawEnd.slice(11, 16) !== "00:00";
  const endPart = hasTimedEnd
    ? `${formatDayShort(endDay)} ${formatTimeOnly(rawEnd)}`
    : formatDayShort(endDay);
  return `${startPart} – ${endPart}`;
}

/** Pack all-day and multi-day banner events into horizontal grid rows for a list of consecutive days. */
export function packBannerBars(events: UnifiedCalendarEvent[], days: string[]): BannerBar[] {
  if (days.length === 0) return [];
  const firstDay = days[0];
  const lastDay = days[days.length - 1];

  interface RawBar {
    id: string;
    item: UnifiedCalendarEvent;
    startCol: number;
    endCol: number;
    continuesBefore: boolean;
    continuesAfter: boolean;
    timeHint: string;
  }

  const candidates: RawBar[] = [];
  for (const item of events) {
    const ev = item.event;
    if (!isBannerEvent(ev)) continue;
    if (!eventTouchesRange(ev, firstDay, lastDay)) continue;

    const sDay = ev.start.slice(0, 10);
    const eDay = effectiveEndDayIso(ev);

    const continuesBefore = sDay < firstDay;
    const continuesAfter = eDay > lastDay;

    let startCol = 1;
    if (!continuesBefore) {
      const idx = days.indexOf(sDay);
      startCol = idx >= 0 ? idx + 1 : 1;
    }

    let endCol = days.length;
    if (!continuesAfter) {
      const idx = days.indexOf(eDay);
      endCol = idx >= 0 ? idx + 1 : days.length;
    }
    if (endCol < startCol) endCol = startCol;

    let timeHint = "";
    if (!isAllDayEvent(ev) && ev.start.includes("T")) {
      timeHint = continuesBefore ? `→ ${formatTimeOnly(ev.end || ev.start)}` : formatTimeOnly(ev.start);
    }

    candidates.push({
      id: `${item.kind}-${ev.id}`,
      item,
      startCol,
      endCol,
      continuesBefore,
      continuesAfter,
      timeHint,
    });
  }

  candidates.sort((a, b) => {
    if (a.startCol !== b.startCol) return a.startCol - b.startCol;
    const spanA = a.endCol - a.startCol;
    const spanB = b.endCol - b.startCol;
    if (spanB !== spanA) return spanB - spanA;
    if (a.item.kind !== b.item.kind) return a.item.kind === "school" ? -1 : 1;
    return a.item.event.title.localeCompare(b.item.event.title, "cs");
  });

  const rowEndCols: number[] = [];
  const packed: BannerBar[] = [];

  for (const bar of candidates) {
    let rowIdx = rowEndCols.findIndex((lastCol) => lastCol < bar.startCol);
    if (rowIdx === -1) {
      rowIdx = rowEndCols.length;
      rowEndCols.push(bar.endCol);
    } else {
      rowEndCols[rowIdx] = bar.endCol;
    }
    packed.push({
      id: bar.id,
      item: bar.item,
      startCol: bar.startCol,
      spanCols: bar.endCol - bar.startCol + 1,
      row: rowIdx + 1,
      continuesBefore: bar.continuesBefore,
      continuesAfter: bar.continuesAfter,
      timeHint: bar.timeHint,
    });
  }

  return packed;
}

function itemPriority(item: CalendarInspectItem): number {
  if (item.kind === "lesson") return 0;
  if (item.kind === "school-event") return 1;
  return 2;
}

function itemTitle(item: CalendarInspectItem): string {
  return item.kind === "lesson" ? item.lesson.subject : item.event.title;
}

/** Position lessons and single-day timed events into proportional vertical blocks with overlap lanes. */
export function layoutDayBlocks(
  dayIso: string,
  lessons: Lesson[],
  timedEvents: UnifiedCalendarEvent[],
  periodNumByStart: Map<string, string>,
): PositionedBlock[] {
  interface RawBlock {
    id: string;
    item: CalendarInspectItem;
    startMin: number;
    endMin: number;
    visualEndMin: number;
    collisionEndMin: number;
  }

  const raw: RawBlock[] = [];

  lessons.forEach((lesson, idx) => {
    if (!lesson.start || lesson.start.slice(0, 10) !== dayIso) return;
    const startMin = timeToMinutes(lesson.start);
    const endMin = Math.max(startMin + 15, timeToMinutes(lesson.end || lesson.start));
    const startHhmm = formatTimeOnly(lesson.start);
    raw.push({
      id: `lesson-${dayIso}-${startHhmm}-${lesson.code || lesson.subject}-${idx}`,
      item: { kind: "lesson", lesson, periodNum: periodNumByStart.get(startHhmm) },
      startMin,
      endMin,
      visualEndMin: Math.max(endMin, startMin + 24),
      collisionEndMin: Math.max(endMin, startMin + 15),
    });
  });

  for (const evItem of timedEvents) {
    const ev = evItem.event;
    if (isBannerEvent(ev)) continue;
    if (ev.start.slice(0, 10) !== dayIso) continue;
    const startMin = timeToMinutes(ev.start);
    const rawEnd = ev.end ? timeToMinutes(ev.end) : startMin + 30;
    const endMin = rawEnd > startMin ? rawEnd : startMin + 30;
    raw.push({
      id: `${evItem.kind}-${ev.id}`,
      item:
        evItem.kind === "school"
          ? { kind: "school-event", event: evItem.event }
          : { kind: "family-event", event: evItem.event },
      startMin,
      endMin,
      visualEndMin: Math.max(endMin, startMin + 24),
      collisionEndMin: Math.max(endMin, startMin + 15),
    });
  }

  if (raw.length === 0) return [];

  raw.sort((a, b) => {
    if (a.startMin !== b.startMin) return a.startMin - b.startMin;
    const prioDiff = itemPriority(a.item) - itemPriority(b.item);
    if (prioDiff !== 0) return prioDiff;
    if (b.endMin !== a.endMin) return b.endMin - a.endMin;
    return itemTitle(a.item).localeCompare(itemTitle(b.item), "cs");
  });

  // Partition into connected overlap clusters.
  const clusters: RawBlock[][] = [];
  let currentCluster: RawBlock[] = [];
  let clusterMaxEnd = -1;

  for (const blk of raw) {
    if (currentCluster.length === 0 || blk.startMin < clusterMaxEnd) {
      currentCluster.push(blk);
      clusterMaxEnd = Math.max(clusterMaxEnd, blk.collisionEndMin);
    } else {
      clusters.push(currentCluster);
      currentCluster = [blk];
      clusterMaxEnd = blk.collisionEndMin;
    }
  }
  if (currentCluster.length > 0) {
    clusters.push(currentCluster);
  }

  const result: PositionedBlock[] = [];
  for (const cluster of clusters) {
    const laneEnds: number[] = [];
    const placed: Array<{ blk: RawBlock; lane: number }> = [];

    for (const blk of cluster) {
      let lane = laneEnds.findIndex((end) => end <= blk.startMin);
      if (lane === -1) {
        lane = laneEnds.length;
        laneEnds.push(blk.collisionEndMin);
      } else {
        laneEnds[lane] = blk.collisionEndMin;
      }
      placed.push({ blk, lane });
    }

    const laneCount = Math.max(1, laneEnds.length);
    for (const { blk, lane } of placed) {
      result.push({
        id: blk.id,
        item: blk.item,
        startMin: blk.startMin,
        endMin: blk.endMin,
        visualEndMin: blk.visualEndMin,
        lane,
        laneCount,
      });
    }
  }

  return result;
}

/** Compute dynamic whole-hour week bounds covering all lessons and single-day timed events. */
export function computeWeekTimeBounds(
  lessons: Lesson[],
  timedEvents: UnifiedCalendarEvent[],
): { startMin: number; endMin: number; hours: number[] } {
  let minStart = Number.POSITIVE_INFINITY;
  let maxEnd = Number.NEGATIVE_INFINITY;

  for (const l of lessons) {
    if (!l.start) continue;
    const s = timeToMinutes(l.start);
    const e = Math.max(s + 15, timeToMinutes(l.end || l.start));
    minStart = Math.min(minStart, s);
    maxEnd = Math.max(maxEnd, e);
  }

  for (const item of timedEvents) {
    const ev = item.event;
    if (isBannerEvent(ev)) continue;
    if (!ev.start.includes("T")) continue;
    const s = timeToMinutes(ev.start);
    const rawEnd = ev.end && ev.end.includes("T") ? timeToMinutes(ev.end) : s + 30;
    const e = rawEnd > s ? rawEnd : s + 30;
    minStart = Math.min(minStart, s);
    maxEnd = Math.max(maxEnd, e);
  }

  if (!Number.isFinite(minStart) || !Number.isFinite(maxEnd)) {
    return {
      startMin: 8 * 60,
      endMin: 18 * 60,
      hours: [8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18],
    };
  }

  const startHour = Math.max(0, Math.min(8, Math.floor(minStart / 60)));
  const endHour = Math.min(24, Math.max(15, Math.ceil(maxEnd / 60)));
  const hours: number[] = [];
  for (let h = startHour; h <= endHour; h += 1) {
    hours.push(h);
  }

  return {
    startMin: startHour * 60,
    endMin: endHour * 60,
    hours,
  };
}

function annotateDayCardBucket(
  rawList: Array<{ item: UnifiedCalendarEvent; startMin: number; endMin: number }>,
): DayCardEvent[] {
  const sorted = [...rawList].sort((a, b) => {
    if (a.startMin !== b.startMin) return a.startMin - b.startMin;
    if (a.endMin !== b.endMin) return a.endMin - b.endMin;
    return a.item.event.title.localeCompare(b.item.event.title, "cs");
  });

  const out: DayCardEvent[] = [];
  let prevMaxEnd: number | null = null;

  for (const entry of sorted) {
    let overlapMinutes = 0;
    let gapMinutes: number | null = null;
    if (prevMaxEnd !== null) {
      if (entry.startMin < prevMaxEnd) {
        overlapMinutes = Math.min(entry.endMin, prevMaxEnd) - entry.startMin;
      } else {
        const gap = entry.startMin - prevMaxEnd;
        if (gap >= 5 && gap <= 120) {
          gapMinutes = gap;
        }
      }
    }
    prevMaxEnd = prevMaxEnd === null ? entry.endMin : Math.max(prevMaxEnd, entry.endMin);

    const sLabel = minutesToHhmm(entry.startMin);
    const eLabel = minutesToHhmm(entry.endMin);
    out.push({
      item: entry.item,
      startMin: entry.startMin,
      endMin: entry.endMin,
      timeLabel: sLabel === eLabel ? sLabel : `${sLabel}–${eLabel}`,
      overlapMinutes,
      gapMinutes,
    });
  }

  return out;
}

/** Build the School + After-School card model for a single day. */
export function buildDayCardModel(
  dayIso: string,
  lessons: Lesson[],
  events: UnifiedCalendarEvent[],
  periodNumByStart: Map<string, string>,
): DayCardModel {
  const dayLessons = lessons
    .filter((l) => l.start && l.start.slice(0, 10) === dayIso)
    .toSorted((a, b) => a.start.localeCompare(b.start))
    .map((lesson) => ({
      lesson,
      periodNum: periodNumByStart.get(formatTimeOnly(lesson.start)),
    }));

  const activeLessons = dayLessons.filter(({ lesson }) => !lesson.is_cancelled);
  const schoolStartMin =
    activeLessons.length > 0 ? timeToMinutes(activeLessons[0].lesson.start) : null;
  const schoolEndMin =
    activeLessons.length > 0
      ? timeToMinutes(
          activeLessons[activeLessons.length - 1].lesson.end ||
            activeLessons[activeLessons.length - 1].lesson.start,
        )
      : null;
  const pickupTime = schoolEndMin !== null ? minutesToHhmm(schoolEndMin) : null;

  const bannerEvents: UnifiedCalendarEvent[] = [];
  const beforeRaw: Array<{ item: UnifiedCalendarEvent; startMin: number; endMin: number }> = [];
  const duringRaw: Array<{ item: UnifiedCalendarEvent; startMin: number; endMin: number }> = [];
  const afterRaw: Array<{ item: UnifiedCalendarEvent; startMin: number; endMin: number }> = [];

  for (const item of events) {
    const ev = item.event;
    if (!eventTouchesRange(ev, dayIso, dayIso)) continue;
    if (isBannerEvent(ev)) {
      bannerEvents.push(item);
      continue;
    }
    if (ev.start.slice(0, 10) !== dayIso) continue;
    const startMin = timeToMinutes(ev.start);
    const rawEnd = ev.end ? timeToMinutes(ev.end) : startMin + 30;
    const endMin = rawEnd > startMin ? rawEnd : startMin + 30;
    const entry = { item, startMin, endMin };

    if (schoolStartMin !== null && schoolEndMin !== null) {
      if (endMin <= schoolStartMin) {
        beforeRaw.push(entry);
      } else if (startMin < schoolEndMin) {
        duringRaw.push(entry);
      } else {
        afterRaw.push(entry);
      }
    } else {
      afterRaw.push(entry);
    }
  }

  return {
    dayIso,
    bannerEvents,
    lessons: dayLessons,
    schoolStartMin,
    schoolEndMin,
    pickupTime,
    beforeSchoolEvents: annotateDayCardBucket(beforeRaw),
    duringSchoolEvents: annotateDayCardBucket(duringRaw),
    afterSchoolEvents: annotateDayCardBucket(afterRaw),
  };
}

/** Build Monday-aligned week rows with packed horizontal banner bars for a calendar month. */
export function buildMonthGrid(
  year: number,
  monthIndex: number,
  events: UnifiedCalendarEvent[],
): { weeks: MonthWeekRow[]; firstDayIso: string; lastDayIso: string } {
  const firstOfMonth = new Date(year, monthIndex, 1);
  const lastOfMonth = new Date(year, monthIndex + 1, 0);
  const firstDayIso = toIsoDate(firstOfMonth);
  const lastDayIso = toIsoDate(lastOfMonth);

  const gridStartIso = addDaysIso(firstDayIso, -csWeekdayIndex(firstOfMonth));
  const endOffset = 6 - csWeekdayIndex(lastOfMonth);
  const gridEndIso = addDaysIso(lastDayIso, endOffset);

  const weeks: MonthWeekRow[] = [];
  let cursor = gridStartIso;
  while (cursor <= gridEndIso) {
    const days = Array.from({ length: 7 }, (_, i) => addDaysIso(cursor, i));
    const bannerBars = packBannerBars(events, days);
    weeks.push({ days, bannerBars });
    cursor = addDaysIso(cursor, 7);
  }

  return { weeks, firstDayIso, lastDayIso };
}

/** Collect all week Mondays that contain lessons, school events, or family events, plus anchors. */
export function collectWeekMondays(
  lessons: Lesson[],
  schoolEvents: SchoolEvent[],
  familyEvents: FamilyEvent[],
  anchorMondays: string[],
): string[] {
  const mondays = new Set<string>(anchorMondays.filter(Boolean));

  for (const l of lessons) {
    if (l.start) mondays.add(mondayOfIso(l.start.slice(0, 10)));
  }

  const addEventMondays = (ev: SchoolEvent | FamilyEvent) => {
    if (!ev.start) return;
    const startMon = mondayOfIso(ev.start.slice(0, 10));
    const endMon = mondayOfIso(effectiveEndDayIso(ev));
    let cur = startMon;
    let guard = 0;
    while (cur <= endMon && guard < 104) {
      mondays.add(cur);
      cur = addDaysIso(cur, 7);
      guard += 1;
    }
  };

  for (const ev of schoolEvents) addEventMondays(ev);
  for (const ev of familyEvents) addEventMondays(ev);

  return [...mondays].sort((a, b) => b.localeCompare(a));
}

export function buildPeriodLookup(
  periods: Array<{ number: number; start: string }>,
): Map<string, string> {
  const map = new Map<string, string>();
  for (const p of periods) {
    const start = formatTimeOnly(p.start);
    if (start !== "-") map.set(start, String(p.number));
  }
  return map;
}

export function dayDateLabel(dayIso: string): string {
  const d = parseIsoDateOnly(dayIso);
  return `${d.getDate()}.${d.getMonth() + 1}.`;
}
