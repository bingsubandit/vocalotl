// Icon components of the passage marks (the manifest of passages.ts names them).
import type { Component } from 'svelte';
import Rainbow from '@lucide/svelte/icons/rainbow';
import Wind from '@lucide/svelte/icons/wind';
import Croissant from '@lucide/svelte/icons/croissant';
import CloudRainWind from '@lucide/svelte/icons/cloud-rain-wind';
import type { PassageId } from './passages';

export const PASSAGE_ICON: Record<PassageId, Component<{ size?: number | string }>> = {
  rainbow: Rainbow,
  wind: Wind,
  bakery: Croissant,
  storm: CloudRainWind,
};
