<script lang="ts">
  import {
    WEEKDAYS_CS,
    addDaysIso,
    csWeekdayIndex,
    formatDateTimeCs,
    formatDayShort,
    formatTimeOnly,
    parseIsoDateOnly,
  } from "../lib/dates";
  import { extractSnippet, matchesQuery, mondayOfIso } from "../lib/search";
  import { dashboard } from "../lib/store.svelte";
  import type { FamilyEvent, Lesson, MessageSummary, SchoolEvent } from "../lib/types";
  import Icon from "./Icon.svelte";

  interface Props {
    onJumpToMessage: (messageId: number) => void;
    onJumpToEvent: (eventId: string) => void;
    onJumpToWeek: (weekMondayIso: string) => void;
  }

  let { onJumpToMessage, onJumpToEvent, onJumpToWeek }: Props = $props();

  type ScopeMode = "lessons" | "all" | "messages" | "events";
  type LessonGrouping = "day" | "subject";

  let query = $state("");
  let scope = $state<ScopeMode>("lessons");
  let dateFrom = $state("");
  let dateTo = $state("");
  let subjectFilter = $state("");
  let onlyWithNotes = $state(true);
  let lessonGrouping = $state<LessonGrouping>("day");
  let activePreset = $state<"7" | "14" | "30" | "year" | "all" | "custom">("all");
  let allLimit = $state(60);

  const data = $derived(dashboard.data);
  const todayIso = $derived(dashboard.todayIso);

  const allLessons = $derived(
    data?.timetable_history?.lessons?.length
      ? data.timetable_history.lessons
      : (data?.timetable.lessons ?? []),
  );
  const inbox = $derived(data?.inbox ?? []);
  const messagesMap = $derived(data?.messages ?? {});
  const events = $derived(data?.events ?? []);
  const familyEvents = $derived(data?.family_calendar?.events ?? []);
  const retentionDays = $derived(data?.timetable_history?.retention_days ?? 730);

  const stats = $derived.by(() => {
    const weeks = new Set<string>();
    let notedLessons = 0;
    let minDay: string | null = null;
    let maxDay: string | null = null;
    for (const l of allLessons) {
      if (!l.start) continue;
      const day = l.start.slice(0, 10);
      weeks.add(mondayOfIso(day));
      if (l.note && l.note.trim()) notedLessons += 1;
      if (minDay === null || day < minDay) minDay = day;
      if (maxDay === null || day > maxDay) maxDay = day;
    }
    return {
      weeksCount: weeks.size,
      totalLessons: allLessons.length,
      notedLessons,
      minDay,
      maxDay,
      messagesCount: inbox.length,
      fullMessagesCount: Object.keys(messagesMap).length,
      eventsCount: events.length,
      familyEventsCount: familyEvents.length,
    };
  });

  const subjectOptions = $derived.by(() => {
    const set = new Set<string>();
    for (const l of allLessons) {
      if (l.subject) set.add(l.subject);
    }
    return [...set].sort((a, b) => a.localeCompare(b, "cs"));
  });

  const filteredLessons = $derived.by(() => {
    return allLessons
      .filter((l) => {
        if (!l.start) return false;
        const day = l.start.slice(0, 10);
        if (dateFrom && day < dateFrom) return false;
        if (dateTo && day > dateTo) return false;
        if (subjectFilter && l.subject !== subjectFilter) return false;
        if (onlyWithNotes && !(l.note && l.note.trim())) return false;
        return matchesQuery(query, [l.subject, l.note, l.teacher, l.room, l.group, l.code, day]);
      })
      .toSorted((a, b) => b.start.localeCompare(a.start));
  });

  const lessonsByDay = $derived.by(() => {
    const map = new Map<string, Lesson[]>();
    for (const l of filteredLessons) {
      const day = l.start.slice(0, 10);
      const list = map.get(day) ?? [];
      list.push(l);
      map.set(day, list);
    }
    return [...map.entries()]
      .sort(([a], [b]) => b.localeCompare(a))
      .map(([day, list]) => ({
        day,
        monday: mondayOfIso(day),
        lessons: list.toSorted((a, b) => a.start.localeCompare(b.start)),
      }));
  });

  const lessonsBySubject = $derived.by(() => {
    const map = new Map<string, Lesson[]>();
    for (const l of filteredLessons) {
      const subj = l.subject || "Předmět";
      const list = map.get(subj) ?? [];
      list.push(l);
      map.set(subj, list);
    }
    return [...map.entries()]
      .sort(([a], [b]) => a.localeCompare(b, "cs"))
      .map(([subject, list]) => ({
        subject,
        lessons: list.toSorted((a, b) => b.start.localeCompare(a.start)),
      }));
  });

  const filteredMessages = $derived.by(() => {
    return inbox
      .filter((msg) => {
        const day = (msg.sent || "").slice(0, 10);
        if (dateFrom && day && day < dateFrom) return false;
        if (dateTo && day && day > dateTo) return false;
        const detail = messagesMap[String(msg.id)];
        return matchesQuery(query, [
          msg.subject,
          msg.sender,
          detail?.recipients ?? "",
          msg.preview,
          detail?.body_text ?? "",
          day,
        ]);
      })
      .toSorted((a, b) => b.sent.localeCompare(a.sent));
  });

  type ArchiveEvent =
    | { kind: "school"; event: SchoolEvent }
    | { kind: "family"; event: FamilyEvent };

  const filteredEvents = $derived.by(() => {
    const linksMap = data?.event_links ?? {};
    const combined: ArchiveEvent[] = [
      ...events.map((event) => ({ kind: "school" as const, event })),
      ...familyEvents.map((event) => ({ kind: "family" as const, event })),
    ];
    return combined
      .filter((item) => {
        const ev = item.event;
        const sDay = ev.start.slice(0, 10);
        const eDay = (ev.end || ev.start).slice(0, 10);
        if (dateFrom && eDay < dateFrom) return false;
        if (dateTo && sDay > dateTo) return false;
        if (item.kind === "school") {
          const linkedSubjects = (linksMap[item.event.id] ?? []).map((m) => m.subject);
          return matchesQuery(query, [
            item.event.title,
            item.event.description,
            item.event.created_by,
            sDay,
            ...linkedSubjects,
          ]);
        }
        return matchesQuery(query, [
          ev.title,
          ev.description,
          item.event.location,
          item.event.calendar_name,
          sDay,
        ]);
      })
      .toSorted((a, b) => b.event.start.localeCompare(a.event.start));
  });

  type UnifiedResult =
    | { kind: "lesson"; sortKey: string; lesson: Lesson }
    | { kind: "message"; sortKey: string; message: MessageSummary; bodyText: string }
    | { kind: "event"; sortKey: string; item: ArchiveEvent };

  const unifiedResults = $derived.by(() => {
    const items: UnifiedResult[] = [];
    for (const lesson of filteredLessons) {
      items.push({ kind: "lesson", sortKey: lesson.start, lesson });
    }
    for (const message of filteredMessages) {
      const bodyText = messagesMap[String(message.id)]?.body_text ?? message.preview ?? "";
      items.push({ kind: "message", sortKey: message.sent, message, bodyText });
    }
    for (const item of filteredEvents) {
      items.push({ kind: "event", sortKey: item.event.start, item });
    }
    items.sort((a, b) => b.sortKey.localeCompare(a.sortKey));
    return items;
  });

  function applyPreset(preset: "7" | "14" | "30" | "year" | "all"): void {
    activePreset = preset;
    dateTo = "";
    if (preset === "all") {
      dateFrom = "";
      return;
    }
    if (preset === "year") {
      const today = parseIsoDateOnly(todayIso);
      const startYear = today.getMonth() >= 8 ? today.getFullYear() : today.getFullYear() - 1;
      dateFrom = `${startYear}-09-01`;
      return;
    }
    const days = Number(preset);
    dateFrom = addDaysIso(todayIso, -(days - 1));
  }

  function formatDayHeading(iso: string): string {
    const d = parseIsoDateOnly(iso);
    const wd = WEEKDAYS_CS[csWeekdayIndex(d)];
    return `${wd} ${d.getDate()}.${d.getMonth() + 1}.${d.getFullYear()}`;
  }
</script>

<section id="archiv" class="section-card" aria-labelledby="archive-heading">
  <div class="section-head">
    <h2 id="archive-heading"><Icon name="archive" /> Archiv výuky, zpráv a akcí</h2>
    <div class="section-head-right">
      <span class="section-sub">
        {retentionDays === 0 ? "Neomezené uchovávání" : `Uchovávání ${retentionDays} dní`}
      </span>
      <span class="source-pill"><span class="source-dot" aria-hidden="true"></span> Lokální archiv</span>
    </div>
  </div>

  <div class="arch-stats">
    <div class="arch-stat-pill">
      <strong>{stats.weeksCount}</strong> týdnů · <strong>{stats.notedLessons}</strong> záznamů učiva
      {#if stats.minDay && stats.maxDay}
        <span class="muted">({formatDayShort(stats.minDay)} – {formatDayShort(stats.maxDay)})</span>
      {/if}
    </div>
    <div class="arch-stat-pill">
      <strong>{stats.messagesCount}</strong> zpráv <span class="muted">({stats.fullMessagesCount} s plným textem)</span>
    </div>
    <div class="arch-stat-pill">
      <strong>{stats.eventsCount}</strong> školních akcí{#if stats.familyEventsCount > 0} · <strong>{stats.familyEventsCount}</strong> rodinných{/if}
    </div>
  </div>

  <div class="arch-controls">
    <div class="arch-search-row">
      <div class="arch-search-wrap">
        <Icon name="search" size="xs" />
        <label class="sr-only" for="arch-query">Hledat v archivu</label>
        <input
          id="arch-query"
          type="search"
          class="arch-search"
          bind:value={query}
          placeholder="Hledat učivo, předmět, zprávu nebo akci (i bez diakritiky)…"
        />
      </div>

      <div class="arch-chip-group" role="group" aria-label="Rozsah archivu">
        <button
          type="button"
          class="arch-chip {scope === 'lessons' ? 'is-active' : ''}"
          aria-pressed={scope === "lessons"}
          onclick={() => (scope = "lessons")}
        >Probrané učivo ({filteredLessons.length})</button>
        <button
          type="button"
          class="arch-chip {scope === 'all' ? 'is-active' : ''}"
          aria-pressed={scope === "all"}
          onclick={() => (scope = "all")}
        >Vše ({unifiedResults.length})</button>
        <button
          type="button"
          class="arch-chip {scope === 'messages' ? 'is-active' : ''}"
          aria-pressed={scope === "messages"}
          onclick={() => (scope = "messages")}
        >Zprávy ({filteredMessages.length})</button>
        <button
          type="button"
          class="arch-chip {scope === 'events' ? 'is-active' : ''}"
          aria-pressed={scope === "events"}
          onclick={() => (scope = "events")}
        >Akce ({filteredEvents.length})</button>
      </div>
    </div>

    <div class="arch-filter-row">
      <div class="arch-chip-group" role="group" aria-label="Rychlé časové filtry">
        <button
          type="button"
          class="arch-chip {activePreset === '7' ? 'is-active' : ''}"
          onclick={() => applyPreset("7")}
        >7 dní</button>
        <button
          type="button"
          class="arch-chip {activePreset === '14' ? 'is-active' : ''}"
          onclick={() => applyPreset("14")}
        >14 dní</button>
        <button
          type="button"
          class="arch-chip {activePreset === '30' ? 'is-active' : ''}"
          onclick={() => applyPreset("30")}
        >30 dní</button>
        <button
          type="button"
          class="arch-chip {activePreset === 'year' ? 'is-active' : ''}"
          onclick={() => applyPreset("year")}
        >Školní rok</button>
        <button
          type="button"
          class="arch-chip {activePreset === 'all' ? 'is-active' : ''}"
          onclick={() => applyPreset("all")}
        >Vše</button>
      </div>

      <div class="arch-dates">
        <label class="arch-date-label">
          <span>Od</span>
          <input
            type="date"
            class="arch-date-input"
            bind:value={dateFrom}
            oninput={() => (activePreset = "custom")}
          />
        </label>
        <label class="arch-date-label">
          <span>Do</span>
          <input
            type="date"
            class="arch-date-input"
            bind:value={dateTo}
            oninput={() => (activePreset = "custom")}
          />
        </label>
      </div>
    </div>

    {#if scope === "lessons" || scope === "all"}
      <div class="arch-lesson-opts">
        <label class="arch-select-wrap">
          <span class="muted">Předmět:</span>
          <select class="arch-select" bind:value={subjectFilter}>
            <option value="">Všechny předměty</option>
            {#each subjectOptions as subj}
              <option value={subj}>{subj}</option>
            {/each}
          </select>
        </label>

        <label class="arch-checkbox">
          <input type="checkbox" bind:checked={onlyWithNotes} />
          <span>Jen hodiny s učivem</span>
        </label>

        {#if scope === "lessons"}
          <div class="arch-chip-group" role="group" aria-label="Seskupení hodin">
            <button
              type="button"
              class="arch-chip {lessonGrouping === 'day' ? 'is-active' : ''}"
              aria-pressed={lessonGrouping === "day"}
              onclick={() => (lessonGrouping = "day")}
            >Podle dnů</button>
            <button
              type="button"
              class="arch-chip {lessonGrouping === 'subject' ? 'is-active' : ''}"
              aria-pressed={lessonGrouping === "subject"}
              onclick={() => (lessonGrouping = "subject")}
            >Podle předmětů</button>
          </div>
        {/if}
      </div>
    {/if}
  </div>

  {#if scope === "lessons"}
    {#if filteredLessons.length === 0}
      <p class="empty-state">
        {stats.totalLessons === 0
          ? "V archivu zatím nejsou žádné hodiny. Spusťte make sync nebo make backfill."
          : "Žádná hodina neodpovídá zvoleným filtrům."}
      </p>
    {:else if lessonGrouping === "day"}
      <div class="arch-groups">
        {#each lessonsByDay.slice(0, allLimit) as group (group.day)}
          <article class="arch-group-card">
            <header class="arch-group-head">
              <h3>{formatDayHeading(group.day)}</h3>
              <button
                type="button"
                class="btn-chip"
                onclick={() => onJumpToWeek(group.monday)}
              >
                Týden v rozvrhu →
              </button>
            </header>
            <ul class="arch-lesson-list">
              {#each group.lessons as lesson}
                <li class="arch-lesson-row">
                  <span class="arch-time">{formatTimeOnly(lesson.start)}–{formatTimeOnly(lesson.end)}</span>
                  <div class="arch-lesson-body">
                    <div class="arch-lesson-title">
                      <strong>{lesson.subject}</strong>
                      {#if lesson.teacher}
                        <span class="muted">· {lesson.teacher}</span>
                      {/if}
                      {#if lesson.room}
                        <span class="badge badge-muted">{lesson.room}</span>
                      {/if}
                    </div>
                    {#if lesson.note}
                      <p class="arch-note">{lesson.note}</p>
                    {/if}
                  </div>
                </li>
              {/each}
            </ul>
          </article>
        {/each}
      </div>
      {#if lessonsByDay.length > allLimit}
        <div class="arch-more">
          <button type="button" class="btn-chip" onclick={() => (allLimit += 60)}>
            Zobrazit více dnů ({allLimit} z {lessonsByDay.length})
          </button>
        </div>
      {/if}
    {:else}
      <div class="arch-groups">
        {#each lessonsBySubject as group (group.subject)}
          <article class="arch-group-card">
            <header class="arch-group-head">
              <h3>{group.subject}</h3>
              <span class="badge badge-accent">{group.lessons.length} hod.</span>
            </header>
            <ul class="arch-lesson-list">
              {#each group.lessons as lesson}
                {@const dayIso = lesson.start.slice(0, 10)}
                <li class="arch-lesson-row">
                  <span class="arch-time">
                    {formatDayShort(dayIso)} · {formatTimeOnly(lesson.start)}
                  </span>
                  <div class="arch-lesson-body">
                    {#if lesson.note}
                      <p class="arch-note">{lesson.note}</p>
                    {:else}
                      <p class="muted">Bez záznamu učiva</p>
                    {/if}
                  </div>
                  <button
                    type="button"
                    class="btn-chip arch-mini-btn"
                    onclick={() => onJumpToWeek(mondayOfIso(dayIso))}
                  >
                    Týden
                  </button>
                </li>
              {/each}
            </ul>
          </article>
        {/each}
      </div>
    {/if}
  {:else if scope === "messages"}
    {#if filteredMessages.length === 0}
      <p class="empty-state">Žádná zpráva neodpovídá hledání.</p>
    {:else}
      <div class="item-list">
        {#each filteredMessages.slice(0, allLimit) as msg (msg.id)}
          {@const detail = messagesMap[String(msg.id)]}
          <article class="item-row arch-result-row">
            <div class="item-meta">
              <span class="badge badge-ok">Zpráva</span>
              {#if msg.archived}
                <span class="badge badge-muted">Archiv</span>
              {/if}
              {#if msg.unread}
                <span class="badge badge-danger">Nepřečteno</span>
              {/if}
              <span class="muted">{msg.sender} · {formatDateTimeCs(msg.sent)}</span>
            </div>
            <h3 class="item-title">{msg.subject || "(bez předmětu)"}</h3>
            <p class="item-desc">
              {extractSnippet(detail?.body_text || msg.preview || "", query)}
            </p>
            <div class="item-links">
              <button
                type="button"
                class="btn-chip"
                onclick={() => onJumpToMessage(msg.id)}
              >
                Otevřít zprávu →
              </button>
            </div>
          </article>
        {/each}
      </div>
      {#if filteredMessages.length > allLimit}
        <div class="arch-more">
          <button type="button" class="btn-chip" onclick={() => (allLimit += 60)}>
            Zobrazit více ({allLimit} z {filteredMessages.length})
          </button>
        </div>
      {/if}
    {/if}
  {:else if scope === "events"}
    {#if filteredEvents.length === 0}
      <p class="empty-state">Žádná akce neodpovídá hledání.</p>
    {:else}
      <div class="item-list">
        {#each filteredEvents.slice(0, allLimit) as item (item.event.id)}
          {@const ev = item.event}
          <article class="item-row arch-result-row">
            <div class="item-meta">
              {#if item.kind === "family"}
                <span class="badge badge-family">{item.event.calendar_name || dashboard.familyCalendarName}</span>
              {:else}
                <span class="badge badge-event">Akce</span>
              {/if}
              <span class="muted">{formatDateTimeCs(ev.start)}</span>
            </div>
            <h3 class="item-title">{ev.title}</h3>
            {#if item.kind === "family" && item.event.location}
              <p class="item-foot">{item.event.location}</p>
            {/if}
            {#if ev.description}
              <p class="item-desc">{extractSnippet(ev.description, query)}</p>
            {/if}
            <div class="item-links">
              <button
                type="button"
                class="btn-chip"
                onclick={() => onJumpToEvent(ev.id)}
              >
                Otevřít akci →
              </button>
            </div>
          </article>
        {/each}
      </div>
      {#if filteredEvents.length > allLimit}
        <div class="arch-more">
          <button type="button" class="btn-chip" onclick={() => (allLimit += 60)}>
            Zobrazit více ({allLimit} z {filteredEvents.length})
          </button>
        </div>
      {/if}
    {/if}
  {:else}
    {#if unifiedResults.length === 0}
      <p class="empty-state">Žádný záznam v archivu neodpovídá hledání.</p>
    {:else}
      <div class="item-list">
        {#each unifiedResults.slice(0, allLimit) as item}
          {#if item.kind === "lesson"}
            {@const dayIso = item.lesson.start.slice(0, 10)}
            <article class="item-row arch-result-row">
              <div class="item-meta">
                <span class="badge badge-accent">Výuka</span>
                <span class="muted">{formatDayShort(dayIso)} · {formatTimeOnly(item.lesson.start)}–{formatTimeOnly(item.lesson.end)}</span>
                {#if item.lesson.teacher}
                  <span class="muted">· {item.lesson.teacher}</span>
                {/if}
              </div>
              <h3 class="item-title">{item.lesson.subject}</h3>
              {#if item.lesson.note}
                <p class="item-desc">{item.lesson.note}</p>
              {/if}
              <div class="item-links">
                <button
                  type="button"
                  class="btn-chip"
                  onclick={() => onJumpToWeek(mondayOfIso(dayIso))}
                >
                  Týden v rozvrhu →
                </button>
              </div>
            </article>
          {:else if item.kind === "message"}
            <article class="item-row arch-result-row">
              <div class="item-meta">
                <span class="badge badge-ok">Zpráva</span>
                {#if item.message.archived}
                  <span class="badge badge-muted">Archiv</span>
                {/if}
                <span class="muted">{item.message.sender} · {formatDateTimeCs(item.message.sent)}</span>
              </div>
              <h3 class="item-title">{item.message.subject || "(bez předmětu)"}</h3>
              <p class="item-desc">{extractSnippet(item.bodyText, query)}</p>
              <div class="item-links">
                <button
                  type="button"
                  class="btn-chip"
                  onclick={() => onJumpToMessage(item.message.id)}
                >
                  Otevřít zprávu →
                </button>
              </div>
            </article>
          {:else}
            {@const ev = item.item.event}
            <article class="item-row arch-result-row">
              <div class="item-meta">
                {#if item.item.kind === "family"}
                  <span class="badge badge-family">{item.item.event.calendar_name || dashboard.familyCalendarName}</span>
                {:else}
                  <span class="badge badge-event">Akce</span>
                {/if}
                <span class="muted">{formatDateTimeCs(ev.start)}</span>
              </div>
              <h3 class="item-title">{ev.title}</h3>
              {#if item.item.kind === "family" && item.item.event.location}
                <p class="item-foot">{item.item.event.location}</p>
              {/if}
              {#if ev.description}
                <p class="item-desc">{extractSnippet(ev.description, query)}</p>
              {/if}
              <div class="item-links">
                <button
                  type="button"
                  class="btn-chip"
                  onclick={() => onJumpToEvent(ev.id)}
                >
                  Otevřít akci →
                </button>
              </div>
            </article>
          {/if}
        {/each}
      </div>
      {#if unifiedResults.length > allLimit}
        <div class="arch-more">
          <button type="button" class="btn-chip" onclick={() => (allLimit += 60)}>
            Zobrazit více ({allLimit} z {unifiedResults.length})
          </button>
        </div>
      {/if}
    {/if}
  {/if}
</section>

<style>
  .arch-stats {
    display: flex;
    flex-wrap: wrap;
    gap: 0.5rem;
    margin-block-end: 0.9rem;
  }

  .arch-stat-pill {
    padding: 0.35rem 0.72rem;
    border-radius: 10px;
    background: color-mix(in oklab, var(--surface-alt) 58%, var(--surface));
    border: 1px solid var(--border);
    font-size: 0.83rem;
  }

  .arch-controls {
    display: grid;
    gap: 0.65rem;
    margin-block-end: 1rem;
    padding: 0.8rem 0.9rem;
    border-radius: 13px;
    background: color-mix(in oklab, var(--surface-alt) 35%, var(--surface));
    border: 1px solid var(--border);
  }

  .arch-search-row,
  .arch-filter-row,
  .arch-lesson-opts {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.55rem 0.85rem;
  }

  .arch-search-wrap {
    flex: 1 1 250px;
    min-inline-size: 0;
    display: flex;
    align-items: center;
    gap: 0.45rem;
    padding: 0.1rem 0.65rem;
    border-radius: 9px;
    border: 1px solid var(--border);
    background: var(--surface);
  }

  .arch-search {
    flex: 1 1 auto;
    min-inline-size: 0;
    border: 0;
    background: transparent;
    color: var(--text);
    font: inherit;
    font-size: 0.9rem;
    padding-block: 0.38rem;
  }

  .arch-search:focus {
    outline: none;
  }

  .arch-search-wrap:focus-within {
    border-color: var(--accent);
    outline: 2px solid color-mix(in oklab, var(--accent) 25%, transparent);
  }

  .arch-chip-group {
    display: flex;
    flex-wrap: wrap;
    gap: 0.32rem;
  }

  .arch-chip {
    padding: 0.34rem 0.68rem;
    border-radius: 8px;
    border: 1px solid var(--border);
    background: var(--surface);
    color: var(--text);
    font: inherit;
    font-size: 0.8rem;
    font-weight: 600;
    cursor: pointer;
  }

  .arch-chip.is-active {
    background: var(--accent);
    border-color: var(--accent);
    color: #ffffff;
  }

  .arch-dates {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.5rem;
    margin-inline-start: auto;
  }

  .arch-date-label {
    display: inline-flex;
    align-items: center;
    gap: 0.32rem;
    font-size: 0.8rem;
    color: var(--muted);
  }

  .arch-date-input,
  .arch-select {
    padding: 0.3rem 0.52rem;
    border-radius: 8px;
    border: 1px solid var(--border);
    background: var(--surface);
    color: var(--text);
    font: inherit;
    font-size: 0.82rem;
  }

  .arch-select-wrap {
    display: inline-flex;
    align-items: center;
    gap: 0.4rem;
    font-size: 0.84rem;
  }

  .arch-checkbox {
    display: inline-flex;
    align-items: center;
    gap: 0.38rem;
    font-size: 0.84rem;
    font-weight: 600;
    cursor: pointer;
  }

  .arch-groups {
    display: grid;
    gap: 0.8rem;
  }

  .arch-group-card {
    border: 1px solid var(--border);
    border-radius: 13px;
    padding: 0.82rem 0.95rem;
    background: color-mix(in oklab, var(--surface-alt) 25%, var(--surface));
    content-visibility: auto;
    contain-intrinsic-size: auto 150px;
  }

  .arch-group-head {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 0.5rem;
    margin-block-end: 0.55rem;
  }

  .arch-group-head h3 {
    margin: 0;
    font-size: 0.98rem;
  }

  .arch-lesson-list {
    list-style: none;
    margin: 0;
    padding: 0;
    display: grid;
    gap: 0.45rem;
  }

  .arch-lesson-row {
    display: grid;
    grid-template-columns: auto 1fr auto;
    align-items: start;
    gap: 0.45rem 0.75rem;
    padding-block: 0.38rem;
    border-block-start: 1px solid color-mix(in oklab, var(--border) 65%, transparent);
  }

  .arch-lesson-row:first-child {
    border-block-start: 0;
    padding-block-start: 0;
  }

  .arch-time {
    font-size: 0.78rem;
    font-weight: 600;
    color: var(--muted);
    white-space: nowrap;
    padding-block-start: 0.1rem;
  }

  .arch-lesson-body {
    min-inline-size: 0;
  }

  .arch-lesson-title {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.35rem;
    font-size: 0.9rem;
  }

  .arch-note {
    margin: 0.18rem 0 0;
    font-size: 0.86rem;
    line-height: 1.4;
    padding-inline-start: 0.45rem;
    border-inline-start: 2px solid var(--accent);
  }

  .arch-mini-btn {
    padding: 0.22rem 0.55rem;
    font-size: 0.76rem;
  }

  .arch-result-row {
    content-visibility: auto;
    contain-intrinsic-size: auto 96px;
  }

  .arch-more {
    display: flex;
    justify-content: center;
    margin-block-start: 0.9rem;
  }
</style>
