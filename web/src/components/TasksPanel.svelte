<script lang="ts">
  import { formatDateTimeCs, relativeDateBadge } from "../lib/dates";
  import { dashboard } from "../lib/store.svelte";
  import Icon from "./Icon.svelte";

  const data = $derived(dashboard.data);
  const todayIso = $derived(dashboard.todayIso);

  const openHw = $derived(
    (data?.homework ?? [])
      .filter((hw) => !hw.done)
      .toSorted((a, b) => {
        if (!a.due && !b.due) return 0;
        if (!a.due) return 1;
        if (!b.due) return -1;
        return a.due.localeCompare(b.due);
      }),
  );

  const doneHw = $derived((data?.homework ?? []).filter((hw) => hw.done));
  const exams = $derived(
    (data?.exams ?? []).toSorted((a, b) => a.start.localeCompare(b.start)),
  );
</script>

<section id="ukoly" class="section-card" aria-labelledby="tasks-heading">
  <div class="section-head">
    <h2 id="tasks-heading"><Icon name="tasks" /> Úkoly a zkoušení</h2>
    <div class="section-head-right">
      <span class="section-sub">{openHw.length} úkolů · {exams.length} zkoušení</span>
      <span class="source-pill"><span class="source-dot" aria-hidden="true"></span> {dashboard.schoolLabel}</span>
    </div>
  </div>

  {#if openHw.length === 0 && exams.length === 0}
    <p class="empty-state">Žádné otevřené úkoly ani nadcházející písemky.</p>
  {:else}
    <div class="item-list">
      {#each openHw as hw}
        {@const rel = hw.due ? relativeDateBadge(hw.due, todayIso) : null}
        <article class="item-row">
          <div class="item-meta">
            {#if hw.subject}
              <span class="badge badge-accent">{hw.subject}</span>
            {/if}
            {#if rel}
              <span class="badge badge-{rel.kind}">{rel.text}</span>
              <span class="muted">{formatDateTimeCs(hw.due)}</span>
            {:else}
              <span class="badge badge-muted">Bez termínu</span>
              <span class="muted">Termín neuveden</span>
            {/if}
          </div>
          <h3 class="item-title">{hw.title || "Úkol"}</h3>
          {#if hw.text}
            <p class="item-desc">{hw.text.trim()}</p>
          {/if}
          {#if hw.teacher}
            <p class="item-foot">Zadal(a): {hw.teacher}</p>
          {/if}
        </article>
      {/each}

      {#each exams as exam}
        {@const rel = exam.start ? relativeDateBadge(exam.start, todayIso) : null}
        <article class="item-row">
          <div class="item-meta">
            <span class="badge badge-warn">{exam.kind || "Zkoušení"}</span>
            {#if exam.subject}
              <span class="badge badge-accent">{exam.subject}</span>
            {/if}
            {#if rel}
              <span class="badge badge-{rel.kind}">{rel.text}</span>
              <span class="muted">{formatDateTimeCs(exam.start)}</span>
            {/if}
          </div>
          <h3 class="item-title">{exam.title || "Zkoušení"}</h3>
          {#if exam.description}
            <p class="item-desc">{exam.description.trim()}</p>
          {/if}
        </article>
      {/each}
    </div>
  {/if}

  {#if doneHw.length > 0}
    <details class="disclosure-block">
      <summary>Splněné úkoly ({doneHw.length})</summary>
      <ul class="compact-list">
        {#each doneHw as hw}
          <li>
            <strong>{hw.title || "Úkol"}</strong>
            {#if hw.subject}
              <span class="muted">({hw.subject})</span>
            {/if}
          </li>
        {/each}
      </ul>
    </details>
  {/if}
</section>

<style>
  .compact-list {
    margin: 0.4rem 0 0.25rem;
    padding-inline-start: 1.25rem;
    font-size: 0.88rem;
  }
</style>
