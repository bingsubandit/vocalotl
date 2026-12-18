// The goal as reactive state: screens read `goalState.goal`; `setGoal` keeps it on this device (localStorage) and tells the Drive
// destination that the goal changed. `saved` is false when the browser would not keep it (a private window).
import { loadGoal, saveGoal, type Goal } from './goal';

export const goalState = $state<{ goal: Goal | null; saved: boolean }>({
  goal: typeof localStorage === 'undefined' ? null : loadGoal(),
  saved: true,
});

const listeners = new Set<() => void>();
/// Called after every change (the Drive destination uses it to queue a sync of the goal).
export const onGoalChange = (f: () => void) => {
  listeners.add(f);
  return () => listeners.delete(f);
};

export function setGoal(g: Goal | null) {
  goalState.goal = g;
  goalState.saved = saveGoal(g);
  for (const f of listeners) f();
}

/// Re-read the goal from storage (after an import or a sync pulled a newer one).
export function reloadGoal() {
  goalState.goal = loadGoal();
}

/// The goal being edited between screens (starting point, details, compare voices). Not saved until "Save goal".
/// `isNew`: it comes from the first set-up (step 2 shows a step header and Back). `back`: the editor sent it to Compare voices and takes it back.
export const goalDraft = $state<{ goal: Goal | null; isNew: boolean; back: boolean }>({ goal: null, isNew: false, back: false });

/// Stars one voice on whichever goal is being edited: the draft, else the saved goal. False when there is no goal.
export function starVoice(clip: string, toggle: (g: Goal, clip: string) => Goal): boolean {
  if (goalDraft.goal) goalDraft.goal = toggle(goalDraft.goal, clip);
  else if (goalState.goal) setGoal(toggle(goalState.goal, clip));
  else return false;
  return true;
}

/// A goal from an import file: kept only when there is no goal here yet or the file's is newer. True when it was applied.
export function importGoal(g: Goal | null): boolean {
  if (!g) return false;
  const have = goalState.goal;
  if (have && have.updatedAt >= g.updatedAt) return false;
  setGoal(g);
  return true;
}
