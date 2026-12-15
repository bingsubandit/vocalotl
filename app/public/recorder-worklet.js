// AudioWorklet processor for raw microphone capture (src/lib/capture.ts). A static file so the CSP needs no `blob:`
// in script-src. It lives in public/ so Vite copies it as is (an imported asset this small would be inlined as a data: URL).
class R extends AudioWorkletProcessor {
  process(i) {
    const c = i[0][0];
    if (c) this.port.postMessage(c.slice(0));
    return true;
  }
}
registerProcessor('vl-rec', R);
