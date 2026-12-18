import {
  loadPerception,
  savePerception,
  type PerceptionSetting,
} from './perceptionSetting';

export const perception = $state<{ setting: PerceptionSetting; snoozed: boolean }>({
  setting: loadPerception(),
  /** "Not now": the invitation stays away until the page is opened again. */
  snoozed: false,
});

export function setPerception(v: PerceptionSetting) {
  perception.setting = v;
  savePerception(v);
}
export function reloadPerception() {
  perception.setting = loadPerception();
  perception.snoozed = false;
}
