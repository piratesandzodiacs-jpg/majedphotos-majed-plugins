#!/usr/bin/env python3
"""وصف إنجليزي قصير ← أنيميشن Lottie متجهي، بموديل OmniLottie على جهازك (بلا كرت شاشة وبلا رصيد).

  python3 42_lottie.py setup                                    # مرة وحدة: ينزّل ويضغط (~11GB مؤقت، 3.4GB دايم)
  python3 42_lottie.py gen "a golden star, spinning ..." out.json [--seed 1] [--tokens 1200] [--greedy]
  python3 42_lottie.py check out.json                           # هل فيه حركة فعلاً؟

المجلد: ~/.cache/majed-video/omnilottie (غيّره بـ OMNILOTTIE_HOME). كود فك التوكنز من مستودع OmniLottie (Apache-2.0)."""
import argparse, contextlib, io, json, os, subprocess, sys, time, urllib.request
from pathlib import Path

HOME = Path(os.environ.get("OMNILOTTIE_HOME", "~/.cache/majed-video/omnilottie")).expanduser()
GGUF, SRC, TOK, VENV = HOME / "omnilottie-q8.gguf", HOME / "src", HOME / "tokenizer.json", HOME / "venv"
HF = "https://huggingface.co"
# نسخ مثبتة: تحديث من برّا ما يغيّر اللي ينزل عند المستخدم
MODEL_REV = "10b0d6bb443a2c70eb6a6fae6400f571d9df29d6"
SPACE_REV = "6bee78ee80a34bb9e21d8bacf1b4ddf543588144"
QWEN_REV = "66285546d2b821cf421d4f5eb2576359d3770cd3"
BOS, EOS = 192398, 192399


def fetch(url, dst):
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists(): return
    part = dst.with_name(dst.name + ".part")
    subprocess.run(["curl", "-fsSL", "--retry", "8", "--retry-all-errors", "--retry-delay", "2", "-C", "-", "-o", str(part), url], check=True)
    part.touch()          # ملف فاضي من المصدر (بعض __init__.py): curl ممكن ما ينشئه
    part.rename(dst)


def setup():
    py = VENV / "bin/python"
    if not py.exists():
        subprocess.run([sys.executable, "-m", "venv", str(VENV)], check=True)
    print("① المكتبات…", flush=True)
    pip = [str(py), "-m", "pip", "-q", "install"]
    subprocess.run(pip + ["numpy", "gguf==0.19.0", "tokenizers<1", "llama-cpp-python==0.3.38"], check=True)
    # فك التوكنز يستورد torch — نسخة المعالج تكفي (على ماك النسخة العادية هي نسخة المعالج)
    subprocess.run(pip + ["torch"] + ([] if sys.platform == "darwin" else ["--index-url", "https://download.pytorch.org/whl/cpu"]), check=True)
    print("② كود فك التوكنز…", flush=True)
    api = json.load(urllib.request.urlopen(f"{HF}/api/spaces/OmniLottie/OmniLottie/revision/{SPACE_REV}"))
    for f in (s["rfilename"] for s in api["siblings"]):
        if f == "app.py" or (f.startswith("lottie/") and f.endswith(".py")):
            fetch(f"{HF}/spaces/OmniLottie/OmniLottie/resolve/{SPACE_REV}/{f}", SRC / f)
    fetch(f"{HF}/Qwen/Qwen2.5-VL-3B-Instruct/resolve/{QWEN_REV}/tokenizer.json", TOK)
    if not GGUF.exists():
        print("③ الأوزان 7.7GB…", flush=True)
        w = HOME / "weights"
        idx = "model.safetensors.index.json"
        fetch(f"{HF}/OmniLottie/OmniLottie/resolve/{MODEL_REV}/{idx}", w / idx)
        shards = sorted(set(json.loads((w / idx).read_text())["weight_map"].values()))
        for s in shards: fetch(f"{HF}/OmniLottie/OmniLottie/resolve/{MODEL_REV}/{s}", w / s)
        print("④ الضغط…", flush=True)
        subprocess.run([str(py), str(Path(__file__).with_name("42_lottie_convert.py")), str(w), str(GGUF)], check=True)
        for s in shards: (w / s).unlink()          # نزّلناها احنا وانضغطت — ما عاد لها لزوم
    print("✅ جاهز")


def decoder():
    """tokens_to_lottie_json من app.py الأصلي — بس الدوال اللي نحتاجها، بلا gradio ولا تنزيل موديل."""
    import ast
    sys.path.insert(0, str(SRC))
    keep = {"tokens_to_lottie_json", "fix_lottie_json"}
    tree = ast.parse((SRC / "app.py").read_text())
    tree.body = [n for n in tree.body if (isinstance(n, ast.FunctionDef) and n.name in keep)
                 or (isinstance(n, ast.ImportFrom) and (n.module or "").startswith("lottie."))]
    ns = {}
    exec(compile(tree, "omnilottie_app", "exec"), ns)
    # الأصل يكبّر اللوحة 10% دايم فتنزاح الرسمة عن النص — نرجّع المقاس إلا لو فيه شي طالع برّا فعلاً
    fix = ns["fix_lottie_json"]
    def centered(d):
        w, h = d["w"], d["h"]; d = fix(d)
        same = lambda v: max(512, int((v * 1.1 + 15) // 16 * 16))
        if (d["w"], d["h"]) == (same(w), same(h)): d["w"], d["h"] = int(w), int(h)
        return d
    ns["fix_lottie_json"] = centered
    # النصوص وأسماء التركيبات داخل اللوتي تنفك بمرمّز Qwen — نعطيه نفس الملف بدل مكتبة transformers كاملة
    from tokenizers import Tokenizer
    from lottie.objects.lottie_tokenize import LottieTensor
    tk = Tokenizer.from_file(str(TOK))
    class Tok:
        def decode(self, ids, skip_special_tokens=False):
            return tk.decode([ids] if isinstance(ids, int) else list(ids), skip_special_tokens=skip_special_tokens)
        def encode(self, text, **_): return tk.encode(text, add_special_tokens=False).ids
    LottieTensor.tokenizer = Tok()
    return ns["tokens_to_lottie_json"]


def motion(d):
    """عدد الخصائص المتحركة فعلاً (مفتاحين مختلفين فأكثر) — لوتي صحيح ممكن يطلع واقف."""
    n = 0
    def walk(o):
        nonlocal n
        if isinstance(o, dict):
            k = o.get("k")
            if o.get("a") == 1 and isinstance(k, list):
                vals = {json.dumps(x.get("s")) for x in k if isinstance(x, dict) and "s" in x}
                n += len(vals) > 1
            for v in o.values(): walk(v)
        elif isinstance(o, list):
            for v in o: walk(v)
    walk(d)
    return n


def gen(a):
    if not GGUF.exists(): raise SystemExit("ما انثبت بعد: python3 42_lottie.py setup")
    from llama_cpp import Llama
    from tokenizers import Tokenizer
    prompt = a.prompt[:1].upper() + a.prompt[1:]
    chat = ("<|im_start|>system\nYou are a Lottie animation expert.<|im_end|>\n"
            f"<|im_start|>user\nGenerate Lottie code: {prompt}<|im_end|>\n<|im_start|>assistant\n")
    ids = Tokenizer.from_file(str(TOK)).encode(chat, add_special_tokens=False).ids
    llm = Llama(str(GGUF), n_ctx=len(ids) + a.tokens + 8, n_threads=a.threads or os.cpu_count(), seed=a.seed, verbose=False,
                n_gpu_layers=-1 if sys.platform == "darwin" else 0)
    # نفس إعدادات OmniLottie الرسمية
    s = dict(temp=0.0) if a.greedy else dict(temp=a.temp, top_p=a.top_p, top_k=5)
    out, t0, done = [], time.time(), False
    for t in llm.generate(ids, repeat_penalty=1.0, min_p=0.0, **s):
        if t == EOS: done = True; break
        if not (t == BOS and not out): out.append(t)
        if len(out) >= a.tokens: break
        if len(out) % 100 == 0: print(f"\r  {len(out)} توكن…", end="", file=sys.stderr, flush=True)
    dt = time.time() - t0
    Path(a.out).with_suffix(".tokens.json").write_text(json.dumps(out))
    with contextlib.redirect_stdout(io.StringIO()): d = decoder()(out)
    d["nm"] = a.prompt[:80]
    Path(a.out).write_text(json.dumps(d, ensure_ascii=False))
    print(f"{'✅' if done else '⚠️ انقطع قبل النهاية (زد --tokens)'} {a.out} — {len(out)} توكن، {dt:.0f} ث ({len(out)/dt:.1f}/ث)، "
          f"{len(d['layers'])} طبقة، {motion(d)} خاصية متحركة، {(d['op']-d['ip'])/max(1,d['fr']):.1f} ث", flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="cmd", required=True)
    s.add_parser("setup")
    g = s.add_parser("gen"); g.add_argument("prompt"); g.add_argument("out")
    g.add_argument("--seed", type=int, default=1); g.add_argument("--tokens", type=int, default=1200)
    g.add_argument("--temp", type=float, default=.9); g.add_argument("--top-p", type=float, default=.25)
    g.add_argument("--threads", type=int); g.add_argument("--greedy", action="store_true")
    c = s.add_parser("check"); c.add_argument("file")
    a = p.parse_args()
    if a.cmd == "setup": return setup()
    if a.cmd == "check":
        d = json.loads(Path(a.file).read_text()); n = motion(d)
        print(f"{'✅' if n else '❌ واقف'} {len(d['layers'])} طبقة، {n} خاصية متحركة"); sys.exit(0 if n else 1)
    py = VENV / "bin/python"
    if Path(sys.prefix).resolve() != VENV.resolve() and py.exists():
        os.execv(str(py), [str(py), *sys.argv])
    gen(a)


if __name__ == "__main__":
    main()
