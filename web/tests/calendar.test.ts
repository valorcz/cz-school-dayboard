import { describe, expect, test } from "bun:test";
import {
  buildDayCardModel,
  buildMonthGrid,
  buildPeriodLookup,
  collectWeekMondays,
  computeWeekTimeBounds,
  layoutDayBlocks,
  packBannerBars,
  type UnifiedCalendarEvent,
} from "../src/lib/calendar";
import { effectiveEndDayIso, eventTouchesDay } from "../src/lib/dates";
import type { FamilyEvent, Lesson, SchoolEvent } from "../src/lib/types";

function makeSchoolEvent(overrides: Partial<SchoolEvent> & { id: string; title: string; start: string }): SchoolEvent {
  return {
    end: overrides.start,
    ...overrides,
  };
}

function makeFamilyEvent(overrides: Partial<FamilyEvent> & { id: string; title: string; start: string }): FamilyEvent {
  return {
    end: overrides.start,
    source: "family",
    ...overrides,
  };
}

describe("dates: effectiveEndDayIso & eventTouchesDay", () => {
  test("treats midnight 00:00 on a later day as exclusive end", () => {
    const ev = makeFamilyEvent({
      id: "f1",
      title: "Podzimní prázdniny",
      start: "2026-10-28T18:30:00+01:00",
      end: "2026-11-02T00:00:00+01:00",
      all_day: false,
    });
    expect(effectiveEndDayIso(ev)).toBe("2026-11-01");
    expect(eventTouchesDay(ev, "2026-11-01")).toBe(true);
    expect(eventTouchesDay(ev, "2026-11-02")).toBe(false);
  });

  test("preserves inclusive YYYY-MM-DD end dates and single-day events", () => {
    const multi = makeSchoolEvent({
      id: "s1",
      title: "Prázdniny",
      start: "2026-10-29",
      end: "2026-10-30",
    });
    expect(effectiveEndDayIso(multi)).toBe("2026-10-30");
    expect(eventTouchesDay(multi, "2026-10-29")).toBe(true);
    expect(eventTouchesDay(multi, "2026-10-30")).toBe(true);
    expect(eventTouchesDay(multi, "2026-10-31")).toBe(false);

    const sameDayMidnight = makeFamilyEvent({
      id: "f2",
      title: "Půlnoc",
      start: "2026-12-07T00:00:00+01:00",
      end: "2026-12-07T00:00:00+01:00",
    });
    expect(effectiveEndDayIso(sameDayMidnight)).toBe("2026-12-07");
  });
});

describe("calendar: packBannerBars", () => {
  const week = ["2026-12-07", "2026-12-08", "2026-12-09", "2026-12-10", "2026-12-11"];

  test("clamps multi-day events across week boundaries and packs rows without overlap", () => {
    const events: UnifiedCalendarEvent[] = [
      {
        kind: "school",
        event: makeSchoolEvent({
          id: "s-span",
          title: "Škola v přírodě",
          start: "2026-12-05",
          end: "2026-12-09",
        }),
      },
      {
        kind: "family",
        event: makeFamilyEvent({
          id: "f-mid",
          title: "Návštěva",
          start: "2026-12-10",
          end: "2026-12-13",
          all_day: true,
        }),
      },
      {
        kind: "family",
        event: makeFamilyEvent({
          id: "f-wed",
          title: "Středa celý den",
          start: "2026-12-09",
          end: "2026-12-09",
          all_day: true,
        }),
      },
      {
        kind: "family",
        event: makeFamilyEvent({
          id: "f-timed",
          title: "Kroužek (nemá být v banneru)",
          start: "2026-12-07T16:00:00+01:00",
          end: "2026-12-07T17:00:00+01:00",
          all_day: false,
        }),
      },
    ];

    const bars = packBannerBars(events, week);
    expect(bars.length).toBe(3);

    const schoolBar = bars.find((b) => b.item.event.id === "s-span")!;
    expect(schoolBar.startCol).toBe(1);
    expect(schoolBar.spanCols).toBe(3); // Mon-Wed
    expect(schoolBar.continuesBefore).toBe(true);
    expect(schoolBar.continuesAfter).toBe(false);
    expect(schoolBar.row).toBe(1);

    // Thu-Fri fits on row 1 right after Mon-Wed
    const thuBar = bars.find((b) => b.item.event.id === "f-mid")!;
    expect(thuBar.startCol).toBe(4);
    expect(thuBar.spanCols).toBe(2);
    expect(thuBar.continuesBefore).toBe(false);
    expect(thuBar.continuesAfter).toBe(true);
    expect(thuBar.row).toBe(1);

    // Wed all-day overlaps Mon-Wed so goes to row 2
    const wedBar = bars.find((b) => b.item.event.id === "f-wed")!;
    expect(wedBar.startCol).toBe(3);
    expect(wedBar.spanCols).toBe(1);
    expect(wedBar.row).toBe(2);
  });
});

describe("calendar: layoutDayBlocks", () => {
  const periods = buildPeriodLookup([
    { number: 1, start: "08:00:00" },
    { number: 2, start: "08:55:00" },
  ]);

  test("assigns full width when there are no overlaps", () => {
    const lessons: Lesson[] = [
      { start: "2026-12-07T08:00:00+01:00", end: "2026-12-07T08:45:00+01:00", subject: "ČJ" },
      { start: "2026-12-07T08:55:00+01:00", end: "2026-12-07T09:40:00+01:00", subject: "M" },
    ];
    const blocks = layoutDayBlocks("2026-12-07", lessons, [], periods);
    expect(blocks.length).toBe(2);
    expect(blocks[0].lane).toBe(0);
    expect(blocks[0].laneCount).toBe(1);
    expect(blocks[1].lane).toBe(0);
    expect(blocks[1].laneCount).toBe(1);
  });

  test("anchors lessons in lane 0 alongside overlapping long family event and handles overlapping afternoon events", () => {
    const lessons: Lesson[] = [
      { start: "2026-12-07T08:00:00+01:00", end: "2026-12-07T08:45:00+01:00", subject: "ČJ" },
      { start: "2026-12-07T08:55:00+01:00", end: "2026-12-07T09:40:00+01:00", subject: "M" },
    ];
    const events: UnifiedCalendarEvent[] = [
      {
        kind: "family",
        event: makeFamilyEvent({
          id: "long-am",
          title: "Práce z domu",
          start: "2026-12-07T08:00:00+01:00",
          end: "2026-12-07T10:30:00+01:00",
          all_day: false,
        }),
      },
      {
        kind: "family",
        event: makeFamilyEvent({
          id: "pm-1",
          title: "Plavání",
          start: "2026-12-07T16:00:00+01:00",
          end: "2026-12-07T17:00:00+01:00",
          all_day: false,
        }),
      },
      {
        kind: "family",
        event: makeFamilyEvent({
          id: "pm-2",
          title: "Schůzka",
          start: "2026-12-07T16:30:00+01:00",
          end: "2026-12-07T18:30:00+01:00",
          all_day: false,
        }),
      },
    ];

    const blocks = layoutDayBlocks("2026-12-07", lessons, events, periods);
    expect(blocks.length).toBe(5);

    const cj = blocks.find((b) => b.item.kind === "lesson" && b.item.lesson.subject === "ČJ")!;
    const math = blocks.find((b) => b.item.kind === "lesson" && b.item.lesson.subject === "M")!;
    const longAm = blocks.find((b) => b.item.kind === "family-event" && b.item.event.id === "long-am")!;
    expect(cj.lane).toBe(0);
    expect(cj.laneCount).toBe(2);
    expect(math.lane).toBe(0);
    expect(math.laneCount).toBe(2);
    expect(longAm.lane).toBe(1);
    expect(longAm.laneCount).toBe(2);

    const pm1 = blocks.find((b) => b.item.kind === "family-event" && b.item.event.id === "pm-1")!;
    const pm2 = blocks.find((b) => b.item.kind === "family-event" && b.item.event.id === "pm-2")!;
    expect(pm1.laneCount).toBe(2);
    expect(pm2.laneCount).toBe(2);
    expect(pm1.lane).not.toBe(pm2.lane);
  });

  test("places split-group lessons at the same slot side by side", () => {
    const lessons: Lesson[] = [
      { start: "2026-12-07T08:00:00+01:00", end: "2026-12-07T08:45:00+01:00", subject: "AJ 1", group: "A" },
      { start: "2026-12-07T08:00:00+01:00", end: "2026-12-07T08:45:00+01:00", subject: "AJ 2", group: "B" },
    ];
    const blocks = layoutDayBlocks("2026-12-07", lessons, [], periods);
    expect(blocks.length).toBe(2);
    expect(blocks[0].laneCount).toBe(2);
    expect(blocks[0].lane).not.toBe(blocks[1].lane);
  });
});

describe("calendar: computeWeekTimeBounds", () => {
  test("expands to cover evening events up to 21:00", () => {
    const lessons: Lesson[] = [
      { start: "2026-12-08T08:00:00+01:00", end: "2026-12-08T13:30:00+01:00", subject: "ČJ" },
    ];
    const events: UnifiedCalendarEvent[] = [
      {
        kind: "family",
        event: makeFamilyEvent({
          id: "eve",
          title: "Divadlo",
          start: "2026-12-08T18:00:00+01:00",
          end: "2026-12-08T20:50:00+01:00",
          all_day: false,
        }),
      },
    ];
    const bounds = computeWeekTimeBounds(lessons, events);
    expect(bounds.startMin).toBe(8 * 60);
    expect(bounds.endMin).toBe(21 * 60);
    expect(bounds.hours[0]).toBe(8);
    expect(bounds.hours[bounds.hours.length - 1]).toBe(21);
  });

  test("returns default 08:00-18:00 bounds for an empty week", () => {
    const bounds = computeWeekTimeBounds([], []);
    expect(bounds.startMin).toBe(8 * 60);
    expect(bounds.endMin).toBe(18 * 60);
  });
});

describe("calendar: buildDayCardModel", () => {
  const periods = buildPeriodLookup([{ number: 1, start: "08:00:00" }]);

  test("groups school band, single during-school callout, after-school overlaps, and weekend days", () => {
    const lessons: Lesson[] = [
      { start: "2026-12-07T08:00:00+01:00", end: "2026-12-07T08:45:00+01:00", subject: "ČJ" },
      { start: "2026-12-07T08:55:00+01:00", end: "2026-12-07T12:35:00+01:00", subject: "M" },
    ];
    const events: UnifiedCalendarEvent[] = [
      {
        kind: "family",
        event: makeFamilyEvent({
          id: "during",
          title: "Zubař",
          start: "2026-12-07T10:00:00+01:00",
          end: "2026-12-07T11:30:00+01:00",
          all_day: false,
        }),
      },
      {
        kind: "family",
        event: makeFamilyEvent({
          id: "pm1",
          title: "Kroužek",
          start: "2026-12-07T16:00:00+01:00",
          end: "2026-12-07T17:00:00+01:00",
          all_day: false,
        }),
      },
      {
        kind: "family",
        event: makeFamilyEvent({
          id: "pm2",
          title: "Trénink",
          start: "2026-12-07T16:30:00+01:00",
          end: "2026-12-07T18:30:00+01:00",
          all_day: false,
        }),
      },
      {
        kind: "family",
        event: makeFamilyEvent({
          id: "sat",
          title: "Výlet",
          start: "2026-12-12T09:00:00+01:00",
          end: "2026-12-12T12:15:00+01:00",
          all_day: false,
        }),
      },
    ];

    const mon = buildDayCardModel("2026-12-07", lessons, events, periods);
    expect(mon.pickupTime).toBe("12:35");
    expect(mon.duringSchoolEvents.length).toBe(1);
    expect(mon.duringSchoolEvents[0].item.event.id).toBe("during");
    expect(mon.afterSchoolEvents.length).toBe(2);
    expect(mon.afterSchoolEvents[1].overlapMinutes).toBe(30);

    const sat = buildDayCardModel("2026-12-12", lessons, events, periods);
    expect(sat.lessons.length).toBe(0);
    expect(sat.afterSchoolEvents.length).toBe(1);
    expect(sat.afterSchoolEvents[0].timeLabel).toBe("09:00–12:15");
  });
});

describe("calendar: buildMonthGrid & collectWeekMondays", () => {
  test("builds Monday-aligned month grid with multi-day banner bars", () => {
    const events: UnifiedCalendarEvent[] = [
      {
        kind: "school",
        event: makeSchoolEvent({
          id: "break",
          title: "Vánoční prázdniny",
          start: "2026-12-23",
          end: "2027-01-03",
        }),
      },
    ];
    const grid = buildMonthGrid(2026, 11, events); // December 2026
    expect(grid.firstDayIso).toBe("2026-12-01");
    expect(grid.lastDayIso).toBe("2026-12-31");
    expect(grid.weeks.length).toBe(5);
    expect(grid.weeks[0].days[0]).toBe("2026-11-30"); // Monday before Dec 1 (Tue)
    expect(grid.weeks[4].days[6]).toBe("2027-01-03"); // Sunday after Dec 31 (Thu)
    expect(grid.weeks[3].bannerBars[0].startCol).toBe(3); // Wed Dec 23
    expect(grid.weeks[3].bannerBars[0].spanCols).toBe(5);
    expect(grid.weeks[4].bannerBars[0].startCol).toBe(1);
    expect(grid.weeks[4].bannerBars[0].spanCols).toBe(7);
  });

  test("collectWeekMondays includes future weeks that only have family or school events", () => {
    const lessons: Lesson[] = [
      { start: "2026-12-07T08:00:00+01:00", end: "2026-12-07T08:45:00+01:00", subject: "ČJ" },
    ];
    const schoolEvents: SchoolEvent[] = [
      makeSchoolEvent({ id: "s1", title: "Jarní", start: "2027-04-12", end: "2027-04-16" }),
    ];
    const familyEvents: FamilyEvent[] = [
      makeFamilyEvent({ id: "f1", title: "Oslava", start: "2027-01-23T15:00:00+01:00" }),
    ];

    const mondays = collectWeekMondays(lessons, schoolEvents, familyEvents, ["2026-12-07"]);
    expect(mondays).toContain("2026-12-07");
    expect(mondays).toContain("2027-01-18");
    expect(mondays).toContain("2027-04-12");
    expect(mondays[0]).toBe("2027-04-12");
  });
});
