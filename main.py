import os
from google import genai
from dotenv import load_dotenv
from utils import clean_path
from videoCreation.generate_video import generate_ai_video

def main():
    
    load_dotenv()
    
    google_api_key = os.getenv("GOOGLE_API_KEY")
    if not google_api_key:
        print("❌ Please set GOOGLE_API_KEY first.")
    else:
                # --- Collect all inputs at the beginning ---
        image_prompt = input("\n🎨 Enter your IMAGE prompt (to merge images): ")
        video_prompt = input("🎯 Enter your VIDEO prompt (to animate the new image): ")
        user_negative_prompt = input("🚫 Enter a negative prompt (what to avoid in the video): ")

        print("\n🖼️ Enter INITIAL image paths (comma-separated):")
        image_input = input("> ")
        image_paths = [clean_path(p) for p in image_input.split(",") if p.strip()]

        print("\n✅ Cleaned paths:")
        for p in image_paths:
            print("-", p)

        generate_ai_video(
            image_prompt, 
            video_prompt, 
            user_negative_prompt, 
            image_paths, 
            google_api_key
        )

if __name__ == "__main__":
    main()
