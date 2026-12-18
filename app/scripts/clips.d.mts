export function referencedClips(reference: { clip: string[] }): Set<string>;
export function compareClips(referenced: Set<string>, deployed: string[]): { unreferenced: string[]; missing: string[] };
export function checkClips(
  clipsDir: string,
  reference: { clip: string[] },
  opts?: { prune?: boolean },
): Record<string, { referenced: number; removed: number; unreferenced: string[]; missing: string[] }>;
