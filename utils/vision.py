"""OpenAI-compatible vision request helpers.

The provider web UIs accept images as uploaded files, while clients usually send
vision input as OpenAI-style message content arrays. This module extracts those
image parts into Playwright file payloads and leaves the normal text prompt in
place for the existing formatting pipeline.
"""

from __future__ import annotations

import base64
import binascii
import colorsys
import mimetypes
import os
import re
from pathlib import Path
from typing import Any, List, Tuple
from urllib.parse import unquote, urlparse


MAX_VISION_IMAGES = 8
MAX_VISION_IMAGE_BYTES = 20 * 1024 * 1024

_DATA_URL_RE = re.compile(r"^data:([^;,]+)?(;base64)?,(.*)$", re.IGNORECASE | re.DOTALL)
_MIME_EXTENSION_BY_TYPE = {
    "image/jpeg": ".jpg",
    "image/jpg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "image/gif": ".gif",
    "image/bmp": ".bmp",
    "image/heic": ".heic",
    "image/heif": ".heif",
    "video/mp4": ".mp4",
    "video/mpeg": ".mpeg",
    "video/mov": ".mov",
    "video/avi": ".avi",
    "video/x-flv": ".flv",
    "video/mpg": ".mpg",
    "video/webm": ".webm",
    "video/wmv": ".wmv",
    "video/3gpp": ".3gp",
}
_COLOR_NAMES = {
    "blue": "blue/cyan",
    "tan": "tan/sand",
    "green": "green",
    "white": "white/light",
    "gray": "gray/neutral",
    "dark": "dark/shadow",
    "warm": "warm red/orange",
}


class VisionInputError(ValueError):
    """Raised when an OpenAI vision content part cannot be converted."""


async def build_vision_context_for_paths(paths: List[Path], instructions: Optional[List[str]] = None) -> str:
    """Build an RP-ready image/video context block for queued app Vision images.

    This is intentionally local and lightweight. It extracts dimensions, palette,
    lighting, and scene cues for images, then asks the provider vision model to use the
    attached media itself for exact people/object/place recognition.
    """
    import asyncio
    from utils.vision_features import visual_rag

    analyses: list[str] = []

    instructions = instructions or []
    
    tasks = []
    for idx, path in enumerate(paths, start=1):
        instr = instructions[idx-1] if idx <= len(instructions) else None
        tasks.append(asyncio.to_thread(analyze_image_file, path, index=idx, specific_instructions=instr))

    if tasks:
        results = await asyncio.gather(*tasks)
        for idx, analysis in enumerate(results, start=0):
            if analysis:
                analyses.append(analysis)
                # Store in visual memory
                try:
                    visual_rag.store_image_context(paths[idx], analysis)
                except Exception:
                    pass

    if not analyses:
        return ""

    joined = "\n\n".join(analyses)
    return (
        "[Vision scene context]\n"
        "The user attached media reference(s) for the current roleplay turn. "
        "Treat them as current scene evidence, not decoration. Inspect the actual media "
        "for minor details: setting, likely place, visible people, body language, clothing, "
        "clothing colors, outfit patterns, accessories, footwear, hair color, objects, weather, "
        "lighting, mood, spatial layout, readable signs/text, and anything that affects continuity. "
        "When people are visible, describe who is wearing what and preserve clothing colors in the "
        "scene memory. Blend those observations naturally into the RP response.\n\n"
        f"{joined}\n"
        "[/Vision scene context]"
    )


_moondream_model = None
_moondream_tokenizer = None

def _get_vlm_description(path: Path) -> str | None:
    """Use Moondream2 small VLM to describe the scene, replacing color heuristics when available."""
    try:
        mime_type = mimetypes.guess_type(str(path))[0] or ""
        if not mime_type.startswith("image/"):
            return None

        from transformers import AutoModelForCausalLM, AutoTokenizer
        from PIL import Image
        
        global _moondream_model, _moondream_tokenizer
        if _moondream_model is None:
            model_id = "vikhyatk/moondream2"
            _moondream_model = AutoModelForCausalLM.from_pretrained(model_id, trust_remote_code=True, revision="2024-08-26")
            _moondream_tokenizer = AutoTokenizer.from_pretrained(model_id, revision="2024-08-26")
            
        image = Image.open(str(path))
        enc_image = _moondream_model.encode_image(image)
        description = _moondream_model.answer_question(enc_image, "Describe the scene, lighting, colors, and objects in detail.", _moondream_tokenizer)
        return description
    except Exception:
        return None

def analyze_image_file(path: Path, *, index: int = 1, specific_instructions: Optional[str] = None) -> str:
    """Return a compact local visual analysis for one image or video path."""
    mime_type = mimetypes.guess_type(str(path))[0] or ""
    is_video = mime_type.startswith("video/")
    
    if is_video:
        instr_info = f" User instructions for this video: '{specific_instructions}'." if specific_instructions else ""
        return f"Video {index} ({path.name}): {mime_type} media queued for provider-side analysis.{instr_info}"

    vlm_desc = _get_vlm_description(path)

    try:
        from PySide6.QtGui import QImage
    except Exception:
        if vlm_desc:
            return f"Image {index} ({path.name}): {vlm_desc}"
        return f"Image {index} ({path.name}): queued for provider-side vision analysis."

    image = QImage(str(path))
    if image.isNull():
        if vlm_desc:
            return f"Image {index} ({path.name}): {vlm_desc}"
        return f"Image {index} ({path.name}): queued, but local preview analysis could not read it."

    width = int(image.width())
    height = int(image.height())
    if width <= 0 or height <= 0:
        if vlm_desc:
            return f"Image {index} ({path.name}): {vlm_desc}"
        return f"Image {index} ({path.name}): queued for provider-side vision analysis."

    orientation = "landscape" if width > height * 1.12 else "portrait" if height > width * 1.12 else "square"
    
    ocr_text = _extract_text_from_image(path)
    ocr_info = f" Visible text (OCR): '{ocr_text}'." if ocr_text else ""

    character_note = _detect_characters(path)
    char_info = f" {character_note}" if character_note else ""

    instr_info = f" User instructions for this image: '{specific_instructions}'." if specific_instructions else ""

    if vlm_desc:
        return (
            f"Image {index} ({path.name}): {width}x{height}, {orientation}. "
            f"VLM Scene Description: {vlm_desc}.{ocr_info}{char_info}{instr_info} "
            "Use the attached image itself to verify exact people, objects, place identity, signs, and small details."
        )

    # Fallback to color heuristics if VLM fails
    categories: dict[str, int] = {key: 0 for key in _COLOR_NAMES}
    thirds = {
        "top_blue": 0,
        "middle_blue": 0,
        "bottom_blue": 0,
        "bottom_tan": 0,
        "green": 0,
        "dark": 0,
        "white": 0,
    }
    total = 0
    brightness_sum = 0.0
    saturation_sum = 0.0

    sample_w = min(width, 72)
    sample_h = min(height, 72)
    step_x = max(width / sample_w, 1)
    step_y = max(height / sample_h, 1)

    for sy in range(sample_h):
        y = min(int(sy * step_y), height - 1)
        band = "top" if y < height / 3 else "middle" if y < (2 * height / 3) else "bottom"
        for sx in range(sample_w):
            x = min(int(sx * step_x), width - 1)
            color = image.pixelColor(x, y)
            r = color.red() / 255.0
            g = color.green() / 255.0
            b = color.blue() / 255.0
            h, s, v = colorsys.rgb_to_hsv(r, g, b)
            hue = h * 360.0
            category = _classify_pixel(hue, s, v)
            categories[category] += 1
            total += 1
            brightness_sum += v
            saturation_sum += s

            if category == "blue":
                thirds[f"{band}_blue"] += 1
            elif category == "tan" and band == "bottom":
                thirds["bottom_tan"] += 1
            elif category == "green":
                thirds["green"] += 1
            elif category == "dark":
                thirds["dark"] += 1
            elif category == "white":
                thirds["white"] += 1

    if total <= 0:
        return f"Image {index} ({path.name}): queued for provider-side vision analysis."

    ratios = {key: value / total for key, value in categories.items()}
    avg_brightness = brightness_sum / total
    avg_saturation = saturation_sum / total
    lighting = _lighting_label(avg_brightness, avg_saturation)
    scene_cues = _scene_cues(ratios, thirds, total)
    palette = _dominant_palette_text(ratios)

    return (
        f"Image {index} ({path.name}): {width}x{height}, {orientation}. "
        f"Local visual cues: {lighting}; dominant palette: {palette}. "
        f"Likely scene/context: {scene_cues}.{ocr_info}{char_info}{instr_info} "
        "Use the attached image itself to verify exact people, objects, place identity, signs, and small details."
    )


_face_encodings_cache = {}

def _detect_characters(path: Path) -> str | None:
    """Check if the image contains any faces matching known character references, along with emotion and pose."""
    face_info = ""
    pose_info = ""

    # Emotion and face recognition using DeepFace and face_recognition
    try:
        import face_recognition
        import numpy as np
        from PIL import Image
        from deepface import DeepFace
        
        char_dir = Path("config_data/characters")
        detected_names = []
        emotion_str = ""

        # Use DeepFace for emotion detection
        try:
            objs = DeepFace.analyze(img_path=str(path), actions=['emotion'], enforce_detection=False)
            if objs:
                emotions = [obj['dominant_emotion'] for obj in objs]
                if emotions:
                    emotion_str = f" displaying emotions: {', '.join(emotions)}"
        except Exception:
            pass

        # Face recognition
        if char_dir.is_dir():
            unknown_image = face_recognition.load_image_file(str(path))
            unknown_encodings = face_recognition.face_encodings(unknown_image)
            
            if unknown_encodings:
                for ref_path in char_dir.glob("*"):
                    if ref_path.suffix.lower() not in {".jpg", ".jpeg", ".png", ".webp"}:
                        continue
                        
                    char_name = ref_path.stem
                    
                    if str(ref_path) in _face_encodings_cache:
                        ref_encoding = _face_encodings_cache[str(ref_path)]
                    else:
                        try:
                            ref_image = face_recognition.load_image_file(str(ref_path))
                            ref_encodings = face_recognition.face_encodings(ref_image)
                            if not ref_encodings:
                                continue
                            ref_encoding = ref_encodings[0]
                            _face_encodings_cache[str(ref_path)] = ref_encoding
                        except Exception:
                            continue

                    matches = face_recognition.compare_faces(unknown_encodings, ref_encoding, tolerance=0.6)
                    if any(matches):
                        detected_names.append(char_name)

        if detected_names:
            names_str = " and ".join(detected_names)
            face_info = f"The uploaded image depicts {names_str}{emotion_str}."
        elif emotion_str:
            face_info = f"Detected person(s){emotion_str}."

    except ImportError:
        pass

    # Pose detection using MediaPipe
    try:
        import mediapipe as mp
        import cv2
        mp_pose = mp.solutions.pose
        with mp_pose.Pose(static_image_mode=True, min_detection_confidence=0.5) as pose:
            image = cv2.imread(str(path))
            image_rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
            results = pose.process(image_rgb)
            
            if results.pose_landmarks:
                landmarks = results.pose_landmarks.landmark
                # Basic pose heuristics
                left_wrist = landmarks[mp_pose.PoseLandmark.LEFT_WRIST.value].y
                right_wrist = landmarks[mp_pose.PoseLandmark.RIGHT_WRIST.value].y
                nose = landmarks[mp_pose.PoseLandmark.NOSE.value].y
                
                if left_wrist < nose or right_wrist < nose:
                    pose_info = " Pose: Arms raised or hands near face."
                else:
                    pose_info = " Pose: Standing/Sitting with hands down."
    except Exception:
        pass

    if face_info or pose_info:
        return f"[System Note: {face_info}{pose_info}]"
    
    return None


_easyocr_reader = None

def _extract_text_from_image(path: Path) -> str:
    """Attempt to extract readable text from the image using local OCR (pytesseract or easyocr)."""
    # Try easyocr first for layout-aware OCR
    try:
        import easyocr
        import numpy as np
        from PIL import Image
        global _easyocr_reader
        if _easyocr_reader is None:
            import logging
            logging.getLogger("easyocr").setLevel(logging.ERROR)
            _easyocr_reader = easyocr.Reader(['en'], gpu=False, verbose=False)
        
        image_np = np.array(Image.open(str(path)).convert('RGB'))
        results = _easyocr_reader.readtext(image_np, detail=1) # detail=1 gives bounding boxes
        if results:
            text_parts = []
            for bbox, text, prob in results:
                if prob > 0.3:
                    # Bbox is a list of 4 points: [tl, tr, br, bl]
                    tl = bbox[0]
                    br = bbox[2]
                    text_parts.append(f"[{int(tl[0])},{int(tl[1])} to {int(br[0])},{int(br[1])}]: '{text}'")
            if text_parts:
                return " ".join(text_parts)
    except Exception:
        pass

    # Fallback to pytesseract
    try:
        import pytesseract
        from PIL import Image
        text = pytesseract.image_to_string(Image.open(str(path)))
        if text and text.strip():
            return " ".join(text.split())
    except Exception:
        pass
        
    return ""


def _classify_pixel(hue: float, saturation: float, value: float) -> str:
    if value < 0.18:
        return "dark"
    if saturation < 0.12:
        if value > 0.78:
            return "white"
        return "gray"
    if 185 <= hue <= 250 and value > 0.24:
        return "blue"
    if 25 <= hue <= 58 and value > 0.35:
        return "tan"
    if 70 <= hue <= 170 and value > 0.22:
        return "green"
    if hue <= 24 or hue >= 330:
        return "warm"
    return "gray"


def _lighting_label(avg_brightness: float, avg_saturation: float) -> str:
    if avg_brightness < 0.22:
        return "very low light or night-like exposure"
    if avg_brightness < 0.42:
        return "dim or shadow-heavy lighting"
    if avg_brightness > 0.72 and avg_saturation > 0.22:
        return "bright daylight or strongly lit scene"
    if avg_brightness > 0.68:
        return "bright, pale lighting"
    return "moderate lighting"


def _scene_cues(ratios: dict[str, float], thirds: dict[str, int], total: int) -> str:
    top_blue = thirds["top_blue"] / total
    middle_blue = thirds["middle_blue"] / total
    bottom_blue = thirds["bottom_blue"] / total
    bottom_tan = thirds["bottom_tan"] / total
    green = ratios.get("green", 0.0)
    gray = ratios.get("gray", 0.0)
    white = ratios.get("white", 0.0)
    dark = ratios.get("dark", 0.0)

    cues: list[str] = []
    if top_blue > 0.10 and bottom_tan > 0.08 and (middle_blue + bottom_blue) > 0.06:
        cues.append("coastal/beach-like scene with sky/water/sand color structure")
    elif (middle_blue + bottom_blue) > 0.16:
        cues.append("water, sky, pool, ocean, or another blue-dominant environment")
    elif top_blue > 0.12:
        cues.append("open outdoor scene with visible sky")

    if green > 0.18:
        cues.append("vegetation, park, forest, garden, or grass-heavy area")
    if gray > 0.32 and dark < 0.25:
        cues.append("urban/indoor/stone or built-environment cues")
    if white > 0.34:
        cues.append("snow, bright walls, clouds, paper, or high-key lighting cues")
    if dark > 0.36:
        cues.append("night, interior shadows, dark clothing, or low-light areas")

    if not cues:
        cues.append("mixed scene; provider vision should inspect exact setting and objects")
    return "; ".join(cues)


def _dominant_palette_text(ratios: dict[str, float]) -> str:
    ranked = sorted(ratios.items(), key=lambda item: item[1], reverse=True)
    parts = []
    for key, ratio in ranked[:4]:
        if ratio <= 0.04:
            continue
        parts.append(f"{_COLOR_NAMES.get(key, key)} {round(ratio * 100)}%")
    return ", ".join(parts) if parts else "mixed/unclear"


def normalize_vision_messages(messages: List[Any]) -> Tuple[List[Any], List[dict[str, Any]]]:
    """Return text-only messages plus image file payloads for provider upload."""
    normalized_messages: list[Any] = []
    image_payloads: list[dict[str, Any]] = []

    for message in messages:
        content = _get_field(message, "content", "")
        if isinstance(content, list):
            text, payloads = _normalize_content_parts(content, len(image_payloads))
            image_payloads.extend(payloads)
            normalized_messages.append(_copy_message_with_content(message, text))
        else:
            normalized_messages.append(message)

        if len(image_payloads) > MAX_VISION_IMAGES:
            raise VisionInputError(f"Too many vision images. Maximum is {MAX_VISION_IMAGES} per request.")

    return normalized_messages, image_payloads


def _normalize_content_parts(parts: list[Any], existing_count: int) -> tuple[str, list[dict[str, Any]]]:
    text_parts: list[str] = []
    image_payloads: list[dict[str, Any]] = []

    for part in parts:
        if isinstance(part, str):
            if part:
                text_parts.append(part)
            continue

        if not isinstance(part, dict):
            continue

        part_type = str(part.get("type") or "").strip().lower()
        if part_type == "text":
            text = part.get("text")
            if isinstance(text, str) and text:
                text_parts.append(text)
            continue

        if part_type in {"image_url", "input_image"}:
            url = _extract_image_url(part)
            if not url:
                raise VisionInputError("Vision image part is missing image_url.url.")
            image_index = existing_count + len(image_payloads) + 1
            image_payloads.append(_image_url_to_file_payload(url, image_index))
            text_parts.append(f"[Attached image {image_index}]")
            continue

        # Other OpenAI multimodal part types, such as input_text from the
        # Responses API, are accepted as text when possible.
        if part_type in {"input_text"}:
            text = part.get("text")
            if isinstance(text, str) and text:
                text_parts.append(text)

    return "\n".join(item for item in text_parts if item).strip(), image_payloads


def _extract_image_url(part: dict[str, Any]) -> str:
    raw = part.get("image_url")
    if isinstance(raw, str):
        return raw.strip()
    if isinstance(raw, dict):
        return str(raw.get("url") or "").strip()
    raw = part.get("image")
    if isinstance(raw, str):
        return raw.strip()
    return ""


def _image_url_to_file_payload(url: str, image_index: int) -> dict[str, Any]:
    if url.lower().startswith("data:"):
        mime_type, data = _decode_data_url(url)
        extension = _extension_for_mime(mime_type)
        return _build_payload(data, mime_type, f"vision-{image_index}{extension}")

    path = _path_from_file_url_or_absolute_path(url)
    if path is not None:
        return _file_path_to_payload(path, image_index)

    raise VisionInputError(
        "Only data: image URLs, file:// image URLs, and local absolute image paths are supported."
    )


def _decode_data_url(url: str) -> tuple[str, bytes]:
    match = _DATA_URL_RE.match(url)
    if not match:
        raise VisionInputError("Invalid data URL in vision image part.")

    mime_type = (match.group(1) or "image/png").strip().lower()
    is_base64 = bool(match.group(2))
    payload = match.group(3) or ""

    try:
        if is_base64:
            data = base64.b64decode(payload, validate=True)
        else:
            data = unquote(payload).encode("utf-8")
    except (binascii.Error, ValueError) as exc:
        raise VisionInputError("Invalid base64 data in vision image part.") from exc

    _validate_image_payload(mime_type, data)
    return mime_type, data


def _path_from_file_url_or_absolute_path(url: str) -> Path | None:
    parsed = urlparse(url)
    if parsed.scheme.lower() == "file":
        return Path(unquote(parsed.path))
    if parsed.scheme:
        return None

    path = Path(url)
    if path.is_absolute():
        return path
    return None


def _file_path_to_payload(path: Path, image_index: int) -> dict[str, Any]:
    try:
        resolved = path.expanduser().resolve(strict=True)
    except Exception as exc:
        raise VisionInputError(f"Vision media file does not exist: {path}") from exc

    if not resolved.is_file():
        raise VisionInputError(f"Vision media path is not a file: {resolved}")

    data = resolved.read_bytes()
    mime_type = mimetypes.guess_type(str(resolved))[0] or "application/octet-stream"
    _validate_image_payload(mime_type, data)
    extension = resolved.suffix or _extension_for_mime(mime_type)
    return _build_payload(data, mime_type, f"vision-{image_index}{extension}")


def _validate_image_payload(mime_type: str, data: bytes) -> None:
    mime_lower = mime_type.lower()
    if not (mime_lower.startswith("image/") or mime_lower.startswith("video/")):
        raise VisionInputError(f"Unsupported vision MIME type: {mime_type}")
    if not data:
        raise VisionInputError("Vision media is empty.")
    if len(data) > MAX_VISION_IMAGE_BYTES:
        size_mb = MAX_VISION_IMAGE_BYTES // (1024 * 1024)
        raise VisionInputError(f"Vision media is too large. Maximum is {size_mb} MB.")


def _extension_for_mime(mime_type: str) -> str:
    normalized = str(mime_type or "").strip().lower()
    return _MIME_EXTENSION_BY_TYPE.get(normalized) or mimetypes.guess_extension(normalized) or ".png"


def _build_payload(data: bytes, mime_type: str, name: str) -> dict[str, Any]:
    return {
        "name": os.path.basename(name) or "vision.png",
        "mimeType": mime_type,
        "buffer": data,
    }


def _get_field(message: Any, key: str, default: Any = None) -> Any:
    try:
        return getattr(message, key)
    except Exception:
        pass
    if isinstance(message, dict):
        return message.get(key, default)
    return default


def _copy_message_with_content(message: Any, content: str) -> Any:
    model_copy = getattr(message, "model_copy", None)
    if callable(model_copy):
        return model_copy(update={"content": content})

    if isinstance(message, dict):
        copied = dict(message)
        copied["content"] = content
        return copied

    return {
        "role": _get_field(message, "role", ""),
        "content": content,
        "name": _get_field(message, "name"),
    }
