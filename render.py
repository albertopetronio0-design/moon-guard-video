#!/usr/bin/env python3
import json
import os
from PIL import Image, ImageDraw, ImageFont
import subprocess
import sys

# Load script
with open('script.json') as f:
    script = json.load(f)

os.makedirs('frames', exist_ok=True)

# Video settings
WIDTH, HEIGHT = 1080, 1920  # 9:16 vertical for TikTok
FPS = 30

# Load font
try:
    title_font = ImageFont.truetype('fonts/LuckiestGuy-Regular.ttf', 120)
    caption_font = ImageFont.truetype('fonts/LuckiestGuy-Regular.ttf', 100)
    small_font = ImageFont.truetype('fonts/LuckiestGuy-Regular.ttf', 60)
except:
    title_font = ImageFont.load_default()
    caption_font = ImageFont.load_default()
    small_font = ImageFont.load_default()

def draw_simple_character(draw, x, y, char_type, width=200, height=300):
    """Draw a simple Roblox-ish character at (x, y)."""
    # Head
    head_color = (255, 200, 150)  # skin tone
    draw.ellipse([x, y, x + 80, y + 80], fill=head_color, outline=(0, 0, 0), width=3)
    
    # Eyes based on character type
    eye_color = (255, 255, 255)
    eye_outline = (0, 0, 0)
    
    if char_type in ["kid_shocked", "kid_terrified", "kid_horrified"]:
        # Wide surprised eyes
        draw.ellipse([x + 15, y + 20, x + 30, y + 40], fill=eye_color, outline=eye_outline, width=2)
        draw.ellipse([x + 50, y + 20, x + 65, y + 40], fill=eye_color, outline=eye_outline, width=2)
        draw.ellipse([x + 18, y + 25, x + 27, y + 35], fill=(0, 0, 0))
        draw.ellipse([x + 53, y + 25, x + 62, y + 35], fill=(0, 0, 0))
        # Scared mouth - O shape
        draw.ellipse([x + 32, y + 55, x + 48, y + 70], outline=(0, 0, 0), width=3)
    
    elif char_type in ["kid_worried", "kid_scared"]:
        # Worried eyes - angled
        draw.ellipse([x + 15, y + 25, x + 32, y + 42], fill=eye_color, outline=eye_outline, width=2)
        draw.ellipse([x + 48, y + 25, x + 65, y + 42], fill=eye_color, outline=eye_outline, width=2)
        draw.ellipse([x + 19, y + 30, x + 28, y + 37], fill=(0, 0, 0))
        draw.ellipse([x + 52, y + 30, x + 61, y + 37], fill=(0, 0, 0))
        # Frown
        draw.arc([x + 25, y + 50, x + 55, y + 70], 0, 180, fill=(0, 0, 0), width=3)
    
    elif char_type == "kid_relieved":
        # Happy eyes
        draw.ellipse([x + 15, y + 25, x + 32, y + 42], fill=eye_color, outline=eye_outline, width=2)
        draw.ellipse([x + 48, y + 25, x + 65, y + 42], fill=eye_color, outline=eye_outline, width=2)
        draw.ellipse([x + 19, y + 30, x + 28, y + 37], fill=(0, 0, 0))
        draw.ellipse([x + 52, y + 30, x + 61, y + 37], fill=(0, 0, 0))
        # Smile
        draw.arc([x + 25, y + 48, x + 55, y + 68], 180, 360, fill=(0, 0, 0), width=3)
    
    elif char_type == "shadow_figure":
        # Dark tall figure
        draw.rectangle([x, y, x + 50, y + 200], fill=(10, 10, 20), outline=(255, 255, 255), width=2)
        draw.ellipse([x - 20, y - 40, x + 70, y], fill=(10, 10, 20), outline=(255, 255, 255), width=2)
        # Creepy grin
        draw.polygon([(x + 10, y + 30), (x + 40, y + 30), (x + 45, y + 45), (x + 5, y + 45)], 
                     fill=(255, 255, 255))
        draw.polygon([(x + 12, y + 32), (x + 38, y + 32), (x + 38, y + 44), (x + 12, y + 44)], 
                     fill=(0, 0, 0))
    
    else:
        # Normal kid - neutral face
        draw.ellipse([x + 15, y + 25, x + 32, y + 42], fill=eye_color, outline=eye_outline, width=2)
        draw.ellipse([x + 48, y + 25, x + 65, y + 42], fill=eye_color, outline=eye_outline, width=2)
        draw.ellipse([x + 19, y + 30, x + 28, y + 37], fill=(0, 0, 0))
        draw.ellipse([x + 52, y + 30, x + 61, y + 37], fill=(0, 0, 0))
        draw.line([x + 25, y + 60, x + 55, y + 60], fill=(0, 0, 0), width=3)
    
    # Body (rectangle)
    body_color = (100, 150, 255)
    draw.rectangle([x + 10, y + 90, x + 70, y + 150], fill=body_color, outline=(0, 0, 0), width=2)
    
    # Arms
    draw.rectangle([x - 20, y + 100, x + 10, y + 115], fill=head_color, outline=(0, 0, 0), width=2)
    draw.rectangle([x + 70, y + 100, x + 100, y + 115], fill=head_color, outline=(0, 0, 0), width=2)
    
    # Legs
    draw.rectangle([x + 20, y + 150, x + 35, y + 220], fill=(50, 50, 50), outline=(0, 0, 0), width=2)
    draw.rectangle([x + 45, y + 150, x + 60, y + 220], fill=(50, 50, 50), outline=(0, 0, 0), width=2)

def draw_moon(draw, x, y, size=150):
    """Draw a glowing moon."""
    # Glow
    for i in range(5, 0, -1):
        alpha = int(255 * (1 - i/5) * 0.3)
        draw.ellipse([x - size//2 - i*5, y - size//2 - i*5, 
                      x + size//2 + i*5, y + size//2 + i*5], 
                     fill=(255, 255, 100, alpha))
    # Moon
    draw.ellipse([x - size//2, y - size//2, x + size//2, y + size//2], 
                 fill=(255, 255, 200), outline=(200, 200, 100), width=3)

def draw_caption(draw, text, y_pos):
    """Draw caption text with black outline."""
    # Word-by-word on separate lines
    words = text.split()
    line_height = 130
    start_y = y_pos
    
    for i, word in enumerate(words):
        y = start_y + (i * line_height)
        if y > HEIGHT - 100:
            break
        
        # Black outline
        for adj_x in [-3, 3, 0]:
            for adj_y in [-3, 3, 0]:
                if adj_x != 0 or adj_y != 0:
                    draw.text((WIDTH//2 + adj_x, y + adj_y), word, font=caption_font, 
                             fill=(0, 0, 0), anchor="mm")
        
        # White text
        draw.text((WIDTH//2, y), word, font=caption_font, fill=(255, 255, 255), anchor="mm")

def render_scene(scene_idx, scene):
    """Render all frames for a scene."""
    duration = scene['duration']
    num_frames = int(duration * FPS)
    
    for frame_idx in range(num_frames):
        # Create frame
        img = Image.new('RGB', (WIDTH, HEIGHT), color=tuple(scene['bg_color']))
        draw = ImageDraw.Draw(img, 'RGBA')
        
        # Draw moon in background (top right, small)
        draw_moon(draw, WIDTH - 150, 150, size=100)
        
        # Draw character
        char_type = scene['character']
        pos = scene['character_position']
        
        if pos == 'left':
            char_x = 100
        elif pos == 'right':
            char_x = WIDTH - 300
        else:  # center
            char_x = (WIDTH - 200) // 2
        
        char_y = HEIGHT - 400
        draw_simple_character(draw, char_x, char_y, char_type)
        
        # Draw caption (every few frames to avoid flickering)
        if frame_idx % 5 == 0 or frame_idx < 2:
            caption_words = scene['caption_words']
            if caption_words:
                caption_text = ' '.join(caption_words)
                draw_caption(draw, caption_text, 300)
        
        # Save frame
        frame_num = sum(int(s['duration'] * FPS) for s in script['scenes'][:scene_idx]) + frame_idx
        frame_path = f'frames/frame_{frame_num:06d}.png'
        img.save(frame_path)
        
        if frame_idx % 30 == 0:
            print(f"Scene {scene_idx}: frame {frame_idx}/{num_frames}")

# Render all scenes
print("Rendering frames...")
for scene_idx, scene in enumerate(script['scenes']):
    render_scene(scene_idx, scene)

total_frames = sum(int(s['duration'] * FPS) for s in script['scenes'])
print(f"Total frames: {total_frames}")

# Create video with ffmpeg
print("Creating video...")
cmd = [
    'ffmpeg', '-y', '-framerate', str(FPS),
    '-i', 'frames/frame_%06d.png',
    '-c:v', 'libx264', '-pix_fmt', 'yuv420p',
    '-vf', f'scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2',
    'output.mp4'
]

result = subprocess.run(cmd)
sys.exit(result.returncode)
