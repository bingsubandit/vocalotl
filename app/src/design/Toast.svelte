<script lang="ts">
  // Toast: role=status, inverted surface, elevation 3; stays 5 s, paused while hovered or focused (the owner decides
  // when to close it: `onclose`). Optional action (Undo, View).
  import { onMount } from 'svelte';
  import type { Component } from 'svelte';
  let {
    message,
    icon: Icon,
    action,
    onaction,
    onclose,
    ms = 5000,
    error = false,
  }: {
    message: string;
    icon?: Component<{ size?: number; 'aria-hidden'?: 'true' }>;
    action?: string;
    onaction?: () => void;
    onclose?: () => void;
    ms?: number;
    /** A failure: a red edge (the icon is the caller's, a circle-alert). */
    error?: boolean;
  } = $props();
  let paused = $state(false);
  onMount(() => {
    let left = ms;
    let last = performance.now();
    const t = setInterval(() => {
      const now = performance.now();
      if (!paused) left -= now - last;
      last = now;
      if (left <= 0) {
        clearInterval(t);
        onclose?.();
      }
    }, 100);
    return () => clearInterval(t);
  });
</script>

<div
  class="toast"
  class:error
  role="status"
  onmouseenter={() => (paused = true)}
  onmouseleave={() => (paused = false)}
  onfocusin={() => (paused = true)}
  onfocusout={() => (paused = false)}
>
  {#if Icon}
    <Icon size={18} aria-hidden="true" />
  {/if}
  <span>{message}</span>
  {#if action}
    <button type="button" class="act" onclick={onaction}>{action}</button>
  {/if}
</div>

<style>
  .toast {
    display: flex;
    align-items: center;
    gap: var(--sp-3);
    padding: var(--sp-3) var(--sp-4);
    border-radius: var(--r-md);
    background: var(--text);
    color: var(--surface);
    box-shadow: var(--elev-3);
    font-size: var(--fs-sm);
    animation: toast-in var(--dur-slow) var(--ease-standard);
  }
  .toast.error {
    box-shadow:
      inset 4px 0 0 var(--danger),
      var(--elev-3);
  }
  .act {
    margin-left: var(--sp-4);
    min-height: 32px;
    padding: 0 var(--sp-2);
    border: 0;
    background: none;
    color: inherit;
    font: inherit;
    font-weight: var(--fw-semibold);
    text-decoration: underline;
    cursor: pointer;
  }
  @keyframes toast-in {
    from {
      opacity: 0;
      transform: translateY(8px);
    }
  }
</style>
