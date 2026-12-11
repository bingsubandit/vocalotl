"""Run an ONNX CTC model over an eval set with onnxruntime (python) and cache log-posteriors.
usage: run_ort.py MODEL.onnx EVAL_DIR OUT_NPZ"""
import sys, json, numpy as np, onnxruntime as ort, time
model, ev, out = sys.argv[1:4]
so = ort.SessionOptions(); so.intra_op_num_threads = 4
sess = ort.InferenceSession(model, so, providers=['CPUExecutionProvider'])
man = json.load(open(f'{ev}/manifest.json')); res = {}; t0 = time.time(); aud = 0
for m in man:
    x = np.load(f'{ev}/{m["id"]}.npy'); aud += len(x)/16000
    x = (x-x.mean())/np.sqrt(x.var()+1e-7)
    res[m['id']] = sess.run(None, {'audio': x[None].astype(np.float32)})[0][0].astype(np.float32)
np.savez_compressed(out, **res); print('%.0f s audio in %.1f s' % (aud, time.time()-t0))
