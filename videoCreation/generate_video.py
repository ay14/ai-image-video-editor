import os
import mimetypes
import time
import httpx
import io     
from PIL import Image 
from utils import clean_path
from google import genai
from google.genai.types import GenerateVideosConfig

def generate_ai_video(image_prompt, video_prompt, negative_prompt, image_paths, api_key):

    initial_uploaded_files = []
    video_reference_files = []
    client = None
    generated_image_path = "_temp_generated_image.png" # Local temp file

    try:
        # --- 1. Initialize Client ---
        if not api_key:
            print("❌ Error: GOOGLE_API_KEY not found in environment.")
            return
        client = genai.Client(api_key=api_key)

        # --- 2. Upload Initial Images ---
        print("--- Stage 1: Uploading Initial Reference Images ---")
        for path in image_paths:
            path = clean_path(path)
            if not os.path.exists(path):
                print(f"⚠️ Skipping invalid path: {path}")
                continue

            print(f"🖼️ Uploading {path}...")
            uploaded = client.files.upload(file=path)
            initial_uploaded_files.append(uploaded)
            print(f"✅ Uploaded: {path} (File ID: {uploaded.name})")

        if not initial_uploaded_files:
            print("❌ No valid images uploaded. This process requires at least one image.")
            return

        # --- 3. Generate Merged Image (Nano Banana) ---
        print("\n--- Stage 2: Generating Merged Image ---")
        image_gen_contents = [image_prompt] + initial_uploaded_files
        
        # Use a plain dictionary to avoid pydantic validation errors
        image_gen_config = {
            "response_modalities": ['IMAGE']
        }
        
        image_response = client.models.generate_content(
            model="gemini-2.5-flash-image-preview", # Nano Banana
            contents=image_gen_contents,
            config=image_gen_config
        )
        
        # --- Save the generated image ---
        image_part = None
        for part in image_response.parts:
            if part.inline_data and part.inline_data.mime_type.startswith("image/"):
                image_part = part
                break
        
        if not image_part:
            print("❌ Error: Model did not return an image in Stage 2.")
            print("\nFull model response (for debugging):")
            print(image_response)
            raise Exception("Image generation failed, see log above.")

        # The image data is ALREADY decoded bytes
        image_data_bytes = image_part.inline_data.data 
        image = Image.open(io.BytesIO(image_data_bytes))
        image.save(generated_image_path)
        print(f"✅ Merged image saved locally as {generated_image_path}")

        # --- 4. Upload the Merged Image ---
        print("\n--- Stage 3: Uploading Merged Image for Video Gen ---")
        uploaded_merged_image = client.files.upload(file=generated_image_path)
        video_reference_files.append(uploaded_merged_image)
        print(f"✅ Uploaded merged image (File ID: {uploaded_merged_image.name})")

        # --- 5. Configure Video Generation (Veo) ---
        print("\n--- Stage 4: Configuring Video Generation ---")
        config = GenerateVideosConfig(
            reference_images=video_reference_files,
            duration_seconds=8,
            aspect_ratio="16:9",
            negative_prompt=negative_prompt
        )

        # --- 6. Start Video Generation ---
        print("\n--- Stage 5: Generating Video ---")
        print("This may take a moment, please wait...")
        operation = client.models.generate_videos(
            model="veo-3.1-generate-preview",
            prompt=video_prompt,
            config=config
        )

        # --- 7. Poll Operation Until Done ---
        print("⏳ Video generation started. Polling for completion...")
        while not operation.done:
            print("...processing... checking again in 10 seconds.")
            time.sleep(10)
            operation = client.operations.get(operation)

        print("✅ Video generation complete.")

        # --- 8. Check for Generation Errors ---
        # This is the crucial new step to fix the 'NoneType' error
        if operation.error:
            print(f"❌ Video generation FAILED. Reason: {operation.error.message}")
            # Raise an exception to stop the script and trigger cleanup
            raise Exception(f"Video generation failed: {operation.error.message}")

        # --- 9. Download the Video from its URI ---
        try:
            generated_video_info = operation.response.generated_videos[0].video
            download_uri = generated_video_info.uri
            output_filename = "generated_video.mp4"

            print(f"💾 Downloading video from {download_uri}...")
            print(f"💾 Saving video as {output_filename}...")
            
            headers = {"x-goog-api-key": api_key}

            with httpx.stream("GET", download_uri, follow_redirects=True, timeout=None, headers=headers) as response:
                response.raise_for_status()
                with open(output_filename, "wb") as f:
                    for chunk in response.iter_bytes(): 
                        f.write(chunk)
            print(f"✅ Video saved as {output_filename}")

        except (AttributeError, IndexError, TypeError) as e:
            # This block will now only catch download/saving errors
            print("❌ Error: Could not get video data from the (successful) operation response.")
            print(f"Details: {e}")
            print("\nFull operation response (for debugging):")
            print(operation.response)

    except Exception as e:
        # This will catch errors from any stage, including our new error from Stage 8
        print(f"❌ An error occurred: {e}")

    finally:
        # --- 10. Clean Up ALL Files ---
        if client:
            print("\n🧹 Cleaning up ALL uploaded files...")
            all_files_to_delete = initial_uploaded_files + video_reference_files
            for f in all_files_to_delete:
                try:
                    print(f"   Deleting file: {f.name}")
                    client.files.delete(name=f.name)
                except Exception as e:
                    print(f"   ⚠️ Could not delete file {f.name}. Error: {e}")
            
        print("✅ Cleanup complete.")