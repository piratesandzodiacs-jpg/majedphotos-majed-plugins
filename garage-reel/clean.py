"""Clean beat-cut reel, no on-screen text (car-showroom style).

Fast cuts in the opening, then one cut per beat; slow push-in on every shot;
ends on a black card with the logo and the account handle.

python3 clean.py --clips DIR --audio song.mp3 --logo logo.png --handle @name [--phone "+968 ..."]
                 [--length 13] [--end 4] [--out out/reel-clean.mp4]
"""
import argparse, glob, json, os, shutil, subprocess, tempfile
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS, SR = 1080, 1920, 30, 22050
FONT = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'


def run(cmd):
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)


def duration(path):
    out = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'json', path],
                         capture_output=True, text=True, check=True).stdout
    return float(json.loads(out)['format']['duration'])


# ---------------- beats ----------------
def beats(audio, start=0.0, length=30.0):
    """Beat times (s, relative to start): spectral-flux onsets at ~3 ms resolution, tempo from the
    autocorrelation peak refined over 4 and 8 beats, and the phase that puts the most onsets on the grid.
    (A 23 ms hop is too coarse: on a 105 BPM track it read 103.4 BPM and the grid drifted 0.2 s by beat 22.)"""
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-ss', str(start), '-t', str(length), '-i', audio,
                          '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-'], capture_output=True, check=True).stdout
    y = np.frombuffer(raw, np.float32)
    hop, n = 64, 1024
    frames = np.lib.stride_tricks.sliding_window_view(y, n)[::hop] * np.hanning(n)
    mag = np.log1p(np.abs(np.fft.rfft(frames, axis=1)))
    flux = np.maximum(np.diff(mag, axis=0), 0).sum(1)
    flux = (flux - flux.mean()) / (flux.std() + 1e-9)
    fr = SR / hop
    ac = np.correlate(flux, flux, 'full')[len(flux) - 1:]

    def peak(lo, hi):  # autocorrelation peak with parabolic interpolation
        k = lo + int(np.argmax(ac[lo:hi]))
        if 0 < k < len(ac) - 1:
            a, b, c = ac[k - 1], ac[k], ac[k + 1]
            if a - 2 * b + c != 0:
                return k + 0.5 * (a - c) / (a - 2 * b + c)
        return float(k)

    p = peak(int(fr * 60 / 180), int(fr * 60 / 70))  # 70..180 BPM
    for m in (4, 8):  # the same peak several beats out pins the period far more precisely
        if p * m + fr * 0.03 < len(ac):
            p = peak(int(p * m - fr * 0.03), int(p * m + fr * 0.03) + 1) / m
    P = p / fr
    w = max(1, int(round(0.012 * fr)))
    dur = len(flux) / fr

    def on_grid(ph):
        idx = ((ph + np.arange(int((dur - ph) / P)) * P) * fr).astype(int)
        return np.mean([flux[max(0, j - w):j + w + 1].max() for j in idx if j < len(flux)])

    phs = np.arange(0, P, 0.002)
    ph = phs[int(np.argmax([on_grid(x) for x in phs]))]
    bt = ph + np.arange(int((dur - ph) / P) + 1) * P
    return bt, 60 / P


def extend_song(audio, start, at, bars, beat, out):
    """Play the song to `at`, repeat the `bars` bars just before it, then carry on to the song's own ending.
    The repeat keeps the bar phase, so the montage audio is untouched and the ending lands later."""
    sr = 44100
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', audio, '-ac', '2', '-ar', str(sr), '-f', 'f32le', '-'],
                         capture_output=True, check=True).stdout
    y = np.frombuffer(raw, np.float32).reshape(-1, 2)
    X = int(round((start + at) * sr)); L = int(round(4 * bars * beat * sr)); R = X - L
    cf = int(0.012 * sr)  # short crossfade into the repeat; the joint back to the song is seamless by construction
    r = np.linspace(0, 1, cf, dtype=np.float32)[:, None]
    rep = y[R:X].copy()
    rep[:cf] = y[X:X + cf] * np.cos(r * np.pi / 2) + y[R:R + cf] * np.sin(r * np.pi / 2)
    z = np.concatenate([y[:X], rep, y[X:]])
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'f32le', '-ar', str(sr), '-ac', '2', '-i', '-', out],
                   input=z.astype(np.float32).tobytes(), check=True)
    return len(z) / sr


def loop_song(audio, start, at, beat, length, out, fade=1.4):
    """Play the song to `at`, then loop the bar just before it for `length` s and fade out.
    Leaves out the song's own ending (here: a stop and one stray hit that sounded odd on the end card)."""
    sr = 44100
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', audio, '-ac', '2', '-ar', str(sr), '-f', 'f32le', '-'],
                         capture_output=True, check=True).stdout
    y = np.frombuffer(raw, np.float32).reshape(-1, 2)
    X = int(round((start + at) * sr)); L = int(round(4 * beat * sr)); R = X - L
    cf = int(0.012 * sr)
    r = np.linspace(0, 1, cf, dtype=np.float32)[:, None]
    bar_ = y[R:X].copy()  # every joint goes from the end of this bar back to its start
    bar_[:cf] = y[X:X + cf] * np.cos(r * np.pi / 2) + y[R:R + cf] * np.sin(r * np.pi / 2)
    need = int(round(length * sr))
    tail = np.concatenate([bar_] * (need // len(bar_) + 1))[:need]
    nf = int(fade * sr)
    tail[-nf:] *= np.linspace(1, 0, nf, dtype=np.float32)[:, None] ** 2
    z = np.concatenate([y[:X], tail])
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'f32le', '-ar', str(sr), '-ac', '2', '-i', '-', out],
                   input=z.astype(np.float32).tobytes(), check=True)


def end_background(src, secs, out):
    """End-card background from a shop clip: slowed, blurred, darkened, so the type reads on it."""
    n = int(round(secs * FPS))
    d = duration(src)
    vf = ('scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d,setpts=%.3f*PTS,fps=%d,'
          'gblur=sigma=12,eq=brightness=-0.06:saturation=0.75,setsar=1') % (W, H, W, H, max(1.0, secs / (d - 0.1)), FPS)
    run(['ffmpeg', '-v', 'error', '-y', '-i', src, '-frames:v', str(n), '-vf', vf, '-an',
         '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '16', '-pix_fmt', 'yuv420p', '-r', str(FPS), out])


# ---------------- shot picking ----------------
def clip_scores(path, step=0.25):
    """Sharpness per sampled time (higher = crisper, less motion blur)."""
    d = duration(path)
    tmp = tempfile.mkdtemp()
    run(['ffmpeg', '-v', 'error', '-i', path, '-vf', 'fps=%g,scale=180:-2' % (1 / step), os.path.join(tmp, '%05d.png')])
    sc = []
    for f in sorted(glob.glob(os.path.join(tmp, '*.png'))):
        g = np.asarray(Image.open(f).convert('L'), np.float32)
        lap = 4 * g[1:-1, 1:-1] - g[:-2, 1:-1] - g[2:, 1:-1] - g[1:-1, :-2] - g[1:-1, 2:]
        bright = g.mean()
        sc.append(lap.var() * (0.3 if bright < 25 else 1.0))  # dark frames lose
    shutil.rmtree(tmp)
    return d, np.array(sc), step


def plan(clips, cut_lengths, order=None):
    """Assign each cut a (clip, in-point): the --order sequence (else round-robin), sharpest unused window each time.
    Runs of the same clip get their in-points in chronological order so they read as rhythmic jump cuts."""
    info = {c: clip_scores(c) for c in clips}
    used = {c: [] for c in clips}
    seq = []
    for i in range(len(cut_lengths)):
        if order:
            tok = order[i % len(order)]
            hit = [c for c in clips if tok in os.path.basename(c)]
            assert hit, 'no clip matches %r' % tok
            seq.append(hit[0])
        else:
            seq.append(clips[i % len(clips)])
    shots = []
    for i, L in enumerate(cut_lengths):
        c = seq[i]
        d, sc, step = info[c]
        best, bt = -1, 0.0
        for k in range(len(sc)):
            t = k * step
            if t + L > d - 0.05:
                break
            gap = min((abs(t - u) for u in used[c]), default=99.0)
            # sharpness, but a window close to one already used is penalised (fully blocked when overlapping)
            win = sc[k:k + max(1, int(L / step))].mean() * min(1.0, gap / max(L, 0.8)) ** 2
            if win > best:
                best, bt = win, t
        used[c].append(bt)
        shots.append((c, bt, L))
    i = 0
    while i < len(shots):
        j = i
        while j + 1 < len(shots) and shots[j + 1][0] == shots[i][0]:
            j += 1
        ins = sorted(s[1] for s in shots[i:j + 1])
        for k in range(i, j + 1):
            shots[k] = (shots[k][0], ins[k - i], shots[k][2])
        i = j + 1
    return shots


# ---------------- render ----------------
def render_shot(src, t0, n, out, idx, punch=0.0):
    """n = exact frame count of this shot (from absolute cut times, so cuts never drift off the beat)."""
    n = max(2, n)
    z0, z1 = (1.00, 1.06) if idx % 2 == 0 else (1.07, 1.01)  # alternate push-in / pull-out
    z0, z1 = z0 + punch, z1 + punch  # tighter framing when the same clip repeats
    vf = ('scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d,'
          "zoompan=z='%f+(%f)*on/%d':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s=%dx%d:fps=%d,"
          'eq=contrast=1.06:saturation=1.08,setsar=1') % (W, H, W, H, z0, z1 - z0, n, W, H, FPS)
    run(['ffmpeg', '-v', 'error', '-y', '-ss', '%.3f' % t0, '-i', src, '-frames:v', str(n), '-vf', vf, '-an',
         '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '14', '-pix_fmt', 'yuv420p', '-r', str(FPS), out])


def end_card(logo, handle, phone, secs, out, tmp):
    frames_dir = os.path.join(tmp, 'end'); os.makedirs(frames_dir)
    lg = Image.open(logo).convert('RGBA') if logo else None
    if lg:
        w = 520; lg = lg.resize((w, int(lg.height * w / lg.width)), Image.LANCZOS)
    f1 = ImageFont.truetype(FONT, 46); f2 = ImageFont.truetype(FONT, 34)
    n = int(secs * FPS)
    for i in range(n):
        t = i / FPS
        c = Image.new('RGBA', (W, H), (0, 0, 0, 255))
        p = min(1.0, t / 0.35); e = 1 - (1 - p) ** 3
        if lg:
            s = 1.12 - 0.12 * e
            im = lg.resize((int(lg.width * s), int(lg.height * s)), Image.BICUBIC)
            im.putalpha(im.getchannel('A').point(lambda v: int(v * e)))
            c.alpha_composite(im, ((W - im.width) // 2, 820 - im.height // 2))
        q = max(0.0, min(1.0, (t - 0.35) / 0.3))
        d = ImageDraw.Draw(c)
        for txt, f, y in ((handle, f1, 1130), (phone, f2, 1200)):
            if txt and q > 0:
                bw = d.textlength(txt, font=f)
                d.text(((W - bw) / 2, y + (1 - q) * 20), txt, font=f, fill=(255, 255, 255, int(255 * q)))
        c.convert('RGB').save(os.path.join(frames_dir, '%04d.png' % (i + 1)))
    run(['ffmpeg', '-v', 'error', '-y', '-framerate', str(FPS), '-i', os.path.join(frames_dir, '%04d.png'),
         '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '14', '-pix_fmt', 'yuv420p', out])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--clips', required=True); ap.add_argument('--audio', required=True)
    ap.add_argument('--audio-start', type=float, default=0.0)
    ap.add_argument('--logo'); ap.add_argument('--handle', default=''); ap.add_argument('--phone', default='')
    ap.add_argument('--length', type=float, default=13.0, help='seconds of footage before the end card')
    ap.add_argument('--end', type=float, default=4.0)
    ap.add_argument('--order', help='comma list, one clip-name fragment per shot (cycles); default round-robin')
    ap.add_argument('--extend-bars', type=int, default=0,
                    help='repeat this many bars under the end card so the whole song plays and ends with the video '
                         '(the end card then lasts until the song ends; --end is ignored)')
    ap.add_argument('--loop-end', action='store_true',
                    help='under the end card, loop the bar before it and fade out (leaves out the song\'s own ending)')
    ap.add_argument('--end-bg', help='clip-name fragment: blurred shop footage behind the end card instead of black')
    ap.add_argument('--out', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), 'out/reel-clean.mp4'))
    a = ap.parse_args()

    clips = sorted(p for p in glob.glob(os.path.join(a.clips, '*')) if p.lower().endswith(('.mp4', '.mov', '.m4v')))
    assert clips, 'no clips found'
    bt, bpm = beats(a.audio, a.audio_start, a.length + a.end + 2)
    print('tempo %.1f BPM, %d beats' % (bpm, len(bt)))

    # cut points: opening burst on half beats, then one per beat, end card lands on a beat
    beat = 60 / bpm
    cuts = [0.0]
    first = bt[bt > 0.05][0] if (bt > 0.05).any() else beat
    burst_end = first + 3 * beat
    if first > 0.45:  # long lead-in before the first beat: split it once
        cuts.append(round(first - beat / 2, 3))
    t = first; cuts.append(t)
    while t + beat / 2 < burst_end - 1e-3: t += beat / 2; cuts.append(round(t, 3))
    for b in bt:
        if b > burst_end - 1e-3 and b < a.length: cuts.append(float(b))
    end_at = float(bt[np.argmin(np.abs(bt - a.length))])
    audio = a.audio
    if a.loop_end:
        audio = os.path.join(tempfile.mkdtemp(), 'song.wav')
        loop_song(a.audio, a.audio_start, end_at, beat, a.end, audio)
        print('end card %.2fs: the last bar loops and fades out' % a.end)
    elif a.extend_bars:
        audio = os.path.join(tempfile.mkdtemp(), 'song.wav')
        song_len = extend_song(a.audio, a.audio_start, end_at, a.extend_bars, beat, audio)
        a.end = song_len - a.audio_start - end_at
        print('song extended by %d bar(s): plays to its own ending; end card %.2fs' % (a.extend_bars, a.end))
    else:
        left = duration(a.audio) - a.audio_start - end_at
        if left < a.end:  # like the reference reel: the end card holds on in silence after the song
            print('song ends %.2fs into the end card; padding the rest with silence' % left)
    cuts = sorted(set(round(c, 3) for c in cuts if c < end_at - 0.15)) + [end_at]
    lengths = np.diff(cuts)
    print('%d shots, end card at %.2fs' % (len(lengths), end_at))

    order = [s.strip() for s in a.order.split(',') if s.strip()] if a.order else None
    shots = plan(clips, lengths, order)
    tmp = tempfile.mkdtemp()
    parts = []
    fb = [int(round(c * FPS)) for c in cuts]  # frame index of every cut: rounding never accumulates
    rep = 0
    for i, (src, t0, L) in enumerate(shots):
        rep = rep + 1 if i and shots[i - 1][0] == src else 0
        p = os.path.join(tmp, '%03d.mp4' % i)
        render_shot(src, t0, fb[i + 1] - fb[i], p, i, punch=0.14 * (rep % 2)); parts.append(p)
        print('  %5.2fs  %-28s in %.2f  len %.2f' % (cuts[i], os.path.basename(src), t0, L))
    # timing for overlays (kinetic.py): every cut, the end-card start, the beat
    with open(os.path.splitext(a.out)[0] + '.json', 'w') as f:
        json.dump({'cuts': [round(float(c), 3) for c in cuts], 'beat': round(beat, 4),
                   'burst_end': round(float(burst_end), 3), 'end': round(end_at, 3),
                   'clips': [os.path.basename(s[0]) for s in shots]}, f, indent=1)
    ec = os.path.join(tmp, 'end.mp4')
    if a.end_bg:
        hit = [c for c in clips if a.end_bg in os.path.basename(c)]
        assert hit, 'no clip matches --end-bg %r' % a.end_bg
        end_background(hit[0], int(a.end * FPS) / FPS, ec)
    else:
        end_card(a.logo, a.handle, a.phone, a.end, ec, tmp)
    parts.append(ec)
    with open(os.path.join(tmp, 'list.txt'), 'w') as f:
        f.writelines("file '%s'\n" % p for p in parts)
    total = (fb[-1] + int(a.end * FPS)) / FPS
    # an extended song ends on its own; otherwise fade out the last 1.2 s
    fade = '' if (a.extend_bars or a.loop_end) else ',afade=t=out:st=%.3f:d=1.2' % (total - 1.2)
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', os.path.join(tmp, 'list.txt'),
         '-ss', str(a.audio_start), '-i', audio, '-map', '0:v', '-map', '1:a', '-t', '%.3f' % total,
         '-af', 'apad' + fade, '-c:v', 'libx264', '-preset', 'slow', '-crf', '17',
         '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', a.out])
    shutil.rmtree(tmp)
    print('done', a.out, '%.2fs' % total)


if __name__ == '__main__':
    main()
