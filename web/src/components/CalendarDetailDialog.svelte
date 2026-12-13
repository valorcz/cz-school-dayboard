<script lang="ts">
  import { formatEventSpanLabel, type CalendarInspectItem } from "../lib/calendar";
  import { formatDayShort, formatTimeOnly, parseIsoDateOnly } from "../lib/dates";
  import { dashboard } from "../lib/store.svelte";

  interface Props {
    item: CalendarInspectItem | null;
    onClose: () => void;
    onJumpToMessage: (messageId: number) => void;
    onJumpToEvent: (eventId: string) => void;
  }

  let { item, onClose, onJumpToMessage, onJumpToEvent }: Props = $props();

  let dialogEl = $state<HTMLDialogElement | undefined>(undefined);
  const dialogAttrs: Record<string, string> = { closedby: "any" };

  $effect(() => {
    const el = dialogEl;
    if (!el) return;
    if (item && !el.open) {
      el.showModal();
    } else if (!item && el.open) {
      el.close();
    }
  });

  // Progressive-enhancement light dismiss where <dialog closedby> is unsupported (e.g., Safari).
  $effect(() => {
    const el = dialogEl;
    if (!el || typeof HTMLDialogElement === "undefined") return;
    if ("closedBy" in HTMLDialogElement.prototype) return;

    const isOutside = (e: PointerEvent): boolean => {
      const r = el.getBoundingClientRect();
      return (
        e.clientX < r.left ||
        e.clientX > r.right ||
        e.clientY < r.top ||
        e.clientY > r.bottom
      );
    };

    let pressedOutside = false;
    const onPointerDown = (e: PointerEvent) => {
      pressedOutside = el.open && isOutside(e);
    };
    const onPointerUp = (e: PointerEvent) => {
      if (pressedOutside && el.open && isOutside(e)) {
        el.close();
      }
      pressedOutside = false;
    };

    el.addEventListener("pointerdown", onPointerDown);
    el.addEventListener("pointerup", onPointerUp);
    return () => {
      el.removeEventListener("pointerdown", onPointerDown);
      el.removeEventListener("pointerup", onPointerUp);
    };
  });

  function handleClose(): void {
    if (dialogEl) {
      dialogEl.returnValue = "";
    }
    if (item !== null) {
      onClose();
    }
  }

  function handleJumpToMessage(messageId: number): void {
    onClose();
    onJumpToMessage(messageId);
  }

  function handleJumpToEvent(eventId: string): void {
    onClose();
    onJumpToEvent(eventId);
  }

  const data = $derived(dashboard.data);
</script>

<dialog
  bind:this={dialogEl}
  class="cal-dialog"
  {...dialogAttrs}
  aria-labelledby="cal-detail-title"
  onclose={handleClose}
>
  {#if item}
    <div class="cal-dialog-shell">
      <header class="cal-dialog-head">
        <div class="cal-dialog-badges">
          {#if item.kind === "lesson"}
            <span class="badge badge-accent">
              {item.periodNum ? `${item.periodNum}. hodina` : "Výuka"}
            </span>
            {#if item.lesson.is_cancelled}
              <span class="badge badge-danger">Zrušeno</span>
            {:else if item.lesson.is_changed}
              <span class="badge badge-warn">Změna</span>
            {/if}
          {:else if item.kind === "school-event"}
            <span class="badge badge-event">Školní akce</span>
          {:else}
            <span class="badge badge-family">
              {item.event.calendar_name || dashboard.familyCalendarName}
            </span>
          {/if}
        </div>

        <form method="dialog">
          <button
            type="submit"
            class="cal-dialog-close"
            value="close"
            aria-label="Zavřít detail"
          >
            ✕
          </button>
        </form>
      </header>

      <h1 id="cal-detail-title" class="cal-dialog-title">
        {#if item.kind === "lesson"}
          {item.lesson.subject}
        {:else}
          {item.event.title}
        {/if}
      </h1>

      <div class="cal-dialog-meta">
        {#if item.kind === "lesson"}
          <span>
            {formatDayShort(item.lesson.start.slice(0, 10))} ·
            {formatTimeOnly(item.lesson.start)}–{formatTimeOnly(item.lesson.end)}
          </span>
          {#if item.lesson.room}
            <span>· Učebna {item.lesson.room}</span>
          {/if}
          {#if item.lesson.teacher}
            <span>· {item.lesson.teacher}</span>
          {/if}
          {#if item.lesson.group}
            <span>· Skupina {item.lesson.group}</span>
          {/if}
        {:else}
          <span>{formatEventSpanLabel(item.event)}</span>
          {#if item.kind === "family-event" && item.event.location}
            <span>· {item.event.location}</span>
          {/if}
          {#if item.kind === "school-event" && item.event.created_by}
            <span>· {item.event.created_by}</span>
          {/if}
        {/if}
      </div>

      {#if item.kind === "lesson"}
        {#if item.lesson.note && item.lesson.note.trim()}
          <div class="cal-dialog-note">
            <div class="cal-dialog-section-label">Zápis učiva / poznámka</div>
            <p>{item.lesson.note.trim()}</p>
          </div>
        {:else}
          <p class="cal-dialog-empty">Bez zápisu učiva či poznámky.</p>
        {/if}
      {:else}
        {#if item.event.description && item.event.description.trim()}
          <div class="cal-dialog-desc">
            <p>{item.event.description.trim()}</p>
          </div>
        {/if}

        {#if item.kind === "school-event"}
          {@const links = data?.event_links[item.event.id] ?? []}
          {#if links.length > 0}
            <div class="cal-dialog-links">
              <div class="cal-dialog-section-label">Související zprávy</div>
              <div class="item-links">
                {#each links as m}
                  {@const sd = parseIsoDateOnly(m.sent)}
                  <button
                    type="button"
                    class="msg-link-chip"
                    onclick={() => handleJumpToMessage(m.message_id)}
                  >
                    ✉ {m.subject} ({sd.getDate()}.{sd.getMonth() + 1}.)
                  </button>
                {/each}
              </div>
            </div>
          {/if}
        {/if}

        <footer class="cal-dialog-actions">
          <button
            type="button"
            class="btn-chip"
            onclick={() => handleJumpToEvent(item.event.id)}
          >
            Otevřít v přehledu akcí →
          </button>
          {#if item.kind === "school-event" && data?.base_url}
            <a
              class="btn-chip"
              href="{data.base_url.replace(/\/$/, '')}/timetable/detail?event={item.event.id}"
              target="_blank"
              rel="noopener noreferrer"
            >
              Detail v Edookitu ↗
            </a>
          {/if}
        </footer>
      {/if}
    </div>
  {/if}
</dialog>

<style>
  .cal-dialog {
    margin: auto;
    padding: 0;
    border: 1px solid var(--border);
    border-radius: var(--radius);
    background: var(--surface);
    color: var(--text);
    box-shadow: var(--shadow-lift);
    inline-size: min(92dvw, 500px);
    max-block-size: min(85dvb, 640px);
    overflow-y: auto;
  }

  .cal-dialog[open] {
    display: block;
  }

  .cal-dialog:modal {
    overscroll-behavior: contain;
  }

  .cal-dialog::backdrop {
    overflow: hidden;
    overscroll-behavior: contain;
    background: rgb(15 18 22 / 0.45);
    backdrop-filter: blur(3px);
  }

  .cal-dialog-shell {
    padding: 1.15rem 1.25rem 1.25rem;
    display: grid;
    gap: 0.7rem;
  }

  .cal-dialog-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.6rem;
  }

  .cal-dialog-badges {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.35rem;
  }

  .cal-dialog-close {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    inline-size: 1.9rem;
    block-size: 1.9rem;
    border-radius: 999px;
    border: 1px solid var(--border);
    background: var(--surface-alt);
    color: var(--text);
    font: inherit;
    font-size: 0.9rem;
    font-weight: 700;
    cursor: pointer;
  }

  .cal-dialog-close:hover,
  .cal-dialog-close:focus-visible {
    border-color: var(--accent);
    color: var(--accent);
  }

  .cal-dialog-title {
    margin: 0;
    font-size: 1.2rem;
    line-height: 1.25;
  }

  .cal-dialog-meta {
    display: flex;
    flex-wrap: wrap;
    gap: 0.25rem 0.4rem;
    font-size: 0.86rem;
    font-weight: 600;
    color: var(--muted);
  }

  .cal-dialog-section-label {
    font-size: 0.76rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.03em;
    color: var(--muted);
    margin-block-end: 0.25rem;
  }

  .cal-dialog-note {
    padding: 0.65rem 0.8rem;
    border-radius: 10px;
    background: var(--surface-alt);
    border-inline-start: 3px solid var(--accent);
  }

  .cal-dialog-note p,
  .cal-dialog-desc p {
    margin: 0;
    font-size: 0.9rem;
    line-height: 1.48;
    white-space: pre-line;
  }

  .cal-dialog-empty {
    margin: 0;
    font-size: 0.86rem;
    color: var(--muted);
  }

  .cal-dialog-actions {
    display: flex;
    flex-wrap: wrap;
    gap: 0.45rem;
    padding-block-start: 0.25rem;
  }
</style>
