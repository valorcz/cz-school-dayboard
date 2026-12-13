<script lang="ts">
  import { formatDateTimeCs } from "../lib/dates";
  import type { TabId } from "../lib/dayPhase";
  import { dashboard } from "../lib/store.svelte";
  import Icon from "./Icon.svelte";

  interface TabItem {
    id: TabId;
    label: string;
    icon: string;
    count?: number;
    alert?: boolean;
  }

  let tabRefs: Partial<Record<TabId, HTMLButtonElement>> = {};

  const schoolName = $derived(dashboard.schoolLabel);
  const cityName = $derived(dashboard.cityName);

  const openHwCount = $derived((dashboard.data?.homework ?? []).filter((hw) => !hw.done).length);
  const examsCount = $derived((dashboard.data?.exams ?? []).length);
  const unreadCount = $derived((dashboard.data?.inbox ?? []).filter((m) => m.unread).length);
  const hasUnpaid = $derived(Number(dashboard.data?.payments?.remaining ?? 0) > 0);

  const tabs = $derived<TabItem[]>([
    { id: "now", label: "Teď", icon: "sparkle" },
    { id: "timetable", label: "Rozvrh & Počasí", icon: "timetable" },
    {
      id: "tasks",
      label: "Úkoly & Akce",
      icon: "tasks",
      count: openHwCount + examsCount,
    },
    {
      id: "messages",
      label: "Zprávy",
      icon: "messages",
      count: unreadCount,
      alert: unreadCount > 0,
    },
    { id: "archive", label: "Archiv", icon: "archive" },
    {
      id: "school",
      label: "Škola",
      icon: "payments",
      count: hasUnpaid ? 1 : 0,
      alert: hasUnpaid,
    },
  ]);

  function activateTab(id: TabId): void {
    dashboard.activeTab = id;
  }

  function handleTabKeydown(event: KeyboardEvent, index: number): void {
    const list = tabs;
    let nextIndex: number | null = null;

    if (event.key === "ArrowRight") {
      nextIndex = (index + 1) % list.length;
    } else if (event.key === "ArrowLeft") {
      nextIndex = (index - 1 + list.length) % list.length;
    } else if (event.key === "Home") {
      nextIndex = 0;
    } else if (event.key === "End") {
      nextIndex = list.length - 1;
    }

    if (nextIndex === null) return;
    event.preventDefault();
    const target = list[nextIndex];
    dashboard.activeTab = target.id;
    tabRefs[target.id]?.focus();
  }
</script>

<header class="family-header">
  <div class="header-inner">
    <div class="header-top">
      <div class="brand-cluster">
        <button
          type="button"
          class="brand-button"
          onclick={() => activateTab("now")}
          aria-label="Rodinná nástěnka — přejít na přehled Teď"
        >
          <span class="brand-mark" aria-hidden="true">
            <Icon name="sparkle" size="sm" />
          </span>
          <span class="brand-title font-display">Rodinná nástěnka</span>
        </button>

        <div class="source-pills" aria-label="Připojené zdroje">
          <span class="source-pill">
            <span class="source-dot" aria-hidden="true"></span>
            {schoolName}
          </span>
          {#if dashboard.data?.weather}
            <span class="source-pill">
              <span class="source-dot is-weather" aria-hidden="true"></span>
              {cityName ? `${cityName} počasí` : "Počasí"}
            </span>
          {/if}
          {#if dashboard.data?.family_calendar}
            <span class="source-pill">
              <span class="source-dot is-family" aria-hidden="true"></span>
              {dashboard.familyCalendarName}
            </span>
          {/if}
        </div>
      </div>

      <div class="header-actions">
        {#if dashboard.data?.synced_at}
          <span
            class="sync-badge {dashboard.isStale ? 'is-stale' : ''}"
            title={dashboard.isStale
              ? "Data jsou starší než 14 hodin — spusťte make sync"
              : "Čas poslední synchronizace"}
          >
            Sync: {formatDateTimeCs(dashboard.data.synced_at)}
          </span>
        {/if}

        <button
          type="button"
          class="btn-chip"
          disabled={dashboard.refreshing}
          onclick={() => void dashboard.refresh()}
          title="Znovu načíst data.json"
        >
          <Icon name="refresh" size="xs" spin={dashboard.refreshing} />
          Obnovit
        </button>

        <a class="btn-chip" href="./school.ics" download>
          <Icon name="ics" size="xs" />
          Kalendář .ics
        </a>

        <button
          type="button"
          class="btn-chip"
          aria-pressed={dashboard.isDarkActive}
          onclick={() => dashboard.toggleTheme()}
        >
          {dashboard.isDarkActive ? "Světlý režim" : "Tmavý režim"}
        </button>
      </div>
    </div>

    <div class="tab-bar" role="tablist" aria-label="Sekce rodinné nástěnky">
      {#each tabs as tab, idx}
        {@const selected = dashboard.activeTab === tab.id}
        <button
          bind:this={tabRefs[tab.id]}
          type="button"
          role="tab"
          id="tab-{tab.id}"
          class="tab-btn"
          aria-selected={selected}
          aria-controls="panel-{tab.id}"
          tabindex={selected ? 0 : -1}
          onclick={() => activateTab(tab.id)}
          onkeydown={(e) => handleTabKeydown(e, idx)}
        >
          <Icon name={tab.icon} size="xs" />
          <span>{tab.label}</span>
          {#if tab.count && tab.count > 0}
            <span class="tab-count {tab.alert ? 'is-alert' : ''}">{tab.count}</span>
          {/if}
        </button>
      {/each}
    </div>
  </div>
</header>

<style>
  .family-header {
    position: sticky;
    inset-block-start: 0;
    z-index: 25;
    background: color-mix(in oklab, var(--surface) 92%, var(--bg));
    backdrop-filter: blur(12px);
    border-block-end: 1px solid var(--border);
  }

  .header-inner {
    max-inline-size: 1180px;
    margin-inline: auto;
    padding-inline: 1rem;
    padding-block-start: 0.7rem;
  }

  .header-top {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 0.55rem 0.9rem;
    padding-block-end: 0.55rem;
  }

  .brand-cluster {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.55rem 0.8rem;
  }

  .brand-button {
    display: inline-flex;
    align-items: center;
    gap: 0.48rem;
    padding: 0;
    border: 0;
    background: transparent;
    color: var(--text);
    cursor: pointer;
  }

  .brand-mark {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    inline-size: 1.9rem;
    block-size: 1.9rem;
    border-radius: 11px;
    background: var(--accent-soft);
    color: var(--accent);
    border: 1px solid color-mix(in oklab, var(--accent) 26%, var(--border));
  }

  .brand-title {
    font-size: 1.12rem;
    font-weight: 600;
    letter-spacing: -0.01em;
  }

  .source-pills {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.35rem;
  }

  .header-actions {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.42rem;
  }

  .sync-badge {
    font-size: 0.76rem;
    padding: 0.24rem 0.58rem;
    border-radius: 999px;
    background: var(--surface-alt);
    color: var(--muted);
    border: 1px solid var(--border);
    white-space: nowrap;
  }

  .sync-badge.is-stale {
    background: var(--warn-soft);
    color: var(--warn);
    border-color: color-mix(in oklab, var(--warn) 45%, var(--border));
    font-weight: 600;
  }

  .tab-bar {
    display: flex;
    flex-wrap: nowrap;
    overflow-x: auto;
    gap: 0.25rem;
    scrollbar-width: none;
    border-block-start: 1px solid color-mix(in oklab, var(--border) 60%, transparent);
  }

  .tab-bar::-webkit-scrollbar {
    display: none;
  }

  .tab-btn {
    position: relative;
    flex: none;
    white-space: nowrap;
    display: inline-flex;
    align-items: center;
    gap: 0.42rem;
    padding-block: 0.68rem 0.74rem;
    padding-inline: 0.78rem;
    border: 0;
    background: transparent;
    color: var(--muted);
    font-family: var(--font-body);
    font-size: 0.9rem;
    font-weight: 600;
    cursor: pointer;
    border-radius: 10px 10px 0 0;
  }

  .tab-btn:hover {
    color: var(--text);
    background: color-mix(in oklab, var(--surface-alt) 55%, transparent);
  }

  .tab-btn:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: -3px;
  }

  .tab-btn[aria-selected="true"] {
    color: var(--accent);
  }

  .tab-btn[aria-selected="true"]::after {
    content: "";
    position: absolute;
    inset-inline: 0.55rem;
    inset-block-end: 0;
    border-block-end: 3px solid var(--accent);
    border-radius: 3px 3px 0 0;
  }

  .tab-count {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    min-inline-size: 1.25rem;
    block-size: 1.25rem;
    padding-inline: 0.35rem;
    border-radius: 999px;
    font-size: 0.73rem;
    font-weight: 700;
    background: var(--surface-alt);
    color: var(--muted);
  }

  .tab-count.is-alert {
    background: var(--danger-soft);
    color: var(--danger);
  }

  .tab-btn[aria-selected="true"] .tab-count:not(.is-alert) {
    background: var(--accent-soft);
    color: var(--accent);
  }

  @media (forced-colors: active) {
    .tab-btn[aria-selected="true"]::after {
      border-block-end-color: Highlight;
    }
  }
</style>
