"""Export mostafaashahin/wav2vec2-base-timit-phoneme-arpa-39 to ONNX (log-softmax output) and quantise.
Weights of MatMul only are int8 (ORT-web's wasm build has no ConvInteger kernel, so the conv front-end stays fp32).
usage: export_w2v.py MODEL_DIR   (dir with config.json + pytorch_model.bin from the HF repo)"""
import sys, torch
from transformers import Wav2Vec2ForCTC
from onnxruntime.quantization import quantize_dynamic, QuantType
d = sys.argv[1]
m = Wav2Vec2ForCTC.from_pretrained(d).eval()
class W(torch.nn.Module):
    def __init__(s, m): super().__init__(); s.m = m
    def forward(s, x): return torch.log_softmax(s.m(x).logits, -1)
torch.onnx.export(W(m).eval(), (torch.randn(1, 64000),), f'{d}/w2v_fp32.onnx', input_names=['audio'], output_names=['logp'],
                  dynamic_axes={'audio': {1: 'n'}, 'logp': {1: 't'}}, opset_version=17, dynamo=False)
quantize_dynamic(f'{d}/w2v_fp32.onnx', f'{d}/w2v_int8.onnx', weight_type=QuantType.QInt8, op_types_to_quantize=['MatMul'])
