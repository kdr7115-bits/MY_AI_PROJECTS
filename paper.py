import os
import sys
from moviepy import VideoFileClip, AudioFileClip, concatenate_videoclips
import moviepy.video.fx as vfx

# File configuration
SCENE_FILES = ["1.mp4", "2.mp4", "3.mp4"]
AUDIO_FILE = "audio2.mp3"
OUTPUT_FILE = "final_synced_video.mp4"

# Timestamps in seconds for each scene segment based on audio2.mp3 narration:
SCENE_TIMINGS = [
    {"start": 0.0, "end": 10.5},   # Scene 1: Player / Michael Jordan bio
    {"start": 10.5, "end": 16.0},  # Scene 2: Strategy board / plays
    {"start": 16.0, "end": None}   # Scene 3: Titles, gold, empty court to end
]

def verify_files():
    """Verify that all required video and audio assets exist."""
    missing = [f for f in SCENE_FILES + [AUDIO_FILE] if not os.path.exists(f)]
    if missing:
        print(f"❌ Error: The following required files are missing: {', '.join(missing)}")
        sys.exit(1)

def build_synced_video():
    verify_files()
    print("🎬 Processing video clips and audio synchronization...")

    # Load audio to determine full track length
    audio = AudioFileClip(AUDIO_FILE)
    total_audio_duration = audio.duration
    print(f"🎵 Audio total duration: {total_audio_duration:.2f} seconds")

    processed_clips = []

    for i, file_name in enumerate(SCENE_FILES):
        timing = SCENE_TIMINGS[i]
        start_time = timing["start"]
        end_time = timing["end"] if timing["end"] is not None else total_audio_duration

        target_duration = end_time - start_time
        
        # Load raw video clip
        clip = VideoFileClip(file_name)
        original_duration = clip.duration

        print(f"\n📹 Scene {i+1} ({file_name}):")
        print(f"   - Target Duration: {target_duration:.2f}s")
        print(f"   - Original Duration: {original_duration:.2f}s")

        # Calculate speed factor
        speed_factor = original_duration / target_duration
        
        # MoviePy v2 PascalCase FX Syntax
        synced_clip = vfx.MultiplySpeed(factor=speed_factor).apply(clip)
        synced_clip = synced_clip.with_duration(target_duration).resized(new_size=(1920, 1080))
        
        processed_clips.append(synced_clip)

    # Stitch scenes in exact order [1 -> 2 -> 3]
    print("\n🔗 Stitching scenes in sequence [1.mp4 -> 2.mp4 -> 3.mp4]...")
    final_video = concatenate_videoclips(processed_clips, method="compose")

    # Attach the full master audio track
    final_video = final_video.with_audio(audio)

    # Export final video
    print(f"\n🚀 Rendering final video to '{OUTPUT_FILE}'...")
    final_video.write_videofile(
        OUTPUT_FILE,
        fps=30,
        codec="libx264",
        audio_codec="aac",
        preset="medium",
        bitrate="8000k"
    )

    # Clean up resources
    audio.close()
    for c in processed_clips:
        c.close()
    final_video.close()

    print(f"\n✅ Synchronization complete! Saved output as '{OUTPUT_FILE}'.")

if __name__ == "__main__":
    build_synced_video()