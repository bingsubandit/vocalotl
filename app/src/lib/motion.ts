// Motion helpers: honour prefers-reduced-motion in script-driven animation (CSS is handled in design/base.css).
export function reducedMotion(): boolean {
  return (
    typeof matchMedia === 'function' &&
    matchMedia('(prefers-reduced-motion: reduce)').matches
  );
}
/// Duration for a number tween in ms: 0 under reduced motion.
export function tweenMs(ms = 320): number {
  return reducedMotion() ? 0 : ms;
}
