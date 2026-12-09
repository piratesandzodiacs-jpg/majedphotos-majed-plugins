"""Slow push-in over a rendered still clip: python3 push.py in.mp4 out_video.mp4 [cy]"""
import sys, subprocess, numpy as np, cv2
W, H, FPS = 2160, 3840, 30
cy = float(sys.argv[3]) if len(sys.argv) > 3 else 1900
rd = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', sys.argv[1], '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], stdout=subprocess.PIPE)
wr = subprocess.Popen(['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                       '-c:v', 'libx264', '-preset', 'medium', '-crf', '16', '-pix_fmt', 'yuv420p', sys.argv[2]], stdin=subprocess.PIPE)
n = 0
while True:
    b = rd.stdout.read(W * H * 3)
    if len(b) < W * H * 3: break
    f = np.frombuffer(b, np.uint8).reshape(H, W, 3)
    x = min(1, n / 150); z = 1 + 0.07 * (x * x * (3 - 2 * x) * 0.4 + x * 0.6)
    M = np.float32([[z, 0, W / 2 * (1 - z)], [0, z, cy * (1 - z)]])
    wr.stdin.write(cv2.warpAffine(f, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT).tobytes()); n += 1
wr.stdin.close(); wr.wait(); print('frames', n)
