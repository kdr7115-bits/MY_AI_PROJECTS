# Owl Animation – Perfect Sync Video Generator

This script stitches together AI-generated video segments (via the OpenRouter `bytedance/seedance-1-5-pro` model) between pairs of start/end frame images, times each segment to match your narration audio, and outputs a single synced 1080p video.

## 📋 Prerequisites

- Python 3.9+
- An [OpenRouter](https://openrouter.ai/) API key with access to `bytedance/seedance-1-5-pro`
- `ffmpeg` installed and available on your system PATH

## 🛠️ Setup Steps

### 1. Install the required libraries

```bash
pip install moviepy requests python-dotenv
```

### 2. Add your API key

Create a `.env` file in the same folder as the script and add:

```
OPENROUTER_API_KEY=your_api_key_here
```

### 3. Add your frame images

Download/export the images you want to animate between, and place them in the same folder as the script. By default, the script expects files named:

```
frame7.jpeg
frame8.jpeg
frame9.jpeg
frame10.jpeg
frame11.jpeg
frame12.jpeg
frame13.jpeg
frame14.jpeg
frame15.jpeg
frame16.jpeg
```

Each consecutive pair (e.g. `frame7 → frame8`, `frame8 → frame9`, etc.) becomes one animated segment, defined inside the `STATEMENT_SEGMENTS_BASE` list in the script.

**To use your own images:**

- Replace the `start_image` / `end_image` filenames in `STATEMENT_SEGMENTS_BASE` with your own image filenames.
- Update the `action_prompt` text for each segment to describe the motion/transition you want between that pair of frames.
- Adjust the `weight` value for each segment if you want it to take up more or less of the total video duration (higher weight = longer segment).

### 4. Add your audio file

Place your narration/music file in the same folder and update this line in the script to match your filename:

```python
LOCAL_AUDIO_PATH = "audio3.mp3"
```

The total length of this audio file determines the total video length — all segment durations are automatically calculated as a proportion of it based on their `weight`.

### 5. Run the script

```bash
python your_script_name.py
```

The script will:

1. Read your audio file and calculate segment durations.
2. Send each frame pair to the API to generate a video clip.
3. Poll until each clip is ready, then download it.
4. Fine-tune (micro-retime) each clip to match its exact target duration.
5. Concatenate all clips together.
6. Overlay your original audio (untouched, 1.0x speed).
7. Export the final video.

### 6. Get your output

The final synced video will be saved as:

```
perfect_sync_owl_animation_1080p.mp4
```

## ⚙️ Notes

- If a segment's temp file (`temp_segment_X.mp4`) already exists locally, the script will reuse it instead of calling the API again — useful for re-running after a failure without wasting API credits.
- The script prints an estimated API cost (in USD and INR) at the end.
- Video generation can take a few minutes per segment due to polling; total runtime depends on the number of segments.

---

# Paper Animation – Single Image Video Generator

This script generates a single short video clip from **one** reference image and **one** text prompt (via the OpenRouter `bytedance/seedance-1-5-pro` model). Unlike the segment-based pipeline above, it takes just one image as the starting frame and animates it according to the prompt.

## 📋 Prerequisites

- Python 3.9+
- An [OpenRouter](https://openrouter.ai/) API key with access to `bytedance/seedance-1-5-pro`

## 🛠️ Setup Steps

### 1. Install the required libraries

```bash
pip install requests python-dotenv
```

### 2. Add your API key

Create a `.env` file in the same folder as the script and add:

```
OPENROUTER_API_KEY=your_api_key_here
```

### 3. Add your reference image

Place your image in the same folder as the script and update this line to match your filename:

```python
IMAGE_PATH = "scene2.png"
```

### 4. Change the image and prompt for different scenes

To generate a different scene/animation, just change two things in the script:

- **`IMAGE_PATH`** – set this to the filename of the new reference image you want to animate.
- **`prompt_text`** – rewrite this string to describe the new scene, style, sequence of actions, and any constraints you want the animation to follow (the same way `prompt_text` currently describes the paper-craft clipboard scene).

Everything else in the script (API calls, polling, downloading) stays the same — no other code changes are needed.

### 5. Run the script

```bash
python your_script_name.py
```

The script will:

1. Encode your reference image.
2. Submit a video generation job to the API using your image and prompt.
3. Poll until the job status is `completed`.
4. Download the generated video.

### 6. Get your output

The generated video will be saved as:

```
generated_paper_animation.mp4
```

## ⚙️ Notes

- The default clip `duration` is 5 seconds — change the `"duration"` value in the `payload` dict if you want a longer/shorter clip.
- If the job status comes back as `failed`, the script prints the error returned by the API.
