<script lang="ts">
  import {
    WEEKDAYS_CS,
    addDaysIso,
    csWeekdayIndex,
    eventOverlapsPeriod,
    eventTimeLabel,
    eventTouchesDay,
    formatDayShort,
    formatTimeOnly,
    parseIsoDateOnly,
  } from "../lib/dates";
  import { mondayOfIso } from "../lib/search";
  import { dashboard } from "../lib/store.svelte";
  import type { Lesson, SchoolEvent, WeatherDaily } from "../lib/types";
  import { formatTemp } from "../lib/weather";
  import Icon from "./Icon.svelte";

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

  const data = $derived(dashboard.data);
  const todayIso = $derived(dashboard.todayIso);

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

  const currentWeekMonday = $derived.by(() => {
    const live = data?.timetable.lessons ?? [];
    const firstWithStart = live.find((l) => Boolean(l.start));
    return firstWithStart ? mondayOfIso(firstWithStart.start.slice(0, 10)) : mondayOfIso(todayIso);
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

  const availableWeeks = $derived.by(() => {
    const mondays = new Set<string>(lessonsByWeek.keys());
    mondays.add(currentWeekMonday);
    return [...mondays]
      .sort((a, b) => b.localeCompare(a))
      .map((monday) => {
        const weekLessons = lessonsByWeek.get(monday) ?? [];
        const notedCount = weekLessons.filter((l) => Boolean(l.note && l.note.trim())).length;
        return {
          monday,
          friday: addDaysIso(monday, 4),
          lessonCount: weekLessons.length,
          notedCount,
        };
      });
  });

  const activeWeekMonday = $derived.by(() => {
    if (selectedWeekMonday && availableWeeks.some((w) => w.monday === selectedWeekMonday)) {
      return selectedWeekMonday;
    }
    return currentWeekMonday;
  });

  const activeWeekIndex = $derived(
    availableWeeks.findIndex((w) => w.monday === activeWeekMonday),
  );
  const activeWeekMeta = $derived(availableWeeks[activeWeekIndex] ?? null);
  const lessons = $derived(lessonsByWeek.get(activeWeekMonday) ?? []);

  const weekDays = $derived.by(() =>
    Array.from({ length: 5 }, (_, idx) => addDaysIso(activeWeekMonday, idx)),
  );

  function selectOlderWeek(): void {
    if (activeWeekIndex >= 0 && activeWeekIndex + 1 < availableWeeks.length) {
      selectedWeekMonday = availableWeeks[activeWeekIndex + 1].monday;
    }
  }

  function selectNewerWeek(): void {
    if (activeWeekIndex > 0) {
      selectedWeekMonday = availableWeeks[activeWeekIndex - 1].monday;
    }
  }

  const weekEventsByDay = $derived.by(() => {
    const map = new Map<string, SchoolEvent[]>();
    const allEvents = data?.events ?? [];
    for (const dayIso of weekDays) {
      map.set(
        dayIso,
        allEvents
          .filter((ev) => eventTouchesDay(ev, dayIso))
          .toSorted((a, b) => a.start.localeCompare(b.start) || a.id.localeCompare(b.id)),
      );
    }
    return map;
  });

  const hasAnyWeekEvents = $derived([...weekEventsByDay.values()].some((arr) => arr.length > 0));

  const lessonGrid = $derived.by(() => {
    const map = new Map<string, Lesson[]>();
    for (const l of lessons) {
      if (!l.start) continue;
      const key = `${l.start.slice(0, 10)}|${formatTimeOnly(l.start)}`;
      const list = map.get(key) ?? [];
      list.push(l);
      map.set(key, list);
    }
    return map;
  });

  const visibleSlots = $derived.by(() => {
    const slots: Array<{ num: string; start: string; end: string }> = periods.map((p) => ({
      num: String(p.number),
      start: formatTimeOnly(p.start),
      end: formatTimeOnly(p.end),
    }));
    const known = new Set(slots.map((s) => s.start));
    const extras = new Map<string, string>();
    for (const l of lessons) {
      const s = formatTimeOnly(l.start);
      if (s !== "-" && !known.has(s)) {
        extras.set(s, formatTimeOnly(l.end));
      }
    }
    for (const [s, e] of extras.entries()) {
      slots.push({ num: "•", start: s, end: e });
    }
    slots.sort((a, b) => a.start.localeCompare(b.start));

    let lastUsed = slots.length - 1;
    while (lastUsed >= 0) {
      const slot = slots[lastUsed];
      const hasLesson = weekDays.some((d) => (lessonGrid.get(`${d}|${slot.start}`)?.length ?? 0) > 0);
      const hasEvent = weekDays.some((d) =>
        (weekEventsByDay.get(d) ?? []).some((ev) => eventOverlapsPeriod(ev, d, slot.start, slot.end)),
      );
      if (hasLesson || hasEvent) break;
      lastUsed -= 1;
    }
    return slots.slice(0, Math.max(1, lastUsed + 1));
  });

  const dailyWeatherMap = $derived.by(() => {
    const map = new Map<string, WeatherDaily>();
    for (const d of data?.weather?.open_meteo?.daily ?? []) {
      map.set(d.date, d);
    }
    return map;
  });

  function truncate(text: string, limit = 25): string {
    return text.length > limit ? `${text.slice(0, limit - 1)}…` : text;
  }
</script>

<section id="rozvrh" class="section-card" aria-labelledby="timetable-heading">
  <div class="section-head">
    <h2 id="timetable-heading">
      <Icon name="timetable" />
      {activeWeekMonday === currentWeekMonday ? "Rozvrh aktuálního týdne" : "Rozvrh týdne"}
    </h2>
    <div class="tt-week-nav">
      {#if availableWeeks.length > 1}
        <button
          type="button"
          class="btn-chip tt-nav-btn"
          disabled={activeWeekIndex < 0 || activeWeekIndex >= availableWeeks.length - 1}
          onclick={selectOlderWeek}
          aria-label="Starší týden"
          title="Starší týden"
        >‹</button>
        <label class="sr-only" for="tt-week-select">Vybrat týden rozvrhu</label>
        <select
          id="tt-week-select"
          class="tt-week-select"
          value={activeWeekMonday}
          onchange={(e) => {
            const val = e.currentTarget.value;
            selectedWeekMonday = val === currentWeekMonday ? null : val;
          }}
        >
          {#each availableWeeks as w (w.monday)}
            <option value={w.monday}>
              {formatDayShort(w.monday)} – {formatDayShort(w.friday)}{w.monday === currentWeekMonday ? " (aktuální)" : ""}{w.notedCount > 0 ? ` · ${w.notedCount} učiv` : ""}
            </option>
          {/each}
        </select>
        <button
          type="button"
          class="btn-chip tt-nav-btn"
          disabled={activeWeekIndex <= 0}
          onclick={selectNewerWeek}
          aria-label="Novější týden"
          title="Novější týden"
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
      {:else if weekDays.length >= 2}
        <span class="section-sub">{formatDayShort(weekDays[0])} – {formatDayShort(weekDays[4])}</span>
      {/if}
    </div>
  </div>

  {#if activeWeekMonday !== currentWeekMonday && activeWeekMeta}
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

  {#if lessons.length === 0}
    <p class="empty-state">Žádné hodiny v tomto týdnu.</p>
  {:else}
    <!-- svelte-ignore a11y_no_noninteractive_tabindex -->
    <div tabindex="0" role="region" aria-labelledby="timetable-heading" class="table-wrapper">
      <table class="timetable">
        <thead>
          <tr>
            <th scope="col" class="tt-corner">Hodina</th>
            {#each weekDays as dayIso}
              {@const d = parseIsoDateOnly(dayIso)}
              {@const dw = dailyWeatherMap.get(dayIso)}
              <th scope="col" class={dayIso === todayIso ? "is-today-col" : ""}>
                <div class="th-day">
                  {WEEKDAYS_CS[csWeekdayIndex(d)]}
                  <span class="th-date">{d.getDate()}.{d.getMonth() + 1}.</span>
                </div>
                {#if dw}
                  <div
                    class="tt-weather"
                    title="{dw.label ?? ''}: {formatTemp(dw.temp_min)} až {formatTemp(dw.temp_max)}{typeof dw.precip_prob === 'number' ? `, srážky ${Math.round(dw.precip_prob)}%` : ''}"
                  >
                    <Icon name={dw.icon ?? "cloudy"} size="sm" />
                    <span>{formatTemp(dw.temp_min)}/{formatTemp(dw.temp_max)}</span>
                    {#if typeof dw.precip_prob === "number" && dw.precip_prob >= 25}
                      <span class="tt-w-rain">{Math.round(dw.precip_prob)}%</span>
                    {/if}
                  </div>
                {/if}
              </th>
            {/each}
          </tr>
        </thead>
        <tbody>
          {#if hasAnyWeekEvents}
            <tr class="tt-events-row">
              <th scope="row" class="tt-period">
                <span class="tt-pnum">Akce</span>
                <span class="tt-ptime">události dne</span>
              </th>
              {#each weekDays as dayIso}
                {@const dayEvs = weekEventsByDay.get(dayIso) ?? []}
                {@const isToday = dayIso === todayIso}
                {#if dayEvs.length === 0}
                  <td class="tt-empty {isToday ? 'is-today-col' : ''}" data-day-label={formatDayShort(dayIso)}>
                    <span class="tt-dash" aria-hidden="true">—</span>
                  </td>
                {:else}
                  <td class={isToday ? "is-today-col" : ""} data-day-label={formatDayShort(dayIso)}>
                    {#each dayEvs as ev}
                      {@const links = data?.event_links[ev.id] ?? []}
                      <div class="tt-event-chip">
                        <div class="tt-event-head">
                          <span class="tt-event-time">{eventTimeLabel(ev)}</span>
                          {#if data?.base_url}
                            <a
                              class="tt-ext-link"
                              href="{data.base_url.replace(/\/$/, '')}/timetable/detail?event={ev.id}"
                              target="_blank"
                              rel="noopener noreferrer"
                              title="Otevřít detail v Edookitu"
                            >↗</a>
                          {/if}
                        </div>
                        <a
                          class="tt-event-title"
                          href="#event-{ev.id}"
                          onclick={() => onJumpToEvent(ev.id)}
                        >{ev.title}</a>
                        {#if links.length > 0}
                          <div class="tt-event-links">
                            {#each links as m}
                              {@const sd = parseIsoDateOnly(m.sent)}
                              <a
                                class="msg-link-chip"
                                href="#msg-{m.message_id}"
                                title="Zdrojová zpráva: {m.subject}"
                                onclick={() => onJumpToMessage(m.message_id)}
                              >
                                ✉ {truncate(m.subject)} ({sd.getDate()}.{sd.getMonth() + 1}.)
                              </a>
                            {/each}
                          </div>
                        {/if}
                      </div>
                    {/each}
                  </td>
                {/if}
              {/each}
            </tr>
          {/if}

          {#each visibleSlots as slot}
            <tr>
              <th scope="row" class="tt-period">
                <span class="tt-pnum">{slot.num}.</span>
                <span class="tt-ptime">{slot.start}–{slot.end}</span>
              </th>
              {#each weekDays as dayIso}
                {@const cellLessons = lessonGrid.get(`${dayIso}|${slot.start}`) ?? []}
                {@const cellEvents = (weekEventsByDay.get(dayIso) ?? []).filter((ev) =>
                  eventOverlapsPeriod(ev, dayIso, slot.start, slot.end),
                )}
                {@const isToday = dayIso === todayIso}
                {#if cellLessons.length === 0 && cellEvents.length === 0}
                  <td class="tt-empty {isToday ? 'is-today-col' : ''}" data-day-label={formatDayShort(dayIso)}>
                    <span class="tt-dash" aria-hidden="true">—</span>
                  </td>
                {:else}
                  <td class={isToday ? "is-today-col" : ""} data-day-label={formatDayShort(dayIso)}>
                    {#each cellEvents as ev}
                      {@const links = data?.event_links[ev.id] ?? []}
                      <div class="tt-event-overlay">
                        <div class="tt-event-head">
                          <span class="badge badge-event">Akce · {eventTimeLabel(ev)}</span>
                          {#if data?.base_url}
                            <a
                              class="tt-ext-link"
                              href="{data.base_url.replace(/\/$/, '')}/timetable/detail?event={ev.id}"
                              target="_blank"
                              rel="noopener noreferrer"
                              title="Otevřít v Edookitu"
                            >↗</a>
                          {/if}
                        </div>
                        <a
                          class="tt-event-title"
                          href="#event-{ev.id}"
                          onclick={() => onJumpToEvent(ev.id)}
                        >{ev.title}</a>
                        {#if links.length > 0}
                          <div class="tt-event-links">
                            {#each links as m}
                              {@const sd = parseIsoDateOnly(m.sent)}
                              <a
                                class="msg-link-chip"
                                href="#msg-{m.message_id}"
                                title="Zdrojová zpráva: {m.subject}"
                                onclick={() => onJumpToMessage(m.message_id)}
                              >
                                ✉ {truncate(m.subject)} ({sd.getDate()}.{sd.getMonth() + 1}.)
                              </a>
                            {/each}
                          </div>
                        {/if}
                      </div>
                    {/each}

                    {#each cellLessons as lesson}
                      <div
                        class="tt-lesson {lesson.is_cancelled ? 'is-cancelled' : lesson.is_changed ? 'is-changed' : ''}"
                        title={lesson.subject}
                      >
                        <div class="tt-top">
                          <strong>{lesson.subject}</strong>
                          {#if lesson.room}
                            <span class="tt-room">{lesson.room}</span>
                          {/if}
                          {#if lesson.is_cancelled}
                            <span class="badge badge-danger">Zrušeno</span>
                          {:else if lesson.is_changed}
                            <span class="badge badge-warn">Změna</span>
                          {/if}
                        </div>
                        {#if lesson.note}
                          <div class="tt-note">{lesson.note}</div>
                        {/if}
                      </div>
                    {/each}
                  </td>
                {/if}
              {/each}
            </tr>
          {/each}
        </tbody>
      </table>
    </div>
  {/if}
</section>

<style>
  .timetable {
    inline-size: 100%;
    border-collapse: separate;
    border-spacing: 0;
    font-size: 0.86rem;
  }

  .timetable th,
  .timetable td {
    padding: 0.55rem 0.65rem;
    border-block-end: 1px solid var(--border);
    border-inline-end: 1px solid var(--border);
    vertical-align: top;
    text-align: start;
  }

  .timetable thead th {
    position: sticky;
    inset-block-start: 0;
    z-index: 2;
    background: var(--surface-alt);
    font-weight: 700;
  }

  .timetable tbody th.tt-period {
    position: sticky;
    inset-inline-start: 0;
    z-index: 1;
    background: var(--surface);
    white-space: nowrap;
    min-inline-size: 6.2rem;
  }

  .tt-pnum {
    display: block;
    font-weight: 700;
  }

  .tt-ptime,
  .th-date {
    font-size: 0.76rem;
    font-weight: 500;
    color: var(--muted);
  }

  .th-day {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    gap: 0.3rem;
  }

  .tt-weather {
    margin-block-start: 0.25rem;
    display: inline-flex;
    align-items: center;
    gap: 0.28rem;
    padding: 0.14rem 0.42rem;
    border-radius: 999px;
    background: var(--surface);
    border: 1px solid var(--border);
    font-size: 0.74rem;
    font-weight: 600;
  }

  .tt-w-rain {
    color: var(--ic-rain);
  }

  .timetable .is-today-col {
    background: color-mix(in srgb, var(--accent-soft) 50%, var(--surface));
  }

  .timetable thead .is-today-col {
    background: var(--accent-soft);
    color: var(--accent);
  }

  .tt-events-row td {
    background: color-mix(in srgb, var(--event-bg) 35%, var(--surface));
  }

  .tt-events-row td.tt-empty {
    background: transparent;
  }

  .tt-event-chip,
  .tt-event-overlay {
    padding: 0.38rem 0.48rem;
    border-radius: 8px;
    background: var(--event-bg);
    border: 1px solid var(--event-border);
    color: var(--event-text);
    display: grid;
    gap: 0.2rem;
  }

  .tt-event-chip + .tt-event-chip,
  .tt-event-overlay + .tt-event-overlay,
  .tt-event-overlay + .tt-lesson {
    margin-block-start: 0.35rem;
  }

  .tt-event-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.35rem;
  }

  .tt-event-time {
    font-size: 0.74rem;
    font-weight: 700;
  }

  .tt-event-title {
    font-size: 0.82rem;
    font-weight: 700;
    color: inherit;
    text-decoration: none;
    line-height: 1.25;
  }

  .tt-event-title:hover {
    text-decoration: underline;
  }

  .tt-ext-link {
    font-size: 0.76rem;
    font-weight: 600;
    color: var(--accent);
    text-decoration: none;
  }

  .tt-event-links {
    display: flex;
    flex-wrap: wrap;
    gap: 0.3rem;
  }

  .tt-lesson {
    display: grid;
    gap: 0.15rem;
  }

  .tt-lesson.is-changed {
    background: var(--warn-soft);
    padding: 0.25rem 0.35rem;
    border-radius: 6px;
  }

  .tt-lesson.is-cancelled {
    background: var(--danger-soft);
    padding: 0.25rem 0.35rem;
    border-radius: 6px;
    text-decoration: line-through;
  }

  .tt-room {
    font-size: 0.76rem;
    color: var(--muted);
  }

  .tt-note {
    font-size: 0.77rem;
    color: var(--text);
    opacity: 0.9;
    line-height: 1.35;
    margin-block-start: 0.2rem;
    padding-inline-start: 0.44rem;
    border-inline-start: 2px solid var(--accent);
  }

  .tt-week-nav {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.35rem;
  }

  .tt-nav-btn {
    padding-inline: 0.58rem;
    font-size: 0.95rem;
    line-height: 1.1;
  }

  .tt-nav-btn:disabled {
    opacity: 0.45;
    cursor: default;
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

  .tt-history-banner {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 0.5rem;
    margin-block-end: 0.85rem;
    padding: 0.55rem 0.8rem;
    border-radius: 12px;
    background: color-mix(in oklab, var(--accent-soft) 55%, var(--surface));
    border: 1px solid color-mix(in oklab, var(--accent) 30%, var(--border));
    font-size: 0.84rem;
  }

  .tt-dash {
    color: var(--muted);
  }

  @container (width < 680px) {
    .timetable,
    .timetable thead,
    .timetable tbody,
    .timetable tr,
    .timetable th,
    .timetable td {
      display: block;
    }

    .timetable thead {
      display: none;
    }

    .timetable tbody tr {
      border-block-end: 2px solid var(--border);
    }

    .timetable tbody th.tt-period {
      position: sticky;
      inset-block-start: 0;
      z-index: 2;
      background: var(--surface-alt);
      display: flex;
      gap: 0.5rem;
      align-items: baseline;
    }

    .timetable td {
      display: flex;
      flex-direction: column;
      gap: 0.35rem;
      border-inline-end: none;
    }

    .timetable td.tt-empty {
      display: none;
    }

    .timetable td::before {
      content: attr(data-day-label) ":";
      font-weight: 700;
      color: var(--muted);
    }
  }
</style>
