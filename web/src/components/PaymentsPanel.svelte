<script lang="ts">
  import { formatAmount } from "../lib/dates";
  import { dashboard } from "../lib/store.svelte";
  import Icon from "./Icon.svelte";

  const payments = $derived(dashboard.data?.payments);
  const currency = $derived(payments?.currency ?? "CZK");
  const hasRemaining = $derived(Number(payments?.remaining ?? 0) > 0);
  const sortedRequests = $derived(
    (payments?.requests ?? []).toSorted((a, b) => Number(a.is_paid) - Number(b.is_paid)),
  );
</script>

<section id="platby" class="section-card" aria-labelledby="payments-heading">
  <div class="section-head">
    <h2 id="payments-heading"><Icon name="payments" /> Platby</h2>
  </div>

  {#if !payments}
    <p class="empty-state">Platební údaje nejsou k dispozici.</p>
  {:else}
    <div class="pay-stats">
      <div class="stat-pill {hasRemaining ? 'is-alert' : ''}">
        <span>Zbývá uhradit</span>
        <strong>{formatAmount(payments.remaining, currency)}</strong>
      </div>
      <div class="stat-pill">
        <span>Zaplaceno</span>
        <strong>{formatAmount(payments.paid, currency)}</strong>
      </div>
      <div class="stat-pill">
        <span>Přeplatek</span>
        <strong>{formatAmount(payments.overpaid, currency)}</strong>
      </div>
    </div>

    {#if sortedRequests.length === 0}
      <p class="empty-state">Žádné předpisy plateb.</p>
    {:else}
      <ul class="pay-list">
        {#each sortedRequests as req}
          <li class="pay-row {req.is_paid ? 'is-paid' : 'is-unpaid'}">
            <div><strong>{req.title || "Platba"}</strong></div>
            <div class="pay-right">
              <span class="pay-amount">{formatAmount(req.amount, req.currency || currency)}</span>
              {#if req.is_paid}
                <span class="badge badge-ok">Uhrazeno</span>
              {:else}
                <span class="badge badge-danger">K úhradě</span>
              {/if}
            </div>
          </li>
        {/each}
      </ul>
    {/if}
  {/if}
</section>

<style>
  .pay-stats {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
    gap: 0.6rem;
    margin-block-end: 0.85rem;
  }

  .stat-pill {
    padding: 0.65rem 0.8rem;
    border-radius: 10px;
    background: var(--surface-alt);
    display: flex;
    flex-direction: column;
    gap: 0.15rem;
  }

  .stat-pill span {
    font-size: 0.78rem;
    color: var(--muted);
  }

  .stat-pill.is-alert {
    background: var(--danger-soft);
    color: var(--danger);
  }

  .pay-list {
    list-style: none;
    margin: 0;
    padding: 0;
    display: grid;
    gap: 0.5rem;
  }

  .pay-row {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 0.5rem;
    padding: 0.65rem 0.8rem;
    border-radius: 10px;
    border: 1px solid var(--border);
  }

  .pay-row.is-unpaid {
    background: var(--danger-soft);
  }

  .pay-right {
    display: flex;
    align-items: center;
    gap: 0.5rem;
  }

  .pay-amount {
    font-weight: 700;
  }
</style>
