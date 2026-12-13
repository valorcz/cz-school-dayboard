<script lang="ts">
  interface Props {
    name: string;
    size?: "xs" | "sm" | "md" | "lg" | "hero";
    spin?: boolean;
  }

  let { name, size = "md", spin = false }: Props = $props();
</script>

<svg
  class="icon icon-{size} {spin ? 'is-spinning' : ''}"
  viewBox="0 0 24 24"
  aria-hidden="true"
  focusable="false"
>
  <use href="#ic-{name}" />
</svg>

<style>
  .icon {
    display: inline-block;
    flex-shrink: 0;
    vertical-align: -0.18em;
  }

  .icon-xs { inline-size: 0.95rem; block-size: 0.95rem; }
  .icon-sm { inline-size: 1.15rem; block-size: 1.15rem; }
  .icon-md { inline-size: 1.3rem; block-size: 1.3rem; }
  .icon-lg { inline-size: 1.85rem; block-size: 1.85rem; }
  .icon-hero { inline-size: 3.4rem; block-size: 3.4rem; }

  @media (prefers-reduced-motion: no-preference) {
    .is-spinning {
      animation: icon-spin 1s linear infinite;
    }

    @keyframes icon-spin {
      to { transform: rotate(360deg); }
    }
  }
</style>
