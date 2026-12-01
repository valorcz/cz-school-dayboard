<script lang="ts">
  import { dashboard } from "../lib/store.svelte";
  import Icon from "./Icon.svelte";

  const gradesData = $derived(dashboard.data?.grades);
  const subjects = $derived(gradesData?.subject_summaries ?? []);
  const allGrades = $derived(gradesData?.grades ?? []);
</script>

<section id="znamky" class="section-card" aria-labelledby="grades-heading">
  <div class="section-head">
    <h2 id="grades-heading"><Icon name="grades" /> Známky a docházka</h2>
    {#if gradesData}
      <span class="section-sub">
        {gradesData.term || "Aktuální pololetí"} · {allGrades.length} známek
      </span>
    {/if}
  </div>

  {#if !gradesData}
    <p class="empty-state">Hodnocení není k dispozici.</p>
  {:else}
    <div class="subject-grid">
      {#each subjects as subj}
        <article class="subject-card">
          <div class="subject-top">
            <strong>{subj.name}</strong>
            <span class="subject-avg" title="Vážený průměr">
              {subj.average !== null ? subj.average.toFixed(2) : "—"}
            </span>
          </div>
          <div class="subject-meta">
            <span>{subj.teacher}</span>
            <span>
              Docházka:
              <strong>
                {typeof subj.attendance_percent === "number"
                  ? `${Math.round(subj.attendance_percent)}\u00a0%`
                  : "—"}
              </strong>
            </span>
          </div>
          {#if subj.marks.length > 0}
            <div class="mark-strip">
              {#each subj.marks.slice(0, 6) as mark}
                <span class="mark-chip">{mark}</span>
              {/each}
            </div>
          {/if}
        </article>
      {/each}
    </div>

    {#if allGrades.length > 0}
      <details class="disclosure-block">
        <summary>Všechny známky ({allGrades.length})</summary>
        <!-- svelte-ignore a11y_no_noninteractive_tabindex -->
        <div class="table-wrapper" tabindex="0" role="region" aria-label="Přehled všech známek">
          <table class="grades-table">
            <thead>
              <tr>
                <th>Datum</th>
                <th>Předmět</th>
                <th>Známka</th>
                <th>Téma</th>
                <th>Učitel</th>
              </tr>
            </thead>
            <tbody>
              {#each allGrades as g}
                <tr>
                  <td>{g.entered || "-"}</td>
                  <td>{g.subject || "-"}</td>
                  <td><span class="mark-chip">{g.mark || "-"}</span></td>
                  <td>{g.topic || "-"}</td>
                  <td>{g.teacher || "-"}</td>
                </tr>
              {/each}
            </tbody>
          </table>
        </div>
      </details>
    {/if}
  {/if}
</section>

<style>
  .subject-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(230px, 1fr));
    gap: 0.7rem;
  }

  .subject-card {
    padding: 0.75rem 0.85rem;
    border-radius: 10px;
    border: 1px solid var(--border);
    background: color-mix(in srgb, var(--surface-alt) 35%, var(--surface));
    display: grid;
    gap: 0.35rem;
  }

  .subject-top {
    display: flex;
    justify-content: space-between;
    gap: 0.5rem;
    align-items: baseline;
  }

  .subject-avg {
    font-size: 1.05rem;
    font-weight: 700;
    color: var(--accent);
  }

  .subject-meta {
    display: flex;
    justify-content: space-between;
    gap: 0.5rem;
    font-size: 0.8rem;
    color: var(--muted);
  }

  .mark-strip {
    display: flex;
    flex-wrap: wrap;
    gap: 0.3rem;
  }

  .mark-chip {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    min-inline-size: 1.55rem;
    padding: 0.1rem 0.35rem;
    border-radius: 6px;
    background: var(--accent-soft);
    color: var(--accent);
    font-weight: 700;
    font-size: 0.82rem;
  }

  .grades-table {
    inline-size: 100%;
    border-collapse: separate;
    border-spacing: 0;
    font-size: 0.86rem;
  }

  .grades-table th,
  .grades-table td {
    padding: 0.55rem 0.65rem;
    border-block-end: 1px solid var(--border);
    border-inline-end: 1px solid var(--border);
    vertical-align: top;
    text-align: start;
  }

  .grades-table thead th {
    position: sticky;
    inset-block-start: 0;
    z-index: 2;
    background: var(--surface-alt);
    font-weight: 700;
  }
</style>
