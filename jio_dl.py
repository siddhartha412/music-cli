import requests
import os
import time
import html
import subprocess
import re
from mutagen.mp3 import MP3
from mutagen.id3 import ID3, APIC, TIT2, TPE1, TALB, error
from tqdm import tqdm

def get_safe_filename(name):
    """Cleans filename for Linux filesystems."""
    name = html.unescape(name).replace(" ", "_")
    return re.sub(r'(?u)[^-\w.]', '', name)

def get_artist_name(song_data):
    """Extracts and cleans artist names."""
    artists = []
    p = song_data.get('primaryArtists', '')
    if p: artists.extend([html.unescape(a.strip()) for a in p.split(',')])
    obj = song_data.get('artists', {})
    if isinstance(obj, dict):
        for artist in obj.get('primary', []):
            name = html.unescape(artist.get('name'))
            if name and name not in artists: artists.append(name)
    return ", ".join(artists) if artists else "Unknown Artist"

def apply_spatial_audio(filename):
    """
    Applies spatial filters to mimic a 3D soundstage.
    - extrastereo: Increases stereo width (m=2.0 is double width).
    - aecho: Creates subtle depth.
    - crystalizer: Sharpens the audio for high-fidelity feel.
    """
    temp_name = f"spatial_{int(time.time())}.mp3"
    
    # Filter settings for a 'Dolby-like' 3D effect:
    # m=1.4 (width), crystalizer=2 (clarity), aecho (depth)
    spatial_filter = "extrastereo=m=1.4,crystalizer=i=2,aecho=0.8:0.88:6:0.2"
    
    try:
        cmd = [
            "ffmpeg", "-y", "-i", filename,
            "-af", spatial_filter,
            "-map_metadata", "-1",
            "-codec:a", "libmp3lame",
            "-q:a", "0", 
            temp_name
        ]
        
        result = subprocess.run(cmd, capture_output=True, text=True)
        
        if result.returncode == 0 and os.path.exists(temp_name):
            os.replace(temp_name, filename)
            return True
        return False
    except Exception as e:
        print(f"⚠️ Spatial Processing Error: {e}")
        return False

def add_metadata(file_path, song_data):
    """Applies ID3 tags and High-Res artwork after spatial processing."""
    try:
        print("🪄 Applying 3D Spatial Processing (Atmos-style)...")
        apply_spatial_audio(file_path)
        
        # Load file for tagging
        try:
            audio = MP3(file_path, ID3=ID3)
        except error:
            tags = ID3()
            tags.save(file_path)
            audio = MP3(file_path, ID3=ID3)

        if audio.tags is None:
            audio.add_tags()

        title = html.unescape(song_data.get('name', 'Song'))
        artist = get_artist_name(song_data)
        album = html.unescape(song_data.get('album', {}).get('name', 'Album'))

        audio.tags.add(TIT2(encoding=3, text=f"{title} (Spatial Audio)")) 
        audio.tags.add(TPE1(encoding=3, text=artist)) 
        audio.tags.add(TALB(encoding=3, text=album)) 

        images = song_data.get('image', [])
        if images:
            img_url = images[-1]['url'] 
            img_data = requests.get(img_url).content
            audio.tags.add(APIC(encoding=3, mime='image/jpeg', type=3, desc='Cover', data=img_data))
        
        audio.save(v2_version=3)
        print(f"✨ Spatial Metadata Applied: {title}")
    except Exception as e:
        print(f"⚠️ Metadata Error: {e}")

def main():
    query = input("🔍 Search for a song: ")
    api_url = f"https://saavn.sumit.co/api/search/songs?query={query}"
    
    try:
        data = requests.get(api_url).json()
        results = data.get('data', {}).get('results', [])
        
        if not results:
            print("❌ No songs found.")
            return

        print("\n--- Results ---")
        for i, s in enumerate(results[:10]):
            print(f"{i+1}. {html.unescape(s['name'])} - {get_artist_name(s)}")

        idx = int(input("\n🔢 Enter choice: ")) - 1
        song = results[idx]
        
        dl_url = song['downloadUrl'][-1]['url']
        filename = get_safe_filename(song['name']) + ".mp3"

        print(f"📥 Downloading: {filename}")
        
        with requests.get(dl_url, stream=True) as r:
            r.raise_for_status()
            total_size = int(r.headers.get('content-length', 0))
            with open(filename, 'wb') as f, tqdm(total=total_size, unit='B', unit_scale=True, desc="Download") as bar:
                for chunk in r.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)
                        bar.update(len(chunk))
        
        add_metadata(filename, song)
        print(f"✅ Success! Saved 3D Version as: {os.path.abspath(filename)}")

    except Exception as e:
        print(f"⚠️ Error: {e}")

if __name__ == "__main__":
    main()