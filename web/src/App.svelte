<script lang="ts">
  import { onMount, tick } from "svelte";
  import ArchivePanel from "./components/ArchivePanel.svelte";
  import EventsPanel from "./components/EventsPanel.svelte";
  import GradesPanel from "./components/GradesPanel.svelte";
  import HeaderBanner from "./components/HeaderBanner.svelte";
  import IconSprite from "./components/IconSprite.svelte";
  import MessagesPanel from "./components/MessagesPanel.svelte";
  import NowTab from "./components/NowTab.svelte";
  import PaymentsPanel from "./components/PaymentsPanel.svelte";
  import TasksPanel from "./components/TasksPanel.svelte";
  import Timetable from "./components/Timetable.svelte";
  import WeatherToday from "./components/WeatherToday.svelte";
  import { dashboard } from "./lib/store.svelte";

  let searchQuery = $state("");
  let filterMode = $state<"all" | "unread" | "full" | "archived">("all");
  let forcedOpenIds = $state<number[]>([]);
  let targetedMsgId = $state<number | null>(null);
  let targetedEventId = $state<string | null>(null);
  let pastEventsOpen = $state(false);
  let selectedTimetableWeek = $state<string | null>(null);

  onMount(() => dashboard.start());

  $effect(() => {
    if (dashboard.data) {
      document.title = `Rodinná nástěnka · ${dashboard.schoolLabel}`;
    }
  });

  async function jumpToMessage(messageId: number): Promise<void> {
    dashboard.activeTab = "messages";
    searchQuery = "";
    filterMode = "all";
    if (!forcedOpenIds.includes(messageId)) {
      forcedOpenIds = [...forcedOpenIds, messageId];
    }
    targetedMsgId = messageId;
    window.setTimeout(() => {
      if (targetedMsgId === messageId) targetedMsgId = null;
    }, 2200);
    await tick();
    const el = document.getElementById(`msg-${messageId}`);
    el?.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  async function jumpToEvent(eventId: string): Promise<void> {
    dashboard.activeTab = "tasks";
    const isPastSchool = (dashboard.data?.events ?? []).some(
      (ev) => ev.id === eventId && (ev.end || ev.start).slice(0, 10) < dashboard.todayIso,
    );
    const isPastFamily = (dashboard.data?.family_calendar?.events ?? []).some(
      (ev) => ev.id === eventId && (ev.end || ev.start).slice(0, 10) < dashboard.todayIso,
    );
    if (isPastSchool || isPastFamily) {
      pastEventsOpen = true;
    }
    targetedEventId = eventId;
    window.setTimeout(() => {
      if (targetedEventId === eventId) targetedEventId = null;
    }, 2200);
    await tick();
    const el = document.getElementById(`event-${eventId}`);
    el?.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  async function jumpToWeek(weekMondayIso: string): Promise<void> {
    selectedTimetableWeek = weekMondayIso;
    dashboard.activeTab = "timetable";
    await tick();
    document.getElementById("rozvrh")?.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  onMount(() => {
    const handleHash = () => {
      const hash = window.location.hash;
      if (hash.startsWith("#msg-")) {
        const id = Number(hash.slice(5));
        if (Number.isFinite(id)) void jumpToMessage(id);
      } else if (hash.startsWith("#event-")) {
        const id = decodeURIComponent(hash.slice(7));
        if (id) void jumpToEvent(id);
      } else if (hash === "#rozvrh" || hash === "#pocasi") {
        dashboard.activeTab = "timetable";
      } else if (hash === "#ukoly" || hash === "#akce") {
        dashboard.activeTab = "tasks";
      } else if (hash === "#zpravy") {
        dashboard.activeTab = "messages";
      } else if (hash === "#archiv") {
        dashboard.activeTab = "archive";
      } else if (hash === "#platby" || hash === "#znamky") {
        dashboard.activeTab = "school";
      } else if (hash === "#dnes" || hash === "#ted") {
        dashboard.activeTab = "now";
      }
    };
    window.addEventListener("hashchange", handleHash);
    if (window.location.hash) handleHash();
    return () => window.removeEventListener("hashchange", handleHash);
  });
</script>

<IconSprite />
<HeaderBanner />

<main class="page-shell">
  {#if dashboard.loading && !dashboard.data}
    <section class="section-card">
      <p class="empty-state">Načítám ranní přehled…</p>
    </section>
  {:else if dashboard.error && !dashboard.data}
    <section class="section-card">
      <div class="alert-banner is-error" role="alert">
        <strong>Nepodařilo se načíst data.json:</strong> {dashboard.error}
        <p class="muted">Spusťte <code>make sync</code> nebo otevřete přes <code>make serve</code>.</p>
      </div>
    </section>
  {:else if dashboard.data}
    {#if dashboard.error}
      <div class="alert-banner" role="status">
        <strong>Obnovení dat se nezdařilo:</strong> {dashboard.error} (zobrazena poslední načtená data).
      </div>
    {/if}

    {#if dashboard.activeTab === "now"}
      <div id="panel-now" role="tabpanel" aria-labelledby="tab-now" tabindex="-1" class="tab-panel">
        <NowTab onJumpToMessage={jumpToMessage} onJumpToEvent={jumpToEvent} />
      </div>
    {:else if dashboard.activeTab === "timetable"}
      <div
        id="panel-timetable"
        role="tabpanel"
        aria-labelledby="tab-timetable"
        tabindex="-1"
        class="tab-panel"
      >
        <Timetable
          bind:selectedWeekMonday={selectedTimetableWeek}
          onJumpToMessage={jumpToMessage}
          onJumpToEvent={jumpToEvent}
          onOpenArchive={() => (dashboard.activeTab = "archive")}
        />
        <WeatherToday />
      </div>
    {:else if dashboard.activeTab === "tasks"}
      <div
        id="panel-tasks"
        role="tabpanel"
        aria-labelledby="tab-tasks"
        tabindex="-1"
        class="tab-panel"
      >
        <div class="two-col-grid">
          <TasksPanel />
          <EventsPanel
            {targetedEventId}
            bind:pastOpen={pastEventsOpen}
            onJumpToMessage={jumpToMessage}
          />
        </div>
      </div>
    {:else if dashboard.activeTab === "messages"}
      <div
        id="panel-messages"
        role="tabpanel"
        aria-labelledby="tab-messages"
        tabindex="-1"
        class="tab-panel"
      >
        <MessagesPanel
          {targetedMsgId}
          bind:searchQuery
          bind:filterMode
          {forcedOpenIds}
        />
      </div>
    {:else if dashboard.activeTab === "archive"}
      <div
        id="panel-archive"
        role="tabpanel"
        aria-labelledby="tab-archive"
        tabindex="-1"
        class="tab-panel"
      >
        <ArchivePanel
          onJumpToMessage={jumpToMessage}
          onJumpToEvent={jumpToEvent}
          onJumpToWeek={jumpToWeek}
        />
      </div>
    {:else if dashboard.activeTab === "school"}
      <div
        id="panel-school"
        role="tabpanel"
        aria-labelledby="tab-school"
        tabindex="-1"
        class="tab-panel"
      >
        <div class="two-col-grid">
          <PaymentsPanel />
          <GradesPanel />
        </div>
      </div>
    {/if}
  {/if}
</main>
