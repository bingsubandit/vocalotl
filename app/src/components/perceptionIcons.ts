import type { Component } from 'svelte';
import type { IconKey } from '../lib/perception';
import AudioLines from '@lucide/svelte/icons/audio-lines';
import TrendingUp from '@lucide/svelte/icons/trending-up';
import Activity from '@lucide/svelte/icons/activity';
import Waves from '@lucide/svelte/icons/waves';
import ScanSearch from '@lucide/svelte/icons/scan-search';
import AudioWaveform from '@lucide/svelte/icons/audio-waveform';
import MoveHorizontal from '@lucide/svelte/icons/move-horizontal';

export const CUE_ICON: Record<IconKey, Component<{ size?: number; 'aria-hidden'?: 'true' }>> = {
  'audio-lines': AudioLines,
  'trending-up': TrendingUp,
  activity: Activity,
  waves: Waves,
  'scan-search': ScanSearch,
  'audio-waveform': AudioWaveform,
  'move-horizontal': MoveHorizontal,
};
