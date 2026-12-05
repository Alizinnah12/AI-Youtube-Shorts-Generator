import os
import json
import asyncio
import requests
import edge_tts
from google import genai
from moviepy import ImageClip, AudioFileClip, concatenate_videoclips
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

# ১. API Keys লোড করা
GEMINI_API_KEY = os.environ["GEMINI_API_KEY"]
POLLINATIONS_API_KEY = os.environ.get("POLLINATIONS_API_KEY", "")
YT_CLIENT_ID = os.environ["YOUTUBE_CLIENT_ID"]
YT_CLIENT_SECRET = os.environ["YOUTUBE_CLIENT_SECRET"]
YT_REFRESH_TOKEN = os.environ["YOUTUBE_REFRESH_TOKEN"]

# ২. Gemini দিয়ে স্ক্রিপ্ট, ইমেজ প্রম্পট ও YouTube SEO তৈরি
def generate_content():
    client = genai.Client(api_key=GEMINI_API_KEY)
    prompt = """
    Create a viral 30-second YouTube Short script about an amazing mind-blowing psychology or science fact in English.
    Return ONLY valid JSON with this exact structure (no markdown):
    {
      "title": "Catchy YouTube Shorts Title #shorts",
      "description": "Engaging 2-line description with #shorts #facts #viral",
      "scenes": [
        {"narration": "Sentence 1.", "image_prompt": "Detailed vertical 9:16 cinematic digital art prompt for scene 1"},
        {"narration": "Sentence 2.", "image_prompt": "Detailed vertical 9:16 cinematic digital art prompt for scene 2"},
        {"narration": "Sentence 3.", "image_prompt": "Detailed vertical 9:16 cinematic digital art prompt for scene 3"},
        {"narration": "Sentence 4.", "image_prompt": "Detailed vertical 9:16 cinematic digital art prompt for scene 4"}
      ]
    }
    """
    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=prompt,
    )
    text = response.text.strip().removeprefix("```json").removesuffix("```").strip()
    return json.loads(text)

# ৩. Pollinations.ai দিয়ে ছবি ডাউনলোড
def download_image(prompt, filename):
    encoded_prompt = requests.utils.quote(prompt)
    url = f"https://pollinations.ai{encoded_prompt}?width=1080&height=1920&nologo=true"
    headers = {"Authorization": f"Bearer {POLLINATIONS_API_KEY}"} if POLLINATIONS_API_KEY else {}
    res = requests.get(url, headers=headers, timeout=60)
    with open(filename, "wb") as f:
        f.write(res.content)

# ৪. Edge-TTS দিয়ে ফ্রি ভয়েসওভার তৈরি
async def create_voice(text, filename):
    communicate = edge_tts.Communicate(text, "en-US-ChristopherNeural")
    await communicate.save(filename)

# ৫. ছবি ও ভয়েস যুক্ত করে ভিডিও রেন্ডার করা
async def build_video(data):
    clips = []
    for idx, scene in enumerate(data["scenes"]):
        img_path = f"scene_{idx}.jpg"
        aud_path = f"scene_{idx}.mp3"
        
        download_image(scene["image_prompt"], img_path)
        await create_voice(scene["narration"], aud_path)
        
        audio_clip = AudioFileClip(aud_path)
        img_clip = ImageClip(img_path).with_duration(audio_clip.duration).with_audio(audio_clip)
        clips.append(img_clip)
        
    final_video = concatenate_videoclips(clips, method="compose")
    output_file = "final_short.mp4"
    final_video.write_videofile(output_file, fps=24, codec="libx264", audio_codec="aac")
    return output_file

# ৬. YouTube-এ অটো আপলোড
def upload_to_youtube(video_path, title, description):
    creds = Credentials(
        token=None,
        refresh_token=YT_REFRESH_TOKEN,
        token_uri="https://googleapis.com",
        client_id=YT_CLIENT_ID,
        client_secret=YT_CLIENT_SECRET,
    )
    youtube = build("youtube", "v3", credentials=creds)
    
    body = {
        "snippet": {
            "title": title[:100],
            "description": description,
            "tags": ["shorts", "facts", "ai", "viral"],
            "categoryId": "22"
        },
        "status": {
            "privacyStatus": "public",
            "selfDeclaredMadeForKids": False
        }
    }
    media = MediaFileUpload(video_path, chunksize=-1, resumable=True, mimetype="video/mp4")
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
    response = request.execute()
    print("Uploaded successfully! Video ID:", response["id"])

async def main():
    print("Generating script...")
    data = generate_content()
    print("Building video...")
    video_file = await build_video(data)
    print("Uploading to YouTube...")
    upload_to_youtube(video_file, data["title"], data["description"])

if __name__ == "__main__":
    asyncio.run(main())
    
