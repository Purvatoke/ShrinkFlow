import os
import shutil
import uuid
import zipfile
import tempfile
import mimetypes
from flask import Flask, request, jsonify, send_file
from flask_cors import CORS

# Optional imports with graceful fallbacks
try:
    from PIL import Image
    PILLOW_AVAILABLE = True
except ImportError:
    PILLOW_AVAILABLE = False
    print("Warning: Pillow not installed. Image compression will be unavailable.")

try:
    from pypdf import PdfReader, PdfWriter
    PYPDF_AVAILABLE = True
except ImportError:
    # Try PyPDF2 as fallback
    try:
        from PyPDF2 import PdfReader, PdfWriter
        PYPDF_AVAILABLE = True
    except ImportError:
        PYPDF_AVAILABLE = False
        print("Warning: pypdf/PyPDF2 not installed. Detailed PDF stream compression will be unavailable.")

try:
    try:
        from moviepy.editor import VideoFileClip
    except ImportError:
        from moviepy import VideoFileClip
    MOVIEPY_AVAILABLE = True
except Exception as e:
    MOVIEPY_AVAILABLE = False
    print(f"Warning: moviepy not installed or FFmpeg not configured. Video compression will fall back to ZIP deflate: {e}")

app = Flask(__name__)
# Enable CORS for cross-origin frontend requests
CORS(app)

# Directory to hold temporary files
TEMP_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "temp_work")
os.makedirs(TEMP_DIR, exist_ok=True)

def clean_temp_dir(path):
    """Safely cleans up temporary directories or files."""
    try:
        if os.path.isdir(path):
            shutil.rmtree(path)
        elif os.path.exists(path):
            os.remove(path)
    except Exception as e:
        print(f"Error cleaning up temp file/folder at {path}: {e}")

# ==========================================
# COMPRESSION ENGINES
# ==========================================

def compress_image(input_path, output_path, max_dim=1200, quality=60):
    """
    Compresses an image (JPG, PNG, WEBP, GIF).
    Resizes it so the maximum dimension is max_dim (preserving aspect ratio)
    and reduces quality to the specified percentage.
    """
    if not PILLOW_AVAILABLE:
        shutil.copy2(input_path, output_path)
        return False

    try:
        with Image.open(input_path) as img:
            original_format = img.format if img.format else "JPEG"
            width, height = img.size
            
            # Resize if maximum dimension exceeds custom max_dim
            if width > max_dim or height > max_dim:
                if width > height:
                    new_width = max_dim
                    new_height = int(height * (max_dim / width))
                else:
                    new_height = max_dim
                    new_width = int(width * (max_dim / height))
                
                try:
                    resample_filter = Image.Resampling.LANCZOS
                except AttributeError:
                    resample_filter = Image.ANTIALIAS
                
                img = img.resize((new_width, new_height), resample_filter)
            
            # Save based on format
            if original_format == "PNG":
                # Quality converts to compression level (9 is max, quality 60 maps to ~6)
                comp_level = max(1, min(9, int((100 - quality) / 10)))
                img.save(output_path, format="PNG", optimize=True, compress_level=comp_level)
            elif original_format == "GIF":
                img.save(output_path, format="GIF", optimize=True)
            else:
                if img.mode in ("RGBA", "LA"):
                    background = Image.new("RGB", img.size, (255, 255, 255))
                    background.paste(img, mask=img.split()[-1])
                    img = background
                elif img.mode != "RGB":
                    img = img.convert("RGB")
                
                img.save(output_path, format="JPEG", quality=quality, optimize=True)
        return True
    except Exception as e:
        print(f"Error compressing image: {e}")
        shutil.copy2(input_path, output_path)
        return False

def compress_pdf(input_path, output_path, quality="medium"):
    """
    Compresses a PDF file by compressing its content streams.
    """
    if not PYPDF_AVAILABLE:
        shutil.copy2(input_path, output_path)
        return False

    try:
        reader = PdfReader(input_path)
        writer = PdfWriter()
        
        for page in reader.pages:
            if quality in ["low", "medium"]: # Low quality = higher compression
                try:
                    page.compress_content_streams()
                except Exception:
                    pass
            writer.add_page(page)
            
        with open(output_path, "wb") as f:
            writer.write(f)
        return True
    except Exception as e:
        print(f"Error compressing PDF: {e}")
        shutil.copy2(input_path, output_path)
        return False

def compress_video(input_path, output_path, target_width=1280, bitrate="1200k"):
    """
    Compresses a video file using moviepy.
    """
    if not MOVIEPY_AVAILABLE:
        shutil.copy2(input_path, output_path)
        return False

    clip = None
    try:
        clip = VideoFileClip(input_path)
        width, height = clip.size
        
        if width > target_width:
            clip_resized = clip.resize(width=target_width)
        else:
            clip_resized = clip
            
        clip_resized.write_videofile(
            output_path,
            codec="libx264",
            audio_codec="aac",
            bitrate=bitrate,
            audio_bitrate="128k",
            temp_audiofile=os.path.join(TEMP_DIR, f"temp_{uuid.uuid4().hex}.mp3"),
            remove_temp=True,
            logger=None
        )
        return True
    except Exception as e:
        print(f"moviepy video compression failed: {e}")
        try:
            shutil.copy2(input_path, output_path)
        except Exception:
            pass
        return False
    finally:
        if clip is not None:
            try:
                clip.close()
            except Exception:
                pass

def compress_pptx(input_path, output_path, max_dim=1200, quality=60):
    """
    Compresses PPTX files by compressing slide media images in-place.
    """
    temp_extract_dir = os.path.join(TEMP_DIR, f"pptx_{uuid.uuid4().hex}")
    os.makedirs(temp_extract_dir, exist_ok=True)
    
    try:
        with zipfile.ZipFile(input_path, 'r') as zip_ref:
            zip_ref.extractall(temp_extract_dir)
            
        media_dir = os.path.join(temp_extract_dir, "ppt", "media")
        if os.path.exists(media_dir) and PILLOW_AVAILABLE:
            for file_name in os.listdir(media_dir):
                file_path = os.path.join(media_dir, file_name)
                ext = os.path.splitext(file_name.lower())[1]
                if ext in ['.jpg', '.jpeg', '.png', '.gif']:
                    temp_img_path = file_path + ".tmp"
                    if compress_image(file_path, temp_img_path, max_dim=max_dim, quality=quality):
                        os.replace(temp_img_path, file_path)
                    else:
                        clean_temp_dir(temp_img_path)
                        
        with zipfile.ZipFile(output_path, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as zip_out:
            for root, dirs, files in os.walk(temp_extract_dir):
                for file in files:
                    full_file_path = os.path.join(root, file)
                    rel_path = os.path.relpath(full_file_path, temp_extract_dir)
                    zip_out.write(full_file_path, rel_path)
        return True
    except Exception as e:
        print(f"Error compressing PPTX: {e}")
        shutil.copy2(input_path, output_path)
        return False
    finally:
        clean_temp_dir(temp_extract_dir)

def compress_zip_contents(input_path, output_path, max_dim=1200, quality=60, pdf_quality="medium", video_width=1280, video_bitrate="1200k"):
    """
    Compresses a ZIP file's contents recursively with customized parameters.
    """
    temp_extract_dir = os.path.join(TEMP_DIR, f"zip_{uuid.uuid4().hex}")
    os.makedirs(temp_extract_dir, exist_ok=True)
    
    try:
        with zipfile.ZipFile(input_path, 'r') as zip_ref:
            zip_ref.extractall(temp_extract_dir)
            
        for root, dirs, files in os.walk(temp_extract_dir):
            for file in files:
                file_path = os.path.join(root, file)
                ext = os.path.splitext(file.lower())[1]
                
                if ext in ['.jpg', '.jpeg', '.png', '.gif', '.webp'] and PILLOW_AVAILABLE:
                    temp_file = file_path + ".tmp"
                    if compress_image(file_path, temp_file, max_dim=max_dim, quality=quality):
                        os.replace(temp_file, file_path)
                    else:
                        clean_temp_dir(temp_file)
                elif ext == '.pdf' and PYPDF_AVAILABLE:
                    temp_file = file_path + ".tmp"
                    if compress_pdf(file_path, temp_file, quality=pdf_quality):
                        os.replace(temp_file, file_path)
                    else:
                        clean_temp_dir(temp_file)
                elif ext in ['.pptx', '.ppt']:
                    temp_file = file_path + ".tmp"
                    if compress_pptx(file_path, temp_file, max_dim=max_dim, quality=quality):
                        os.replace(temp_file, file_path)
                    else:
                        clean_temp_dir(temp_file)
                elif ext in ['.mp4', '.avi', '.mov', '.mkv'] and MOVIEPY_AVAILABLE:
                    temp_file = file_path + ".tmp"
                    if compress_video(file_path, temp_file, target_width=video_width, bitrate=video_bitrate):
                        os.replace(temp_file, file_path)
                    else:
                        clean_temp_dir(temp_file)
                        
        with zipfile.ZipFile(output_path, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as zip_out:
            for root, dirs, files in os.walk(temp_extract_dir):
                for file in files:
                    full_file_path = os.path.join(root, file)
                    rel_path = os.path.relpath(full_file_path, temp_extract_dir)
                    zip_out.write(full_file_path, rel_path)
        return True
    except Exception as e:
        print(f"Error compressing ZIP: {e}")
        shutil.copy2(input_path, output_path)
        return False
    finally:
        clean_temp_dir(temp_extract_dir)

# ==========================================
# API ROUTING HANDLERS
# ==========================================

@app.route('/file-info', methods=['POST'])
def file_info():
    """
    Endpoint `/file-info`: Extracts and returns basic metadata about the uploaded file.
    """
    if 'file' not in request.files:
        return jsonify({"error": "No file uploaded"}), 400
        
    uploaded_file = request.files['file']
    filename = uploaded_file.filename
    if not filename:
        return jsonify({"error": "Invalid filename"}), 400

    temp_id = uuid.uuid4().hex
    temp_path = os.path.join(TEMP_DIR, f"info_{temp_id}_{filename}")
    uploaded_file.save(temp_path)
    
    try:
        size_bytes = os.path.getsize(temp_path)
        ext = os.path.splitext(filename.lower())[1]
        
        info = {
            "name": filename,
            "size": size_bytes,
            "type": mimetypes.guess_type(filename)[0] or "application/octet-stream",
            "extension": ext,
            "meta": {}
        }
        
        if ext in ['.jpg', '.jpeg', '.png', '.gif', '.webp'] and PILLOW_AVAILABLE:
            try:
                with Image.open(temp_path) as img:
                    info["meta"]["dimensions"] = f"{img.width}x{img.height} px"
                    info["meta"]["format"] = img.format
            except Exception:
                pass
        elif ext == '.pdf' and PYPDF_AVAILABLE:
            try:
                reader = PdfReader(temp_path)
                info["meta"]["pages"] = len(reader.pages)
            except Exception:
                pass
        elif ext in ['.mp4', '.avi', '.mov', '.mkv'] and MOVIEPY_AVAILABLE:
            try:
                clip = VideoFileClip(temp_path)
                info["meta"]["duration"] = f"{clip.duration:.2f} s"
                info["meta"]["dimensions"] = f"{clip.size[0]}x{clip.size[1]} px"
                info["meta"]["fps"] = f"{clip.fps:.1f}"
                clip.close()
            except Exception:
                pass
                
        return jsonify(info)
    except Exception as e:
        return jsonify({"error": f"Failed to analyze file: {str(e)}"}), 500
    finally:
        clean_temp_dir(temp_path)

@app.route('/compress', methods=['POST'])
def compress_file():
    """
    Endpoint `/compress`: Compresses the uploaded file and downloads it in its native form.
    """
    if 'file' not in request.files:
        return jsonify({"error": "No file uploaded"}), 400
        
    uploaded_file = request.files['file']
    filename = uploaded_file.filename
    if not filename:
        return jsonify({"error": "Invalid filename"}), 400
        
    # Read custom compression parameters from form-data (fall back to standards)
    compress_mode = request.form.get('compress_mode', 'standard')
    
    # 1. Image Parameters
    image_quality = int(request.form.get('image_quality', 60))
    image_max_dim = int(request.form.get('image_max_dim', 1200))
    
    # 2. PDF Parameters
    pdf_quality = request.form.get('pdf_quality', 'medium')
    
    # 3. Video Parameters
    video_res = request.form.get('video_res', '720p')
    video_bitrate = request.form.get('video_bitrate', '1200k')
    
    video_width = 1280
    if video_res == '480p':
        video_width = 854
    elif video_res == '1080p':
        video_width = 1920
        
    session_id = uuid.uuid4().hex
    temp_input_path = os.path.join(TEMP_DIR, f"in_{session_id}_{filename}")
    uploaded_file.save(temp_input_path)
    
    base_name, ext = os.path.splitext(filename)
    ext_lower = ext.lower()
    
    compressed_filename = f"{base_name}_compressed{ext}"
    temp_output_path = os.path.join(TEMP_DIR, f"out_{session_id}_{compressed_filename}")
    
    try:
        # Route to appropriate compressor using custom or standard values
        if ext_lower in ['.jpg', '.jpeg', '.png', '.gif', '.webp']:
            compress_image(temp_input_path, temp_output_path, max_dim=image_max_dim, quality=image_quality)
        elif ext_lower == '.pdf':
            compress_pdf(temp_input_path, temp_output_path, quality=pdf_quality)
        elif ext_lower in ['.pptx', '.ppt']:
            compress_pptx(temp_input_path, temp_output_path, max_dim=image_max_dim, quality=image_quality)
        elif ext_lower == '.zip':
            compress_zip_contents(
                temp_input_path, temp_output_path,
                max_dim=image_max_dim, quality=image_quality,
                pdf_quality=pdf_quality, video_width=video_width, video_bitrate=video_bitrate
            )
        elif ext_lower in ['.mp4', '.avi', '.mov', '.mkv']:
            compress_video(temp_input_path, temp_output_path, target_width=video_width, bitrate=video_bitrate)
        else:
            shutil.copy2(temp_input_path, temp_output_path)
            
        original_size = os.path.getsize(temp_input_path)
        compressed_size = os.path.getsize(temp_output_path)
        savings = (1 - (compressed_size / original_size)) * 100 if original_size > 0 else 0
        
        print(f"[{compress_mode.upper()}] Compressed {filename}: {original_size} -> {compressed_size} bytes ({savings:.2f}% reduction)")
        
        # Determine appropriate MIME-type
        mimetype = mimetypes.guess_type(compressed_filename)[0] or "application/octet-stream"
        
        # Send the compressed file natively, supporting both older and newer Flask versions
        import flask
        flask_version = flask.__version__.split('.')
        is_old_flask = int(flask_version[0]) < 2
        
        kwargs = {
            "as_attachment": True,
            "mimetype": mimetype
        }
        if is_old_flask:
            kwargs["attachment_filename"] = compressed_filename
        else:
            kwargs["download_name"] = compressed_filename
            
        response = send_file(temp_output_path, **kwargs)
        
        @response.call_on_close
        def cleanup_after_request():
            clean_temp_dir(temp_input_path)
            clean_temp_dir(temp_output_path)
            
        return response
        
    except Exception as e:
        clean_temp_dir(temp_input_path)
        clean_temp_dir(temp_output_path)
        return jsonify({"error": f"Compression failed: {str(e)}"}), 500

if __name__ == '__main__':
    print("--------------------------------------------------")
    print("  ACTIVE COMPRESSION PLUGINS:")
    print(f"   - Pillow (Images, PPTX Media): {'ENABLED' if PILLOW_AVAILABLE else 'DISABLED (Fallback: Copy)'}")
    print(f"   - PyPDF (PDF Streams):         {'ENABLED' if PYPDF_AVAILABLE else 'DISABLED (Fallback: Copy)'}")
    print(f"   - MoviePy (Video Engines):     {'ENABLED' if MOVIEPY_AVAILABLE else 'DISABLED (Fallback: ZIP Deflate)'}")
    print("--------------------------------------------------")
    app.run(host='0.0.0.0', port=5000, debug=True)
