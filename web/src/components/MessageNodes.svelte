<script lang="ts">
  import type { BodyNode } from "../lib/types";
  import Self from "./MessageNodes.svelte";

  interface Props {
    nodes: BodyNode[];
  }

  let { nodes }: Props = $props();

  function safeHref(raw?: string): string | null {
    if (!raw) return null;
    return raw.startsWith("http://") || raw.startsWith("https://") ? raw : null;
  }
</script>

{#each nodes as node}
  {#if node.text !== undefined}
    {node.text}
  {:else if node.tag === "br"}
    <br />
  {:else if node.tag === "p"}
    <p><Self nodes={node.children ?? []} /></p>
  {:else if node.tag === "strong"}
    <strong><Self nodes={node.children ?? []} /></strong>
  {:else if node.tag === "em"}
    <em><Self nodes={node.children ?? []} /></em>
  {:else if node.tag === "u"}
    <u><Self nodes={node.children ?? []} /></u>
  {:else if node.tag === "ul"}
    <ul><Self nodes={node.children ?? []} /></ul>
  {:else if node.tag === "ol"}
    <ol><Self nodes={node.children ?? []} /></ol>
  {:else if node.tag === "li"}
    <li><Self nodes={node.children ?? []} /></li>
  {:else if node.tag === "a"}
    {@const href = safeHref(node.href)}
    {#if href}
      <a {href} target="_blank" rel="noopener noreferrer">
        <Self nodes={node.children ?? []} />
      </a>
    {:else}
      <Self nodes={node.children ?? []} />
    {/if}
  {/if}
{/each}
