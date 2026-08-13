import base64
import json
import os
import time
from dotenv import load_dotenv
import requests

# Import MoviePy safely supporting both MoviePy v1.x and MoviePy v2.x
try:
    from moviepy.editor import VideoFileClip, AudioFileClip, concatenate_videoclips, vfx
except (ImportError, ModuleNotFoundError):
    from moviepy import VideoFileClip, AudioFileClip, concatenate_videoclips, vfx

# ==========================================
# SETUP & API CONFIGURATION
# ==========================================
load_dotenv()
API_KEY = os.getenv("OPENROUTER_API_KEY")

if not API_KEY:
    raise ValueError("API Key missing! Please set OPENROUTER_API_KEY in your .env file.")

MODEL_NAME = "bytedance/seedance-1-5-pro"
TARGET_FPS = 30
API_REQUEST_SIZE = "1280x720"
FINAL_HEIGHT = 1080

API_MIN_DURATION = 4
API_MAX_DURATION = 12

LOCAL_AUDIO_PATH = "audio3.mp3"
FINAL_OUTPUT_NAME = "perfect_sync_owl_animation_1080p.mp4"

# Strict speed limits to preserve natural motion without video distortion
MAX_SPEED_FACTOR = 1.15
MIN_SPEED_FACTOR = 0.85

POLL_INTERVAL_SECONDS = 15
POLL_MAX_ATTEMPTS = 45

FALLBACK_RATE_USD_PER_SECOND = 0.04
USD_TO_INR = 96.0

# ==========================================
# TIMELINE DEFINITION (9 SEGMENTS: frame7 -> frame16)
# Target durations are weighted according to scene complexity and narration pacing.
# ==========================================
STATEMENT_SEGMENTS_BASE = [
    {
        "start_image": "frame7.jpeg",
        "end_image": "frame8.jpeg",
        "action_prompt": "Camera slowly and steadily pans right, transitioning light smoothly across the workspace display at a natural narration pace.",
        "weight": 5.0,
    },
    {
        "start_image": "frame8.jpeg",
        "end_image": "frame9.jpeg",
        "action_prompt": "Smooth and gradual camera glide highlighting the sub-agent architecture diagram on the monitor, matching natural speaking speed.",
        "weight": 5.0,
    },
    {
        "start_image": "frame9.jpeg",
        "end_image": "frame10.jpeg",
        "action_prompt": "Camera slides horizontally at a calm, natural speed to reveal the harness comparison split-screen display.",
        "weight": 4.0,
    },
    {
        "start_image": "frame10.jpeg",
        "end_image": "frame11.jpeg",
        "action_prompt": "Seamless and steady camera transition sliding right to the owl presenting the 6x benchmark improvement chart.",
        "weight": 6.0,
    },
    {
        "start_image": "frame11.jpeg",
        "end_image": "frame12.jpeg",
        "action_prompt": "Camera zooms out smoothly and gradually to reveal the multi-screen monitoring control room setup.",
        "weight": 8.0,
    },
    {
        "start_image": "frame12.jpeg",
        "end_image": "frame13.jpeg",
        "action_prompt": "Camera gently pans left into a quiet night scene where the owl contemplates the AI node network diagram.",
        "weight": 5.0,
    },
    {
        "start_image": "frame13.jpeg",
        "end_image": "frame14.jpeg",
        "action_prompt": "Lighting shifts gracefully as warning lights activate softly and smoke gently rises from the overloaded board.",
        "weight": 6.0,
    },
    {
        "start_image": "frame14.jpeg",
        "end_image": "frame15.jpeg",
        "action_prompt": "Camera pans left smoothly and naturally to the owl looking perplexed at the flowchart on the monitor.",
        "weight": 5.0,
    },
    {
        "start_image": "frame15.jpeg",
        "end_image": "frame16.jpeg",
        "action_prompt": "Lighting brightens warmly as camera shifts smoothly into the workshop showing mechanical gear machinery moving at a realistic speed.",
        "weight": 8.0,
    },
]

# Style & Pacing lock prompt: ensures natural animation speed, no character drift, no video glitches
STYLE_LOCK_SUFFIX = (
    " Keep the main owl character with a brown head, round glasses, and a green "
    "striped sweater completely identical in proportion, color, facial shape, and sweater pattern across "
    "the entire clip. Maintain a consistent flat 2D vector illustration artwork style throughout. "
    "Animation speed, character movement, and transition motion MUST be natural, steady, and paced to match real-time human narration. "
    "AVOID: hyper-fast motion, rapid zooming, character morphing, extra limbs, flickering, sudden cuts, glitching."
)

CONSISTENCY_SEED = 42

# ==========================================
# MOVIEPY CROSS-VERSION COMPATIBILITY HELPERS
# ==========================================
def apply_speed_change(clip, speed_factor):
    """Retimes video clip speed safely across MoviePy v1 and v2."""
    if hasattr(clip, "with_effects") and hasattr(vfx, "MultiplySpeed"):
        return clip.with_effects([vfx.MultiplySpeed(speed_factor)])
    elif hasattr(vfx, "time_stretch"):
        return clip.fx(vfx.time_stretch, 1.0 / speed_factor)
    elif hasattr(vfx, "speedx"):
        return clip.fx(vfx.speedx, speed_factor)
    else:
        return clip.fl_time(lambda t: t * speed_factor, apply_to=["mask", "video", "audio"])

def resize_clip_height(clip, height):
    """Resizes video clip height safely across MoviePy v1 and v2."""
    if hasattr(clip, "resized"):
        return clip.resized(height=height)
    elif hasattr(clip, "resize"):
        return clip.resize(height=height)
    return clip

def attach_audio(clip, audio):
    """Attaches audio track safely across MoviePy v1 and v2."""
    if hasattr(clip, "with_audio"):
        return clip.with_audio(audio)
    elif hasattr(clip, "set_audio"):
        return clip.set_audio(audio)
    return clip

def slice_clip(clip, start_time, end_time):
    """Subclips video safely across MoviePy v1 and v2."""
    if hasattr(clip, "subclipped"):
        return clip.subclipped(start_time, end_time)
    elif hasattr(clip, "subclip"):
        return clip.subclip(start_time, end_time)
    return clip

def set_clip_fps(clip, fps):
    """Sets clip FPS safely across MoviePy v1 and v2."""
    if hasattr(clip, "with_fps"):
        return clip.with_fps(fps)
    elif hasattr(clip, "set_fps"):
        return clip.set_fps(fps)
    return clip

# ==========================================
# UTILITIES & VIDEO GENERATION
# ==========================================
def clamp_api_duration(target_duration):
    """Rounds target duration to nearest integer for API request to generate native speed video."""
    return max(API_MIN_DURATION, min(API_MAX_DURATION, round(target_duration)))

def retime_clip_to_exact_duration(input_path, target_duration, output_path, fps=TARGET_FPS):
    """
    Fine-tunes clip duration to target duration.
    Because the API renders at rounded integer duration (e.g. 7.0s for a 6.83s target),
    the speed adjustment is micro (< 3%), preserving 100% natural motion and smooth visual transitions.
    """
    clip = VideoFileClip(input_path)
    clip = set_clip_fps(clip, fps)

    if abs(clip.duration - target_duration) < 0.01:
        clip.close()
        if input_path != output_path:
            os.replace(input_path, output_path)
        return output_path

    speed_factor = clip.duration / target_duration
    clamped_factor = max(MIN_SPEED_FACTOR, min(MAX_SPEED_FACTOR, speed_factor))

    retimed = apply_speed_change(clip, clamped_factor)
    retimed.write_videofile(
        output_path,
        fps=fps,
        codec="libx264",
        audio_codec="aac",
        ffmpeg_params=["-crf", "18", "-preset", "slow", "-pix_fmt", "yuv420p"],
        logger=None,
    )
    retimed.close()
    clip.close()

    if os.path.exists(input_path) and input_path != output_path:
        os.remove(input_path)

    return output_path

def encode_file_to_base64(file_path):
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"Missing image file: '{file_path}'")
    ext = os.path.splitext(file_path)[1].lower().replace(".", "")
    mime = f"image/{'jpeg' if ext in ['jpg', 'jpeg'] else ext}"
    with open(file_path, "rb") as file_obj:
        encoded = base64.b64encode(file_obj.read()).decode("utf-8")
        return f"data:{mime};base64,{encoded}"

def extract_cost_usd(status_data, api_duration):
    for path in (("usage", "cost"), ("usage", "total_cost"), ("cost",)):
        node = status_data
        try:
            for key in path:
                node = node[key]
            if isinstance(node, (int, float)):
                return float(node)
        except (KeyError, TypeError):
            continue
    return FALLBACK_RATE_USD_PER_SECOND * api_duration

def generate_segment(start_image_path, end_image_path, action_prompt, exact_duration, index):
    final_filename = f"temp_segment_{index}.mp4"

    # Reuse cached segment if available and within matching duration
    if os.path.exists(final_filename):
        try:
            cached_clip = VideoFileClip(final_filename)
            duration_diff = abs(cached_clip.duration - exact_duration)
            cached_clip.close()
            if duration_diff < 0.1:
                print(f"⚡ Segment {index + 1} cached file found ({final_filename}). Skipping API generation.")
                return final_filename, 0.0
        except Exception:
            pass

    encoded_start = encode_file_to_base64(start_image_path)
    encoded_end = encode_file_to_base64(end_image_path)

    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json",
    }

    prompt_text = f"{action_prompt} Seamless transition from first_frame to last_frame.{STYLE_LOCK_SUFFIX}"
    api_duration = clamp_api_duration(exact_duration)

    payload = {
        "model": MODEL_NAME,
        "prompt": prompt_text,
        "frame_images": [
            {"type": "image_url", "image_url": {"url": encoded_start}, "frame_type": "first_frame"},
            {"type": "image_url", "image_url": {"url": encoded_end}, "frame_type": "last_frame"},
        ],
        "generate_audio": False,
        "duration": api_duration,
        "size": API_REQUEST_SIZE,
        "seed": CONSISTENCY_SEED,
    }

    print(f"  Sending request to API (native API duration: {api_duration}s for target: {exact_duration:.2f}s)...")
    try:
        response = requests.post("https://openrouter.ai/api/v1/videos", headers=headers, json=payload, timeout=60)
    except requests.RequestException as exc:
        print(f"❌ Segment {index + 1} request error: {exc}")
        return None, 0.0

    if response.status_code not in [200, 202]:
        print(f"❌ Segment {index + 1} API rejection ({response.status_code}): {response.text}")
        return None, 0.0

    result = response.json()
    polling_url = result.get("polling_url")
    job_id = result.get("id")

    if not polling_url:
        print(f"❌ Segment {index + 1}: Missing polling URL in response.")
        return None, 0.0

    print(f"  Job ID: {job_id}. Polling progress every {POLL_INTERVAL_SECONDS}s...")
    for attempt in range(1, POLL_MAX_ATTEMPTS + 1):
        time.sleep(POLL_INTERVAL_SECONDS)
        try:
            poll_resp = requests.get(url=polling_url, headers=headers, timeout=30)
            if poll_resp.status_code != 200:
                continue

            status_data = poll_resp.json()
            status = status_data.get("status")

            if status == "completed":
                cost_usd = extract_cost_usd(status_data, api_duration)
                urls = status_data.get("unsigned_urls", [])
                download_url = urls[0] if urls else f"https://openrouter.ai/api/v1/videos/{job_id}/content?index=0"

                print(f"  Downloading rendered video payload...")
                video_resp = requests.get(
                    download_url,
                    headers=({"Authorization": f"Bearer {API_KEY}"} if "openrouter.ai" in download_url else None),
                    timeout=120,
                )

                if video_resp.status_code != 200:
                    print(f"❌ Segment {index + 1} video download failed with status {video_resp.status_code}.")
                    return None, 0.0

                raw_filename = f"temp_segment_raw_{index}.mp4"
                with open(raw_filename, "wb") as f:
                    f.write(video_resp.content)

                print(f"  Micro-retiming segment ({api_duration}s -> {exact_duration:.2f}s) to guarantee natural motion speed...")
                output_path = retime_clip_to_exact_duration(raw_filename, exact_duration, final_filename)
                return output_path, cost_usd

            elif status == "failed":
                print(f"❌ Segment {index + 1} generation failed on server.")
                return None, 0.0

            else:
                print(f"  Attempt {attempt}/{POLL_MAX_ATTEMPTS}: Status is '{status}'...")
        except requests.RequestException as exc:
            print(f"  Attempt {attempt}/{POLL_MAX_ATTEMPTS}: Request warning: {exc}")

    print(f"❌ Segment {index + 1} timed out after {POLL_MAX_ATTEMPTS} polling attempts.")
    return None, 0.0

# ==========================================
# MAIN EXECUTION ROUTINE
# ==========================================
if __name__ == "__main__":
    if not os.path.exists(LOCAL_AUDIO_PATH):
        raise FileNotFoundError(f"Missing master audio asset: '{LOCAL_AUDIO_PATH}'")

    # 1. Load Audio file - 100% UNTOUCHED AUDIO PLAYBACK SPEED (1.0x native pitch & speed)
    master_audio = AudioFileClip(LOCAL_AUDIO_PATH)
    total_audio_duration = master_audio.duration

    print("==========================================================")
    print("🎬 OWLANIMATION PERFECT-SYNC PIPELINE")
    print(f"🔊 Master Audio: '{LOCAL_AUDIO_PATH}' (1.0x Native Speed)")
    print(f"⏱️ Master Audio Duration: {total_audio_duration:.2f}s ({int(total_audio_duration//60)}m {total_audio_duration%60:.1f}s)")
    print(f"🎞️ Segment Count: {len(STATEMENT_SEGMENTS_BASE)} (frame7.jpeg to frame16.jpeg)")
    print("==========================================================\n")

    # 2. Compute exact target durations for each segment matching narration pacing
    total_weight = sum(seg["weight"] for seg in STATEMENT_SEGMENTS_BASE)
    STATEMENT_SEGMENTS = []
    
    for seg in STATEMENT_SEGMENTS_BASE:
        target_dur = (seg["weight"] / total_weight) * total_audio_duration
        STATEMENT_SEGMENTS.append({
            "start_image": seg["start_image"],
            "end_image": seg["end_image"],
            "action_prompt": seg["action_prompt"],
            "duration": target_dur,
        })

    generated_video_paths = []
    total_cost_usd = 0.0

    # 3. Generate & render video clips natively matching target duration
    for i, unit in enumerate(STATEMENT_SEGMENTS):
        print(f"🚀 Rendering Segment {i + 1}/{len(STATEMENT_SEGMENTS)}: [{unit['start_image']} ➡️ {unit['end_image']}] (Target Duration: {unit['duration']:.2f}s)")
        clip_path, cost_usd = generate_segment(
            start_image_path=unit["start_image"],
            end_image_path=unit["end_image"],
            action_prompt=unit["action_prompt"],
            exact_duration=unit["duration"],
            index=i,
        )
        if clip_path:
            generated_video_paths.append(clip_path)
            total_cost_usd += cost_usd
        else:
            print(f"🛑 Process halted due to video generation failure at Segment {i + 1}.")
            master_audio.close()
            exit(1)

    # 4. Concatenate clips and overlay untouched audio track
    if len(generated_video_paths) == len(STATEMENT_SEGMENTS):
        print("\n🎬 Concatenating video clips & overlaying 1.0x speed master audio track...")
        
        video_clips = [set_clip_fps(VideoFileClip(path), TARGET_FPS) for path in generated_video_paths]
        concat_video = concatenate_videoclips(video_clips, method="compose")
        concat_video = resize_clip_height(concat_video, FINAL_HEIGHT)
        
        # Lock duration to exact minimum to guarantee audio & video sync end simultaneously
        final_duration = min(concat_video.duration, master_audio.duration)
        sliced_video = slice_clip(concat_video, 0, final_duration)
        sliced_audio = slice_clip(master_audio, 0, final_duration)
        
        final_video = attach_audio(sliced_video, sliced_audio)

        print(f"💾 Exporting final synchronized video: {FINAL_OUTPUT_NAME} at 1080p ({TARGET_FPS} FPS)...")
        final_video.write_videofile(
            FINAL_OUTPUT_NAME,
            fps=TARGET_FPS,
            codec="libx264",
            audio_codec="aac",
            ffmpeg_params=["-pix_fmt", "yuv420p", "-crf", "18", "-preset", "slow"],
        )

        # Cleanup video & audio objects
        for clip in video_clips:
            clip.close()
        concat_video.close()
        master_audio.close()
        final_video.close()

        # Cleanup raw segment files
        for video_path in generated_video_paths:
            if os.path.exists(video_path):
                os.remove(video_path)

        total_cost_inr = total_cost_usd * USD_TO_INR
        print("\n==========================================================")
        print("🎉 ANIMATION & AUDIO SPEED FULLY PRESERVED & SYNCED!")
        print(f"📁 Output File: {FINAL_OUTPUT_NAME}")
        print(f"🔊 Audio Playback Speed: 1.0x (Untouched original master audio)")
        print(f"⏱️ Total Video Length: {final_duration:.2f} seconds")
        print(f"💰 Total API Cost: ${total_cost_usd:.4f} (≈ ₹{total_cost_inr:.2f})")
        print("==========================================================")
