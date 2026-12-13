import { describe, expect, test } from "bun:test";
import { buildDayCardModel, buildPeriodLookup, type UnifiedCalendarEvent } from "../src/lib/calendar";
import { buildDayBriefing } from "../src/lib/dayPhase";
import type { DashboardData } from "../src/lib/types";

function makeBaseDashboard(): DashboardData {
  return {
    schema_version: 1,
    generated_at: "2026-12-12T20:00:00+01:00",
    school: "test-school",
    base_url: "https://example.edookit.net",
    timetable: {
      periods: [
        { number: 1, start: "08:00:00", end: "08:45:00" },
        { number: 2, start: "08:55:00", end: "09:40:00" },
      ],
      lessons: [],
    },
    events: [],
    homework: [],
    exams: [],
    inbox: [],
    messages: {},
    event_links: {},
    payments: null,
    grades: null,
    weather: null,
    family_calendar: {
      name: "Rodina",
      events: [],
    },
    errors: {},
  };
}

describe("dayPhase: buildDayBriefing chronological day separation", () => {
  test("on Saturday with Sunday and Monday events, separates today, tomorrow, and Monday focus", () => {
    const data = makeBaseDashboard();
    data.timetable.lessons = [
      { start: "2026-12-14T08:00:00+01:00", end: "2026-12-14T08:45:00+01:00", subject: "ČJ" },
      { start: "2026-12-14T08:55:00+01:00", end: "2026-12-14T12:35:00+01:00", subject: "M" },
    ];
    data.events = [
      {
        id: "sch-sat",
        title: "Sobota ve škole",
        start: "2026-12-12T10:00:00+01:00",
        end: "2026-12-12T12:00:00+01:00",
      },
      {
        id: "sch-mon",
        title: "Pondělí besídka",
        start: "2026-12-14T15:00:00+01:00",
        end: "2026-12-14T16:00:00+01:00",
      },
    ];
    data.family_calendar = {
      name: "Rodina",
      events: [
        {
          id: "fam-sat",
          title: "Sobotní výlet",
          start: "2026-12-12T09:00:00+01:00",
          end: "2026-12-12T12:15:00+01:00",
          all_day: false,
        },
        {
          id: "fam-sun",
          title: "Nedělní oběd",
          start: "2026-12-13T12:00:00+01:00",
          end: "2026-12-13T14:00:00+01:00",
          all_day: false,
        },
        {
          id: "fam-mon-pm",
          title: "Pondělní kroužek",
          start: "2026-12-14T16:00:00+01:00",
          end: "2026-12-14T17:00:00+01:00",
          all_day: false,
        },
      ],
    };

    const briefing = buildDayBriefing(
      data,
      "2026-12-12",
      new Date("2026-12-12T23:52:00+01:00"),
      "night",
    );

    expect(briefing.isFocusToday).toBe(false);
    expect(briefing.isFocusTomorrow).toBe(false);
    expect(briefing.tomorrowIso).toBe("2026-12-13");
    expect(briefing.focusDayIso).toBe("2026-12-14");

    expect(briefing.todayEvents.map((e) => e.id)).toEqual(["sch-sat"]);
    expect(briefing.todayFamilyEvents.map((e) => e.id)).toEqual(["fam-sat"]);
    expect(briefing.tomorrowEvents).toEqual([]);
    expect(briefing.tomorrowFamilyEvents.map((e) => e.id)).toEqual(["fam-sun"]);
    expect(briefing.focusEvents.map((e) => e.id)).toEqual(["sch-mon"]);
    expect(briefing.focusFamilyEvents.map((e) => e.id)).toEqual(["fam-mon-pm"]);
  });

  test("on weekday morning, keeps focus on today and separates before/during/after school events", () => {
    const data = makeBaseDashboard();
    data.timetable.lessons = [
      { start: "2026-12-14T08:00:00+01:00", end: "2026-12-14T08:45:00+01:00", subject: "ČJ" },
      { start: "2026-12-14T08:55:00+01:00", end: "2026-12-14T12:35:00+01:00", subject: "M" },
    ];
    data.family_calendar = {
      name: "Rodina",
      events: [
        {
          id: "fam-during",
          title: "Lékař",
          start: "2026-12-14T10:00:00+01:00",
          end: "2026-12-14T11:00:00+01:00",
          all_day: false,
        },
        {
          id: "fam-after",
          title: "Plavání",
          start: "2026-12-14T16:00:00+01:00",
          end: "2026-12-14T17:00:00+01:00",
          all_day: false,
        },
      ],
    };

    const briefing = buildDayBriefing(
      data,
      "2026-12-14",
      new Date("2026-12-14T07:30:00+01:00"),
      "morning",
    );

    expect(briefing.isFocusToday).toBe(true);
    expect(briefing.pickupTime).toBe("12:35");

    const combined: UnifiedCalendarEvent[] = [
      ...briefing.focusEvents.map((event) => ({ kind: "school" as const, event })),
      ...briefing.focusFamilyEvents.map((event) => ({ kind: "family" as const, event })),
    ];
    const card = buildDayCardModel(
      briefing.focusDayIso!,
      briefing.focusLessons,
      combined,
      buildPeriodLookup(data.timetable.periods),
    );
    expect(card.duringSchoolEvents.map((e) => e.item.event.id)).toEqual(["fam-during"]);
    expect(card.afterSchoolEvents.map((e) => e.item.event.id)).toEqual(["fam-after"]);
  });
});
