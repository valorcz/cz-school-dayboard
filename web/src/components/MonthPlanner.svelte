<script lang="ts">
  import {
    buildMonthGrid,
    buildPeriodLookup,
    eventTouchesRange,
    formatEventSpanLabel,
    isBannerEvent,
    type CalendarInspectItem,
    type UnifiedCalendarEvent,
  } from "../lib/calendar";
  import {
    WEEKDAYS_CS,
    WEEKDAYS_SHORT_CS,
    csWeekdayIndex,
    formatTimeOnly,
    parseIsoDateOnly,
  } from "../lib/dates";
  import { mondayOfIso } from "../lib/search";
  import type { ExamItem, HomeworkItem, Lesson, Period, WeatherDaily } from "../lib/types";
  import { formatTemp } from "../lib/weather";
  import Icon from "./Icon.svelte";

  interface Props {
    year: number;
    monthIndex: number;
    todayIso: string;
    allLessons: Lesson[];
    periods: Period[];
    events: UnifiedCalendarEvent[];
    homework: HomeworkItem[];
    exams: ExamItem[];
    dailyWeatherMap: Map<string, WeatherDaily>;
    onInspect: (item: CalendarInspectItem) => void;
    onOpenWeek: (mondayIso: string) => void;
  }

  let {
    year,
    monthIndex,
    todayIso,
    allLessons,
    periods,
    events,
    homework,
    exams,
    dailyWeatherMap,
    onInspect,
    onOpenWeek,
  }: Props = $props();

  const grid = $derived(buildMonthGrid(year, monthIndex, events));
  const periodNumByStart = $derived(buildPeriodLookup(periods));

  let selectedDayIso = $state<string>("");

  $effect(() => {
    const first = grid.firstDayIso;
    const last = grid.lastDayIso;
    if (selectedDayIso >= first && selectedDayIso <= last) return;
    selectedDayIso = todayIso >= first && todayIso <= last ? todayIso : first;
  });

  const timedEventsByDay = $derived.by(() => {
    const map = new Map<string, UnifiedCalendarEvent[]>();
    for (const item of events) {
      const ev = item.event;
      if (isBannerEvent(ev)) continue;
      const day = ev.start.slice(0, 10);
      const list = map.get(day) ?? [];
      list.push(item);
      map.set(day, list);
    }
    for (const [day, list] of map) {
      map.set(
        day,
        list.toSorted((a, b) => a.event.start.localeCompare(b.event.start) || a.event.id.localeCompare(b.event.id)),
      );
    }
    return map;
  });

  const lessonsByDay = $derived.by(() => {
    const map = new Map<string, Lesson[]>();
    for (const l of allLessons) {
      if (!l.start) continue;
      const day = l.start.slice(0, 10);
      const list = map.get(day) ?? [];
      list.push(l);
      map.set(day, list);
    }
    for (const [day, list] of map) {
      map.set(
        day,
        list.toSorted((a, b) => a.start.localeCompare(b.start)),
      );
    }
    return map;
  });

  const homeworkByDay = $derived.by(() => {
    const map = new Map<string, HomeworkItem[]>();
    for (const hw of homework) {
      if (hw.done || !hw.due) continue;
      const day = hw.due.slice(0, 10);
      const list = map.get(day) ?? [];
      list.push(hw);
      map.set(day, list);
    }
    return map;
  });

  const examsByDay = $derived.by(() => {
    const map = new Map<string, ExamItem[]>();
    for (const ex of exams) {
      if (!ex.start) continue;
      const day = ex.start.slice(0, 10);
      const list = map.get(day) ?? [];
      list.push(ex);
      map.set(day, list);
    }
    return map;
  });

  const selectedDateObj = $derived(
    selectedDayIso ? parseIsoDateOnly(selectedDayIso) : parseIsoDateOnly(grid.firstDayIso),
  );
  const selectedDayBannerEvents = $derived(
    selectedDayIso
      ? events.filter((item) => isBannerEvent(item.event) && eventTouchesRange(item.event, selectedDayIso, selectedDayIso))
      : [],
  );
  const selectedDayTimedEvents = $derived(
    selectedDayIso ? (timedEventsByDay.get(selectedDayIso) ?? []) : [],
  );
  const selectedDayLessons = $derived(
    selectedDayIso ? (lessonsByDay.get(selectedDayIso) ?? []) : [],
  );
  const selectedDayHomework = $derived(
    selectedDayIso ? (homeworkByDay.get(selectedDayIso) ?? []) : [],
  );
  const selectedDayExams = $derived(
    selectedDayIso ? (examsByDay.get(selectedDayIso) ?? []) : [],
  );
  const selectedDayWeather = $derived(
    selectedDayIso ? dailyWeatherMap.get(selectedDayIso) : undefined,
  );

  function inspectUnified(item: UnifiedCalendarEvent): void {
    onInspect(
      item.kind === "school"
        ? { kind: "school-event", event: item.event }
        : { kind: "family-event", event: item.event },
    );
  }
</script>

<div class="mp-wrap">
  <div class="mp-board">
    <div class="mp-weekdays" aria-hidden="true">
      {#each WEEKDAYS_SHORT_CS as wd, idx}
        <div class="mp-wd {idx >= 5 ? 'is-weekend' : ''}">{wd}</div>
      {/each}
    </div>

    <div class="mp-weeks">
      {#each grid.weeks as row (row.days[0])}
        <div class="mp-week-row">
          {#if row.bannerBars.length > 0}
            <div class="mp-banner-layer">
              {#each row.bannerBars as bar (bar.id)}
                <button
                  type="button"
                  class="mp-banner-bar is-{bar.item.kind} {bar.continuesBefore ? 'cont-before' : ''} {bar.continuesAfter ? 'cont-after' : ''}"
                  style="grid-column: {bar.startCol} / span {bar.spanCols}; grid-row: {bar.row};"
                  title="{bar.item.event.title} ({formatEventSpanLabel(bar.item.event)})"
                  onclick={() => inspectUnified(bar.item)}
                >
                  {#if bar.continuesBefore}<span aria-hidden="true">‹</span>{/if}
                  <span class="mp-bar-title">{bar.item.event.title}</span>
                  {#if bar.continuesAfter}<span aria-hidden="true">›</span>{/if}
                </button>
              {/each}
            </div>
          {/if}

          <div class="mp-day-cells">
            {#each row.days as dayIso, colIdx (dayIso)}
              {@const d = parseIsoDateOnly(dayIso)}
              {@const inMonth = dayIso >= grid.firstDayIso && dayIso <= grid.lastDayIso}
              {@const isToday = dayIso === todayIso}
              {@const isSelected = dayIso === selectedDayIso}
              {@const dayTimed = timedEventsByDay.get(dayIso) ?? []}
              {@const dayHw = homeworkByDay.get(dayIso) ?? []}
              {@const dayExams = examsByDay.get(dayIso) ?? []}
              {@const hasLessons = lessonsByDay.has(dayIso)}

              <div
                class="mp-cell {inMonth ? '' : 'is-outside'} {colIdx >= 5 ? 'is-weekend' : ''} {isToday ? 'is-today' : ''} {isSelected ? 'is-selected' : ''}"
              >
                <div class="mp-cell-head">
                  <button
                    type="button"
                    class="mp-day-num"
                    aria-pressed={isSelected}
                    aria-label="{WEEKDAYS_CS[csWeekdayIndex(d)]} {d.getDate()}.{d.getMonth() + 1}."
                    onclick={() => (selectedDayIso = dayIso)}
                  >
                    {d.getDate()}
                  </button>

                  <div class="mp-cell-markers">
                    {#if hasLessons}
                      <span class="mp-dot is-lesson" title="Rozvrh výuky"></span>
                    {/if}
                    {#if dayExams.length > 0}
                      <span class="mp-marker is-exam" title="{dayExams.length} zkoušení/test">T{dayExams.length}</span>
                    {/if}
                    {#if dayHw.length > 0}
                      <span class="mp-marker is-hw" title="{dayHw.length} úkolů">Ú{dayHw.length}</span>
                    {/if}
                  </div>
                </div>

                <div class="mp-cell-events">
                  {#each dayTimed.slice(0, 3) as item (`${item.kind}-${item.event.id}`)}
                    <button
                      type="button"
                      class="mp-ev-pill is-{item.kind}"
                      title="{formatTimeOnly(item.event.start)} {item.event.title}"
                      onclick={() => inspectUnified(item)}
                    >
                      <span class="mp-ev-time">{formatTimeOnly(item.event.start)}</span>
                      <span class="mp-ev-title">{item.event.title}</span>
                    </button>
                  {/each}
                  {#if dayTimed.length > 3}
                    <button
                      type="button"
                      class="mp-more-btn"
                      onclick={() => (selectedDayIso = dayIso)}
                    >
                      +{dayTimed.length - 3} dalších
                    </button>
                  {/if}
                </div>

                {#if dayTimed.length > 0}
                  <button
                    type="button"
                    class="mp-compact-count"
                    onclick={() => (selectedDayIso = dayIso)}
                  >
                    {dayTimed.length}
                  </button>
                {/if}
              </div>
            {/each}
          </div>
        </div>
      {/each}
    </div>
  </div>

  {#if selectedDayIso}
    <aside class="mp-agenda" aria-label="Detail vybraného dne">
      <div class="mp-agenda-head">
        <div class="mp-agenda-title-group">
          <h3>
            {WEEKDAYS_CS[csWeekdayIndex(selectedDateObj)]} {selectedDateObj.getDate()}.{selectedDateObj.getMonth() + 1}.{selectedDateObj.getFullYear()}
          </h3>
          {#if selectedDayIso === todayIso}
            <span class="badge badge-accent">Dnes</span>
          {/if}
          {#if selectedDayWeather}
            <span class="mp-agenda-weather">
              <Icon name={selectedDayWeather.icon ?? "cloudy"} size="sm" />
              {formatTemp(selectedDayWeather.temp_min)}/{formatTemp(selectedDayWeather.temp_max)}
            </span>
          {/if}
        </div>
        <button
          type="button"
          class="btn-chip"
          onclick={() => onOpenWeek(mondayOfIso(selectedDayIso))}
        >
          Otevřít týden →
        </button>
      </div>

      {#if selectedDayBannerEvents.length === 0 && selectedDayTimedEvents.length === 0 && selectedDayLessons.length === 0 && selectedDayExams.length === 0 && selectedDayHomework.length === 0}
        <p class="empty-state">Pro tento den nejsou evidovány žádné události ani úkoly.</p>
      {:else}
        <div class="mp-agenda-cols">
          {#if selectedDayBannerEvents.length > 0 || selectedDayTimedEvents.length > 0}
            <div class="mp-agenda-block">
              <div class="mp-agenda-label">Události</div>
              <div class="mp-agenda-list">
                {#each selectedDayBannerEvents as item (`b-${item.kind}-${item.event.id}`)}
                  <button
                    type="button"
                    class="mp-agenda-item is-{item.kind}"
                    onclick={() => inspectUnified(item)}
                  >
                    <span class="badge {item.kind === 'school' ? 'badge-event' : 'badge-family'}">
                      {item.kind === "school" ? "Škola" : "Rodina"} · {formatEventSpanLabel(item.event)}
                    </span>
                    <strong>{item.event.title}</strong>
                  </button>
                {/each}
                {#each selectedDayTimedEvents as item (`t-${item.kind}-${item.event.id}`)}
                  <button
                    type="button"
                    class="mp-agenda-item is-{item.kind}"
                    onclick={() => inspectUnified(item)}
                  >
                    <span class="badge {item.kind === 'school' ? 'badge-event' : 'badge-family'}">
                      {item.kind === "school" ? "Škola" : "Rodina"} · {formatEventSpanLabel(item.event)}
                    </span>
                    <strong>{item.event.title}</strong>
                    {#if item.kind === "family" && item.event.location}
                      <span class="muted">{item.event.location}</span>
                    {/if}
                  </button>
                {/each}
              </div>
            </div>
          {/if}

          {#if selectedDayLessons.length > 0}
            <div class="mp-agenda-block">
              <div class="mp-agenda-label">Školní rozvrh ({selectedDayLessons.length} hod.)</div>
              <div class="mp-agenda-lessons">
                {#each selectedDayLessons as lesson}
                  {@const periodNum = periodNumByStart.get(formatTimeOnly(lesson.start))}
                  <button
                    type="button"
                    class="mp-lesson-chip {lesson.is_cancelled ? 'is-cancelled' : lesson.is_changed ? 'is-changed' : ''}"
                    onclick={() => onInspect({ kind: "lesson", lesson, periodNum })}
                  >
                    <span class="muted">{periodNum ? `${periodNum}.` : formatTimeOnly(lesson.start)}</span>
                    <strong>{lesson.subject}</strong>
                    {#if lesson.note}
                      <span class="mp-lesson-dot" title="Má zápis učiva">●</span>
                    {/if}
                  </button>
                {/each}
              </div>
            </div>
          {/if}

          {#if selectedDayExams.length > 0 || selectedDayHomework.length > 0}
            <div class="mp-agenda-block">
              <div class="mp-agenda-label">Úkoly a zkoušení</div>
              <div class="mp-agenda-list">
                {#each selectedDayExams as ex (ex.id)}
                  <div class="mp-task-row">
                    <span class="badge badge-warn">Test / zkoušení</span>
                    <strong>{ex.title}</strong>
                    {#if ex.subject}
                      <span class="muted">{ex.subject}</span>
                    {/if}
                  </div>
                {/each}
                {#each selectedDayHomework as hw (hw.id)}
                  <div class="mp-task-row">
                    <span class="badge badge-accent">Úkol</span>
                    <strong>{hw.title}</strong>
                    {#if hw.subject}
                      <span class="muted">{hw.subject}</span>
                    {/if}
                  </div>
                {/each}
              </div>
            </div>
          {/if}
        </div>
      {/if}
    </aside>
  {/if}
</div>

<style>
  .mp-wrap {
    display: grid;
    gap: 0.9rem;
  }

  .mp-board {
    container: cal-board / inline-size;
    border: 1px solid var(--border);
    border-radius: 13px;
    overflow: clip;
    background: var(--surface);
  }

  .mp-weekdays {
    display: grid;
    grid-template-columns: repeat(7, minmax(0, 1fr));
    background: var(--surface-alt);
    border-block-end: 1px solid var(--border);
  }

  .mp-wd {
    padding: 0.45rem 0.5rem;
    font-size: 0.78rem;
    font-weight: 700;
    color: var(--muted);
    text-align: center;
  }

  .mp-wd.is-weekend {
    color: var(--honey);
  }

  .mp-weeks {
    display: grid;
  }

  .mp-week-row {
    border-block-end: 1px solid var(--border);
  }

  .mp-week-row:last-child {
    border-block-end: none;
  }

  .mp-banner-layer {
    display: grid;
    grid-template-columns: repeat(7, minmax(0, 1fr));
    grid-auto-rows: minmax(1.35rem, auto);
    gap: 0.16rem 0;
    padding-block: 0.2rem;
    background: color-mix(in oklab, var(--surface-alt) 22%, var(--surface));
    border-block-end: 1px dashed color-mix(in oklab, var(--border) 65%, transparent);
  }

  .mp-banner-bar {
    margin-inline: 0.16rem;
    padding: 0.1rem 0.36rem;
    border-radius: 5px;
    border: 1px solid transparent;
    font: inherit;
    font-size: 0.72rem;
    font-weight: 600;
    text-align: start;
    cursor: pointer;
    display: flex;
    align-items: center;
    gap: 0.2rem;
    min-inline-size: 0;
    overflow: clip;
  }

  .mp-banner-bar.cont-before {
    margin-inline-start: 0;
    border-start-start-radius: 0;
    border-end-start-radius: 0;
  }

  .mp-banner-bar.cont-after {
    margin-inline-end: 0;
    border-start-end-radius: 0;
    border-end-end-radius: 0;
  }

  .mp-banner-bar.is-school {
    background: var(--event-bg);
    border-color: var(--event-border);
    color: var(--event-text);
  }

  .mp-banner-bar.is-family {
    background: color-mix(in oklab, var(--honey-soft) 84%, var(--surface));
    border-color: color-mix(in oklab, var(--honey) 42%, var(--border));
    color: var(--text);
  }

  .mp-banner-bar:hover,
  .mp-banner-bar:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: -1px;
  }

  .mp-bar-title {
    white-space: nowrap;
    overflow: clip;
    text-overflow: ellipsis;
  }

  .mp-day-cells {
    display: grid;
    grid-template-columns: repeat(7, minmax(0, 1fr));
  }

  .mp-cell {
    min-block-size: 5.5rem;
    padding: 0.32rem 0.36rem;
    border-inline-end: 1px solid var(--border);
    display: flex;
    flex-direction: column;
    gap: 0.22rem;
    min-inline-size: 0;
  }

  .mp-cell:last-child {
    border-inline-end: none;
  }

  .mp-cell.is-weekend {
    background: color-mix(in oklab, var(--surface-alt) 22%, var(--surface));
  }

  .mp-cell.is-outside {
    opacity: 0.48;
  }

  .mp-cell.is-today {
    background: color-mix(in srgb, var(--accent-soft) 40%, var(--surface));
  }

  .mp-cell.is-selected {
    box-shadow: inset 0 0 0 2px var(--accent);
  }

  .mp-cell-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.2rem;
  }

  .mp-day-num {
    border: 0;
    background: transparent;
    color: var(--text);
    font: inherit;
    font-size: 0.8rem;
    font-weight: 700;
    inline-size: 1.55rem;
    block-size: 1.55rem;
    border-radius: 999px;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    cursor: pointer;
    padding: 0;
  }

  .mp-cell.is-today .mp-day-num {
    background: var(--accent);
    color: #ffffff;
  }

  .mp-day-num:hover,
  .mp-day-num:focus-visible {
    background: var(--accent-soft);
    color: var(--accent);
  }

  .mp-cell.is-today .mp-day-num:hover,
  .mp-cell.is-today .mp-day-num:focus-visible {
    background: var(--accent);
    color: #ffffff;
  }

  .mp-cell-markers {
    display: inline-flex;
    align-items: center;
    gap: 0.18rem;
  }

  .mp-dot.is-lesson {
    inline-size: 0.42rem;
    block-size: 0.42rem;
    border-radius: 999px;
    background: var(--source-school);
  }

  .mp-marker {
    font-size: 0.64rem;
    font-weight: 700;
    padding: 0.04rem 0.26rem;
    border-radius: 999px;
  }

  .mp-marker.is-exam {
    background: var(--warn-soft);
    color: var(--warn);
  }

  .mp-marker.is-hw {
    background: var(--accent-soft);
    color: var(--accent);
  }

  .mp-cell-events {
    display: grid;
    gap: 0.16rem;
  }

  .mp-ev-pill {
    border: 1px solid transparent;
    border-radius: 5px;
    padding: 0.1rem 0.28rem;
    font: inherit;
    font-size: 0.7rem;
    text-align: start;
    cursor: pointer;
    display: flex;
    align-items: baseline;
    gap: 0.22rem;
    min-inline-size: 0;
    overflow: clip;
  }

  .mp-ev-pill.is-school {
    background: var(--event-bg);
    border-color: var(--event-border);
    color: var(--event-text);
  }

  .mp-ev-pill.is-family {
    background: color-mix(in oklab, var(--honey-soft) 78%, var(--surface));
    border-color: color-mix(in oklab, var(--honey) 38%, var(--border));
    color: var(--text);
  }

  .mp-ev-pill:hover,
  .mp-ev-pill:focus-visible {
    outline: 1.5px solid var(--accent);
  }

  .mp-ev-time {
    font-weight: 700;
    flex-shrink: 0;
    font-size: 0.66rem;
  }

  .mp-ev-title {
    white-space: nowrap;
    overflow: clip;
    text-overflow: ellipsis;
    font-weight: 600;
  }

  .mp-more-btn {
    border: 0;
    background: transparent;
    color: var(--accent);
    font: inherit;
    font-size: 0.68rem;
    font-weight: 700;
    padding: 0.05rem 0.15rem;
    text-align: start;
    cursor: pointer;
  }

  .mp-compact-count {
    display: none;
    align-self: flex-start;
    border: 1px solid color-mix(in oklab, var(--honey) 45%, var(--border));
    background: var(--honey-soft);
    color: var(--text);
    font: inherit;
    font-size: 0.68rem;
    font-weight: 700;
    border-radius: 999px;
    padding: 0.05rem 0.36rem;
    cursor: pointer;
  }

  @container cal-board (inline-size < 640px) {
    .mp-cell {
      min-block-size: 3.4rem;
      padding: 0.22rem;
    }

    .mp-cell-events,
    .mp-cell-markers {
      display: none;
    }

    .mp-compact-count {
      display: inline-flex;
    }
  }

  /* Selected day agenda */
  .mp-agenda {
    border: 1px solid var(--border);
    border-radius: 14px;
    padding: 0.9rem 1rem;
    background: color-mix(in oklab, var(--surface-alt) 28%, var(--surface));
    display: grid;
    gap: 0.75rem;
  }

  .mp-agenda-head {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 0.5rem;
  }

  .mp-agenda-title-group {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.45rem;
  }

  .mp-agenda-title-group h3 {
    margin: 0;
    font-size: 1rem;
  }

  .mp-agenda-weather {
    display: inline-flex;
    align-items: center;
    gap: 0.25rem;
    font-size: 0.78rem;
    font-weight: 600;
    color: var(--muted);
  }

  .mp-agenda-cols {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(min(100%, 240px), 1fr));
    gap: 0.75rem;
  }

  .mp-agenda-block {
    display: grid;
    gap: 0.4rem;
    align-content: start;
  }

  .mp-agenda-label {
    font-size: 0.74rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    color: var(--muted);
  }

  .mp-agenda-list {
    display: grid;
    gap: 0.35rem;
  }

  .mp-agenda-item {
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 0.45rem 0.6rem;
    background: var(--surface);
    color: var(--text);
    font: inherit;
    font-size: 0.84rem;
    text-align: start;
    cursor: pointer;
    display: grid;
    gap: 0.2rem;
    justify-items: start;
  }

  .mp-agenda-item.is-school {
    background: var(--event-bg);
    border-color: var(--event-border);
    color: var(--event-text);
  }

  .mp-agenda-item.is-family {
    background: color-mix(in oklab, var(--honey-soft) 68%, var(--surface));
    border-color: color-mix(in oklab, var(--honey) 40%, var(--border));
  }

  .mp-agenda-item:hover,
  .mp-agenda-item:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: -1px;
  }

  .mp-agenda-lessons {
    display: flex;
    flex-wrap: wrap;
    gap: 0.32rem;
  }

  .mp-lesson-chip {
    display: inline-flex;
    align-items: center;
    gap: 0.28rem;
    padding: 0.26rem 0.52rem;
    border-radius: 9px;
    border: 1px solid var(--border);
    background: var(--surface);
    color: var(--text);
    font: inherit;
    font-size: 0.78rem;
    cursor: pointer;
  }

  .mp-lesson-chip.is-changed {
    background: var(--warn-soft);
  }

  .mp-lesson-chip.is-cancelled {
    background: var(--danger-soft);
    text-decoration: line-through;
  }

  .mp-lesson-chip:hover,
  .mp-lesson-chip:focus-visible {
    border-color: var(--accent);
  }

  .mp-lesson-dot {
    font-size: 0.55rem;
    color: var(--accent);
  }

  .mp-task-row {
    padding: 0.42rem 0.58rem;
    border-radius: 10px;
    border: 1px solid var(--border);
    background: var(--surface);
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.35rem;
    font-size: 0.84rem;
  }
</style>
