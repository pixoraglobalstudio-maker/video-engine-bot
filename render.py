import json
import math
import os
import subprocess
import wave
from PIL import Image, ImageDraw

FPS = 24

def get_audio_duration(wav_path):
    if not os.path.exists(wav_path):
        return None
    with wave.open(wav_path, "rb") as wf:
        return wf.getnframes() / float(wf.getframerate())

def clean_text(text):
    return " ".join(text.strip().split())

def format_srt_time(seconds):
    hrs = int(seconds // 3600)
    mins = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    millis = int(round((seconds - int(seconds)) * 1000))
    return f"{hrs:02}:{mins:02}:{secs:02},{millis:03}"

def draw_character(draw, style, char_type, cx, cy, frame_idx):
    bob = int(math.sin(frame_idx * 0.25) * 6)
    y = cy + bob

    if style == "rid-animations":
        draw.rounded_rectangle([cx - 40, y + 35, cx + 40, y + 150], radius=18, fill="#2563EB")
        draw.ellipse([cx - 35, y - 35, cx + 35, y + 35], fill="#FCD34D", outline="#111827", width=4)
        draw.rectangle([cx - 30, y - 42, cx + 30, y - 20], fill="#111827")
    else:
        head_color = "#9CA3AF" if "robot" in char_type else "#FFFFFF"
        draw.ellipse([cx - 30, y - 30, cx + 30, y + 30], fill=head_color, outline="#111827", width=4)
        draw.line([cx, y + 30, cx, y + 120], fill="#FFFFFF", width=5)
        arm_wave = int(math.cos(frame_idx * 0.2) * 18)
        draw.line([cx, y + 55, cx - 45, y + 90 + arm_wave], fill="#FFFFFF", width=5)
        draw.line([cx, y + 55, cx + 45, y + 90 - arm_wave], fill="#FFFFFF", width=5)
        draw.line([cx, y + 120, cx - 30, y + 185], fill="#FFFFFF", width=5)
        draw.line([cx, y + 120, cx + 30, y + 185], fill="#FFFFFF", width=5)

        if "tanya" in char_type:
            draw.ellipse([cx + 40, y - 65, cx + 65, y - 40], fill="#FACC15")

def main():
    print("[1/4] Membaca script.json...")
    with open("input/script.json", "r", encoding="utf-8") as f:
        data = json.load(f)

    style = data.get("style", "stikman-cerita")
    ratio = data.get("aspect_ratio", "16:9")
    width, height = (720, 1280) if ratio == "9:16" else (1280, 720)

    wav_path = "input/vo.wav"
    audio_dur = get_audio_duration(wav_path)

    scenes = data["scenes"]
    weights = [len(clean_text(s["text"]).split()) + s.get("pause", 1.0) * 2 for s in scenes]
    total_weight = sum(weights)
    total_dur = audio_dur if audio_dur else sum(w * 0.35 for w in weights)

    os.makedirs("frames", exist_ok=True)
    os.makedirs("output", exist_ok=True)
    srt_lines = []
    cur_time = 0.0
    frame_counter = 0

    print(f"[2/4] Membuat frame ({len(scenes)} adegan, total ~{total_dur:.1f}s)...")
    for idx, scene in enumerate(scenes, start=1):
        dur = (weights[idx - 1] / total_weight) * total_dur
        start_t = cur_time
        end_t = cur_time + dur
        cur_time = end_t

        text = clean_text(scene["text"])
        srt_lines.append(f"{idx}\n{format_srt_time(start_t)} --> {format_srt_time(end_t)}\n{text}\n")

        num_frames = max(1, int(round(dur * FPS)))
        print(f"  - Adegan {idx}/{len(scenes)}: {num_frames} frame")
        for f_i in range(num_frames):
            img = Image.new("RGB", (width, height), scene.get("bg_color", "#1E293B"))
            draw = ImageDraw.Draw(img)
            draw_character(draw, style, scene.get("character", ""), width // 2, height // 2 - 30, f_i)
            img.save(f"frames/frame_{frame_counter:05d}.png")
            frame_counter += 1

    print("[3/4] Menyimpan subtitle...")
    with open("output/subs.srt", "w", encoding="utf-8") as f:
        f.write("\n".join(srt_lines))

    print("[4/4] Menjalankan ffmpeg untuk merakit video...")
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error", "-stats",
        "-framerate", str(FPS),
        "-i", "frames/frame_%05d.png",
    ]
    if audio_dur:
        cmd += ["-i", wav_path]

    sub_filter = "subtitles=output/subs.srt:force_style='FontSize=20,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,BorderStyle=1,Outline=2,MarginV=35'"
    cmd += ["-vf", sub_filter, "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p"]
    if audio_dur:
        cmd += ["-c:a", "aac", "-shortest"]
    cmd += ["output/final_video.mp4"]

    subprocess.run(cmd, check=True)
    print("Selesai! Video tersimpan di output/final_video.mp4")

if __name__ == "__main__":
    main()
