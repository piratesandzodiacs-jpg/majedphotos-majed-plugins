#!/usr/bin/env python3
"""يحوّل أوزان OmniLottie (safetensors) إلى ملف GGUF مضغوط Q8 يشتغل على المعالج بلا كرت شاشة.
   python3 42_lottie_convert.py <مجلد الأوزان> <الناتج.gguf>
يحوّل جزء النص→لوتي فقط (بلا مشفّر الصور). يقرأ تنسر تنسر — الذاكرة ما تتعدى ~1GB."""
import json, mmap, os, re, struct, sys
import numpy as np
import gguf

NAMES = {"input_layernorm": "attn_norm", "post_attention_layernorm": "ffn_norm",
         "mlp.down_proj": "ffn_down", "mlp.gate_proj": "ffn_gate", "mlp.up_proj": "ffn_up",
         "self_attn.k_proj": "attn_k", "self_attn.q_proj": "attn_q",
         "self_attn.v_proj": "attn_v", "self_attn.o_proj": "attn_output"}


def rename(n):
    n = n.removeprefix("transformer.")
    if n.startswith("visual."): return None
    if n == "model.embed_tokens.weight": return "token_embd.weight"
    if n == "model.norm.weight": return "output_norm.weight"
    m = re.fullmatch(r"model\.layers\.(\d+)\.(.+)\.(weight|bias)", n)
    if not m or m[2] not in NAMES: raise SystemExit(f"تنسر غير متوقع: {n}")
    return f"blk.{m[1]}.{NAMES[m[2]]}.{m[3]}"


def tensors(path):
    """قارئ safetensors بسيط: BF16/F32 → float32 (numpy ما يعرف BF16)."""
    with open(path, "rb") as f:
        mm = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
    n = struct.unpack("<Q", mm[:8])[0]
    for name, t in json.loads(mm[8:8 + n]).items():
        new = None if name == "__metadata__" else rename(name)
        if not new: continue
        a, b = (8 + n + o for o in t["data_offsets"])
        if t["dtype"] == "BF16":
            v = (np.frombuffer(mm, "<u2", (b - a) // 2, a).astype("<u4") << 16).view("<f4")
        elif t["dtype"] == "F32":
            v = np.frombuffer(mm, "<f4", (b - a) // 4, a)
        else:
            raise SystemExit(f"نوع غير مدعوم: {t['dtype']}")
        yield new, v.reshape(t["shape"])


def main(src, dst):
    files = sorted(set(json.load(open(f"{src}/model.safetensors.index.json"))["weight_map"].values()))
    tmp = dst + ".part"
    w = gguf.GGUFWriter(tmp, "qwen2")
    w.add_name("OmniLottie"); w.add_license("apache-2.0")
    # أرقام Qwen2.5-VL-3B (الأساس). بالنص فقط M-RoPE يساوي RoPE العادي.
    w.add_block_count(36); w.add_context_length(32768); w.add_embedding_length(2048)
    w.add_feed_forward_length(11008); w.add_head_count(16); w.add_head_count_kv(2)
    w.add_rope_freq_base(1e6); w.add_layer_norm_rms_eps(1e-6)
    w.add_vocab_size(192400); w.add_tokenizer_model("no_vocab")
    Q8, F32 = gguf.GGMLQuantizationType.Q8_0, gguf.GGMLQuantizationType.F32
    w.add_file_type(gguf.LlamaFileType.MOSTLY_Q8_0)
    count = 0
    for pas in ("info", "data"):       # مرتين: الأحجام أول، ثم البيانات — بلا تحميل الموديل كله بالذاكرة
        for f in files:
            for name, v in tensors(os.path.join(src, f)):
                q = Q8 if v.ndim == 2 else F32
                if pas == "info":
                    shape = gguf.quant_shape_to_byte_shape(v.shape, q) if q is Q8 else v.shape
                    size = int(np.prod(shape)) * (1 if q is Q8 else 4)
                    w.add_tensor_info(name, shape, np.dtype(np.uint8 if q is Q8 else np.float32), size, raw_dtype=q)
                    count += 1
                else:
                    w.write_tensor_data(gguf.quants.quantize(v, q) if q is Q8 else np.ascontiguousarray(v))
        if pas == "info":
            if count != 434: raise SystemExit(f"عدد التنسرات {count} والمتوقع 434 — نسخة أوزان مختلفة")
            w.write_header_to_file(); w.write_kv_data_to_file(); w.write_ti_data_to_file()
    w.close(); os.replace(tmp, dst)
    print(f"✅ {dst} — {os.path.getsize(dst) / 1e9:.1f} GB")


if __name__ == "__main__":
    if len(sys.argv) != 3: raise SystemExit(__doc__)
    main(*sys.argv[1:])
