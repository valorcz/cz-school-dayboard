<script lang="ts">
  import { untrack } from "svelte";
  import {
    collectWeekMondays,
    eventTouchesRange,
    type CalendarInspectItem,
    type CalendarViewMode,
    type UnifiedCalendarEvent,
  } from "../lib/calendar";
  import {
    MONTHS_NOM_CS,
    addDaysIso,
    formatDayShort,
    parseIsoDateOnly,
  } from "../lib/dates";
  import { mondayOfIso } from "../lib/search";
  import { dashboard } from "../lib/store.svelte";
  import type { Lesson, WeatherDaily } from "../lib/types";
  import CalendarDetailDialog from "./CalendarDetailDialog.svelte";
  import Icon from "./Icon.svelte";
  import MonthPlanner from "./MonthPlanner.svelte";
  import WeekDayCards from "./WeekDayCards.svelte";
  import WeekTimeGrid from "./WeekTimeGrid.svelte";

  interface Props {
    selectedWeekMonday?: string | null;
    onJumpToMessage: (messageId: number) => void;
    onJumpToEvent: (eventId: string) => void;
    onOpenArchive?: () => void;
  }

  let {
    selectedWeekMonday = $bindable<string | null>(null),
    onJumpToMessage,
    onJumpToEvent,
    onOpenArchive,
  }: Props = $props();

  const VIEW_STORAGE_KEY = "edookit_cal_view";

  function loadInitialViewMode(): CalendarViewMode {
    try {
      const raw = localStorage.getItem(VIEW_STORAGE_KEY);
      if (raw === "week" || raw === "cards" || raw === "month") return raw;
    } catch {
      // ignore storage access issues
    }
    return "week";
  }

  let viewMode = $state<CalendarViewMode>(loadInitialViewMode());
  let showSchool = $state(true);
  let showFamily = $state(true);
  let showWeekends = $state(false);
  let inspectedItem = $state<CalendarInspectItem | null>(null);
  let stageEl = $state<HTMLDivElement | undefined>(undefined);
  let isCompactContainer = $state(false);

  const data = $derived(dashboard.data);
  const todayIso = $derived(dashboard.todayIso);

  const initialToday = parseIsoDateOnly(untrack(() => dashboard.todayIso));
  let activeMonth = $state<{ year: number; monthIndex: number }>({
    year: initialToday.getFullYear(),
    monthIndex: initialToday.getMonth(),
  });

  function setViewMode(next: CalendarViewMode): void {
    viewMode = next;
    try {
      localStorage.setItem(VIEW_STORAGE_KEY, next);
    } catch {
      // ignore storage access issues
    }
  }

  $effect(() => {
    const el = stageEl;
    if (!el || typeof ResizeObserver === "undefined") return;
    const ro = new ResizeObserver((entries) => {
      const width = entries[0]?.contentRect.width ?? el.clientWidth;
      isCompactContainer = width > 0 && width < 720;
    });
    ro.observe(el);
    return () => ro.disconnect();
  });

  const allLessons = $derived(
    data?.timetable_history?.lessons?.length
      ? data.timetable_history.lessons
      : (data?.timetable.lessons ?? []),
  );
  const periods = $derived(
    data?.timetable_history?.periods?.length
      ? data.timetable_history.periods
      : (data?.timetable.periods ?? []),
  );
  const schoolEvents = $derived(data?.events ?? []);
  const familyEvents = $derived(data?.family_calendar?.events ?? []);
  const hasFamily = $derived(familyEvents.length > 0);

  const currentWeekMonday = $derived.by(() => {
    const live = data?.timetable.lessons ?? [];
    const firstWithStart = live.find((l) => Boolean(l.start));
    return firstWithStart ? mondayOfIso(firstWithStart.start.slice(0, 10)) : mondayOfIso(todayIso);
  });

  const activeWeekMonday = $derived(selectedWeekMonday || currentWeekMonday);

  // Sync month & view when an external jump sets selectedWeekMonday (e.g. from ArchivePanel).
  let prevBoundWeek: string | null = selectedWeekMonday;
  $effect(() => {
    const bound = selectedWeekMonday;
    if (bound !== prevBoundWeek) {
      prevBoundWeek = bound;
      if (bound) {
        const dt = parseIsoDateOnly(bound);
        activeMonth = { year: dt.getFullYear(), monthIndex: dt.getMonth() };
        if (untrack(() => viewMode) === "month") {
          setViewMode("week");
        }
      }
    }
  });

  const lessonsByWeek = $derived.by(() => {
    const map = new Map<string, Lesson[]>();
    for (const l of allLessons) {
      if (!l.start) continue;
      const monday = mondayOfIso(l.start.slice(0, 10));
      const list = map.get(monday) ?? [];
      list.push(l);
      map.set(monday, list);
    }
    return map;
  });

  const allUnifiedEvents = $derived.by<UnifiedCalendarEvent[]>(() => {
    const list: UnifiedCalendarEvent[] = [];
    if (showSchool) {
      for (const event of schoolEvents) {
        list.push({ kind: "school", event });
      }
    }
    if (showFamily) {
      for (const event of familyEvents) {
        list.push({ kind: "family", event });
      }
    }
    return list;
  });

  const availableWeeks = $derived.by(() => {
    const mondays = collectWeekMondays(allLessons, schoolEvents, familyEvents, [
      currentWeekMonday,
      mondayOfIso(todayIso),
      activeWeekMonday,
    ]);
    return mondays.map((monday) => {
      const sunday = addDaysIso(monday, 6);
      const friday = addDaysIso(monday, 4);
      const weekLessons = lessonsByWeek.get(monday) ?? [];
      const notedCount = weekLessons.filter((l) => Boolean(l.note && l.note.trim())).length;
      const eventCount =
        schoolEvents.filter((ev) => eventTouchesRange(ev, monday, sunday)).length +
        familyEvents.filter((ev) => eventTouchesRange(ev, monday, sunday)).length;
      return {
        monday,
        friday,
        sunday,
        lessonCount: weekLessons.length,
        notedCount,
        eventCount,
      };
    });
  });

  const activeWeekMeta = $derived(
    availableWeeks.find((w) => w.monday === activeWeekMonday) ?? null,
  );

  const weekLessons = $derived(
    showSchool ? (lessonsByWeek.get(activeWeekMonday) ?? []) : [],
  );

  const weekDays = $derived(
    Array.from({ length: showWeekends ? 7 : 5 }, (_, idx) => addDaysIso(activeWeekMonday, idx)),
  );

  const weekendDays = $derived([
    addDaysIso(activeWeekMonday, 5),
    addDaysIso(activeWeekMonday, 6),
  ]);

  const weekendEvents = $derived(
    allUnifiedEvents
      .filter((item) => eventTouchesRange(item.event, weekendDays[0], weekendDays[1]))
      .toSorted(
        (a, b) => a.event.start.localeCompare(b.event.start) || a.event.id.localeCompare(b.event.id),
      ),
  );

  const dailyWeatherMap = $derived.by(() => {
    const map = new Map<string, WeatherDaily>();
    for (const d of data?.weather?.open_meteo?.daily ?? []) {
      map.set(d.date, d);
    }
    return map;
  });

  function selectWeek(mondayIso: string): void {
    selectedWeekMonday = mondayIso === currentWeekMonday ? null : mondayIso;
  }

  function stepWeek(deltaDays: number): void {
    selectWeek(addDaysIso(activeWeekMonday, deltaDays));
  }

  function stepMonth(deltaMonths: number): void {
    const dt = new Date(activeMonth.year, activeMonth.monthIndex + deltaMonths, 1);
    activeMonth = { year: dt.getFullYear(), monthIndex: dt.getMonth() };
  }

  function resetToTodayMonth(): void {
    const dt = parseIsoDateOnly(todayIso);
    activeMonth = { year: dt.getFullYear(), monthIndex: dt.getMonth() };
  }

  const todayDate = $derived(parseIsoDateOnly(todayIso));
  const isCurrentMonth = $derived(
    activeMonth.year === todayDate.getFullYear() &&
      activeMonth.monthIndex === todayDate.getMonth(),
  );

  const effectiveWeekView = $derived(
    viewMode === "week" && isCompactContainer ? "cards" : viewMode,
  );
</script>

<section id="rozvrh" class="section-card" aria-labelledby="timetable-heading">
  <div class="section-head">
    <h2 id="timetable-heading">
      <Icon name="timetable" />
      {viewMode === "month"
        ? "Měsíční plánovač"
        : activeWeekMonday === currentWeekMonday
          ? "Rozvrh a kalendář"
          : "Rozvrh a kalendář týdne"}
    </h2>

    <div class="cal-controls">
      <div class="cal-mode-switch" role="group" aria-label="Režim zobrazení kalendáře">
        <button
          type="button"
          class="cal-mode-btn {viewMode === 'week' ? 'is-active' : ''}"
          aria-pressed={viewMode === "week"}
          onclick={() => setViewMode("week")}
        >
          Týden
        </button>
        <button
          type="button"
          class="cal-mode-btn {viewMode === 'cards' ? 'is-active' : ''}"
          aria-pressed={viewMode === "cards"}
          onclick={() => setViewMode("cards")}
        >
          Karty
        </button>
        <button
          type="button"
          class="cal-mode-btn {viewMode === 'month' ? 'is-active' : ''}"
          aria-pressed={viewMode === "month"}
          onclick={() => setViewMode("month")}
        >
          Měsíc
        </button>
      </div>
    </div>
  </div>

  <div class="cal-toolbar">
    <div class="cal-nav">
      {#if viewMode === "month"}
        <button
          type="button"
          class="btn-chip cal-nav-btn"
          onclick={() => stepMonth(-1)}
          aria-label="Předchozí měsíc"
          title="Předchozí měsíc"
        >‹</button>
        <span class="cal-month-label font-display">
          {MONTHS_NOM_CS[activeMonth.monthIndex]} {activeMonth.year}
        </span>
        <button
          type="button"
          class="btn-chip cal-nav-btn"
          onclick={() => stepMonth(1)}
          aria-label="Další měsíc"
          title="Další měsíc"
        >›</button>
        {#if !isCurrentMonth}
          <button type="button" class="btn-chip" onclick={resetToTodayMonth}>
            Tento měsíc
          </button>
        {/if}
      {:else}
        <button
          type="button"
          class="btn-chip cal-nav-btn"
          onclick={() => stepWeek(-7)}
          aria-label="Předchozí týden"
          title="Předchozí týden"
        >‹</button>
        <label class="sr-only" for="tt-week-select">Vybrat týden</label>
        <select
          id="tt-week-select"
          class="tt-week-select"
          value={activeWeekMonday}
          onchange={(e) => selectWeek(e.currentTarget.value)}
        >
          {#each availableWeeks as w (w.monday)}
            <option value={w.monday}>
              {formatDayShort(w.monday)} – {formatDayShort(showWeekends ? w.sunday : w.friday)}{w.monday === currentWeekMonday ? " (aktuální)" : ""}{w.lessonCount > 0 ? ` · ${w.lessonCount} hod.` : ""}{w.eventCount > 0 ? ` · ${w.eventCount} akcí` : ""}
            </option>
          {/each}
        </select>
        <button
          type="button"
          class="btn-chip cal-nav-btn"
          onclick={() => stepWeek(7)}
          aria-label="Další týden"
          title="Další týden"
        >›</button>
        {#if activeWeekMonday !== currentWeekMonday}
          <button
            type="button"
            class="btn-chip"
            onclick={() => (selectedWeekMonday = null)}
          >
            Aktuální týden
          </button>
        {/if}
      {/if}
    </div>

    <div class="cal-filters">
      {#if hasFamily}
        <button
          type="button"
          class="cal-filter-pill {showSchool ? 'is-active' : ''}"
          aria-pressed={showSchool}
          onclick={() => (showSchool = !showSchool)}
        >
          <span class="source-dot" aria-hidden="true"></span>
          Škola
        </button>
        <button
          type="button"
          class="cal-filter-pill {showFamily ? 'is-active' : ''}"
          aria-pressed={showFamily}
          onclick={() => (showFamily = !showFamily)}
        >
          <span class="source-dot is-family" aria-hidden="true"></span>
          {dashboard.familyCalendarName}
        </button>
      {/if}

      {#if viewMode !== "month"}
        <button
          type="button"
          class="cal-filter-pill {showWeekends ? 'is-active' : ''}"
          aria-pressed={showWeekends}
          onclick={() => (showWeekends = !showWeekends)}
          title="Přepnout pracovní týden (Po–Pá) a celý týden (Po–Ne)"
        >
          {showWeekends ? "Po–Ne" : "Po–Pá"}
          {#if !showWeekends && weekendEvents.length > 0}
            <span class="cal-pill-count">{weekendEvents.length}</span>
          {/if}
        </button>
      {/if}
    </div>
  </div>

  {#if viewMode !== "month" && activeWeekMonday !== currentWeekMonday && activeWeekMeta && activeWeekMeta.lessonCount > 0}
    <div class="tt-history-banner">
      <span>
        Prohlížíte týden <strong>{formatDayShort(activeWeekMeta.monday)} – {formatDayShort(activeWeekMeta.friday)}</strong>
        · {activeWeekMeta.lessonCount} hodin ({activeWeekMeta.notedCount} se záznamem učiva)
      </span>
      {#if onOpenArchive}
        <button type="button" class="btn-chip" onclick={onOpenArchive}>
          Hledat v archivu →
        </button>
      {/if}
    </div>
  {/if}

  {#if viewMode !== "month" && weekLessons.length === 0 && showSchool}
    <div class="cal-info-note">
      Pro tento týden zatím není načten školní rozvrh — zobrazeny akce a rodinný kalendář.
    </div>
  {/if}

  <div class="cal-stage" bind:this={stageEl}>
    {#if viewMode === "month"}
      <MonthPlanner
        year={activeMonth.year}
        monthIndex={activeMonth.monthIndex}
        {todayIso}
        allLessons={showSchool ? allLessons : []}
        {periods}
        events={allUnifiedEvents}
        homework={showSchool ? (data?.homework ?? []) : []}
        exams={showSchool ? (data?.exams ?? []) : []}
        {dailyWeatherMap}
        onInspect={(item) => (inspectedItem = item)}
        onOpenWeek={(mondayIso) => {
          selectWeek(mondayIso);
          setViewMode("week");
        }}
      />
    {:else if effectiveWeekView === "cards"}
      <WeekDayCards
        {weekDays}
        {todayIso}
        lessons={weekLessons}
        {periods}
        events={allUnifiedEvents}
        {dailyWeatherMap}
        {weekendEvents}
        {showWeekends}
        onToggleWeekends={() => (showWeekends = !showWeekends)}
        onInspect={(item) => (inspectedItem = item)}
        {onJumpToMessage}
      />
    {:else}
      <WeekTimeGrid
        {weekDays}
        {todayIso}
        now={dashboard.now}
        lessons={weekLessons}
        {periods}
        events={allUnifiedEvents}
        {dailyWeatherMap}
        {weekendEvents}
        {showWeekends}
        onToggleWeekends={() => (showWeekends = !showWeekends)}
        onInspect={(item) => (inspectedItem = item)}
      />
    {/if}
  </div>

  <CalendarDetailDialog
    item={inspectedItem}
    onClose={() => (inspectedItem = null)}
    {onJumpToMessage}
    {onJumpToEvent}
  />
</section>

<style>
  .cal-controls {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.45rem;
  }

  .cal-mode-switch {
    display: inline-flex;
    flex-wrap: wrap;
    padding: 0.18rem;
    border-radius: 999px;
    background: var(--surface-alt);
    border: 1px solid var(--border);
  }

  .cal-mode-btn {
    border: 0;
    background: transparent;
    color: var(--muted);
    font: inherit;
    font-size: 0.8rem;
    font-weight: 600;
    padding: 0.24rem 0.68rem;
    border-radius: 999px;
    cursor: pointer;
  }

  .cal-mode-btn:hover {
    color: var(--text);
  }

  .cal-mode-btn.is-active {
    background: var(--surface);
    color: var(--accent);
    box-shadow: 0 1px 2px rgb(0 0 0 / 0.08);
  }

  .cal-toolbar {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 0.55rem 0.75rem;
    margin-block-end: 0.85rem;
  }

  .cal-nav {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.35rem;
    min-inline-size: 0;
  }

  .cal-nav-btn {
    padding-inline: 0.58rem;
    font-size: 0.95rem;
    line-height: 1.1;
  }

  .cal-month-label {
    font-size: 1.02rem;
    font-weight: 600;
    padding-inline: 0.35rem;
  }

  .tt-week-select {
    padding: 0.34rem 0.62rem;
    border-radius: 999px;
    border: 1px solid var(--border);
    background: var(--surface-alt);
    color: var(--text);
    font: inherit;
    font-size: 0.82rem;
    font-weight: 600;
    max-inline-size: 100%;
  }

  .cal-filters {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.35rem;
  }

  .cal-filter-pill {
    display: inline-flex;
    align-items: center;
    gap: 0.36rem;
    padding: 0.28rem 0.62rem;
    border-radius: 999px;
    border: 1px solid var(--border);
    background: var(--surface);
    color: var(--muted);
    font: inherit;
    font-size: 0.78rem;
    font-weight: 600;
    cursor: pointer;
    opacity: 0.68;
  }

  .cal-filter-pill.is-active {
    opacity: 1;
    color: var(--text);
    background: var(--surface-alt);
    border-color: color-mix(in oklab, var(--accent) 40%, var(--border));
  }

  .cal-filter-pill:hover,
  .cal-filter-pill:focus-visible {
    border-color: var(--accent);
    opacity: 1;
  }

  .cal-pill-count {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    min-inline-size: 1.1rem;
    block-size: 1.1rem;
    padding-inline: 0.26rem;
    border-radius: 999px;
    background: var(--honey-soft);
    color: var(--honey);
    font-size: 0.7rem;
    font-weight: 700;
  }

  .tt-history-banner {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 0.5rem;
    margin-block-end: 0.75rem;
    padding: 0.55rem 0.8rem;
    border-radius: 12px;
    background: color-mix(in oklab, var(--accent-soft) 55%, var(--surface));
    border: 1px solid color-mix(in oklab, var(--accent) 30%, var(--border));
    font-size: 0.84rem;
  }

  .cal-info-note {
    margin-block-end: 0.75rem;
    padding: 0.5rem 0.78rem;
    border-radius: 10px;
    background: var(--surface-alt);
    border: 1px solid var(--border);
    color: var(--muted);
    font-size: 0.82rem;
  }

  .cal-stage {
    min-inline-size: 0;
  }
</style>
