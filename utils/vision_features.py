import os
import json
import numpy as np
from pathlib import Path
from typing import List, Dict, Any, Tuple, Optional

import sys

_yolo_import_error = None
try:
    from ultralytics import YOLO
    _yolo_model = None
except ImportError as e:
    YOLO = None
    _yolo_model = None
    _yolo_import_error = str(e)
except Exception as e:
    YOLO = None
    _yolo_model = None
    _yolo_import_error = str(e)

try:
    from PIL import Image
    import imagehash
except ImportError:
    Image = None
    imagehash = None


class SceneGraphGenerator:
    @staticmethod
    def generate(image_path: str | Path, max_objects: int = 8, model_name: str = "yolo11n.pt") -> str:
        """
        Generate a robust scene graph using YOLO object detection.
        """
        global _yolo_model
        if YOLO is None:
            err = _yolo_import_error or "Unknown error"
            return f"Scene Graph: Unavailable (ultralytics not installed).\nInterpreter: {sys.executable}\nError: {err}"

        try:
            if _yolo_model is None or getattr(_yolo_model, "ckpt_path", "") != model_name:
                # Load the requested YOLO model (e.g., yolo11n.pt, yolov8s.pt)
                _yolo_model = YOLO(model_name)
                _yolo_model.ckpt_path = model_name

            results = _yolo_model(str(image_path), verbose=False)
            if not results or len(results) == 0:
                return "Scene Graph: Failed to analyze image."

            result = results[0]
            boxes = result.boxes
            if not boxes or len(boxes) == 0:
                return "Scene Graph: No distinct objects detected."

            objects = []
            for i, box in enumerate(boxes):
                cls_id = int(box.cls[0].item())
                label = result.names[cls_id]
                conf = float(box.conf[0].item())
                
                if conf < 0.25: # Confidence threshold
                    continue
                    
                x1, y1, x2, y2 = box.xyxy[0].tolist()
                area = (x2 - x1) * (y2 - y1)
                cX = (x1 + x2) / 2
                cY = (y1 + y2) / 2
                
                objects.append({
                    "label": label,
                    "centroid": (cX, cY),
                    "box": (x1, y1, x2, y2),
                    "area": area,
                    "conf": conf
                })

            # Sort by area to get the most prominent objects
            objects.sort(key=lambda x: x["area"], reverse=True)
            objects = objects[:max_objects]

            if not objects:
                return "Scene Graph: No high-confidence objects detected."

            relationships = []
            for i, obj1 in enumerate(objects):
                for j, obj2 in enumerate(objects):
                    if i >= j:
                        continue
                    
                    l1, l2 = obj1["label"], obj2["label"]
                    cx1, cy1 = obj1["centroid"]
                    cx2, cy2 = obj2["centroid"]
                    
                    rel = f"The {l1} is "
                    if cx1 < cx2 - 50:
                        rel += f"to the left of the {l2}"
                    elif cx1 > cx2 + 50:
                        rel += f"to the right of the {l2}"
                    else:
                        rel += f"horizontally aligned with the {l2}"
                        
                    if cy1 < cy2 - 50:
                        rel += " and above it."
                    elif cy1 > cy2 + 50:
                        rel += " and below it."
                    else:
                        rel += " and vertically aligned with it."
                        
                    relationships.append(rel)

            graph_str = f"Scene Spatial Graph (YOLOv8):\n- Detected Entities: {', '.join(set(o['label'] for o in objects))}\n- Relationships:\n  "
            graph_str += "\n  ".join(relationships)
            return graph_str

        except Exception as e:
            return f"Scene Graph generation failed: {e}"


class VisualRAGStore:
    def __init__(self, store_path: str | Path = "config_data/visual_memory.json", faiss_index_path: str | Path = "config_data/visual_index.faiss"):
        self.store_path = Path(store_path)
        self.faiss_index_path = Path(faiss_index_path)
        self.memory: Dict[str, str] = {}
        self.image_paths: List[str] = []
        self.model = None
        self.index = None
        self._load()

    def _init_model(self):
        if self.model is None:
            try:
                from sentence_transformers import SentenceTransformer
                # Small clip model for semantic image embeddings
                self.model = SentenceTransformer('clip-ViT-B-32')
            except ImportError:
                pass

    def _init_faiss(self, dim=512):
        if self.index is None:
            try:
                import faiss
                if self.faiss_index_path.exists():
                    self.index = faiss.read_index(str(self.faiss_index_path))
                else:
                    self.index = faiss.IndexFlatIP(dim) # Inner product for cosine sim (if normalized)
            except ImportError:
                pass

    def _load(self):
        if self.store_path.exists():
            try:
                with open(self.store_path, "r") as f:
                    data = json.load(f)
                    self.memory = data.get("memory", {})
                    self.image_paths = data.get("image_paths", [])
            except Exception:
                self.memory = {}
                self.image_paths = []
        else:
            self.store_path.parent.mkdir(parents=True, exist_ok=True)
            self.memory = {}
            self.image_paths = []

    def _save(self):
        try:
            with open(self.store_path, "w") as f:
                json.dump({"memory": self.memory, "image_paths": self.image_paths}, f, indent=2)
            if self.index is not None:
                import faiss
                faiss.write_index(self.index, str(self.faiss_index_path))
        except Exception:
            pass

    def compute_embedding(self, image_path: str | Path) -> Optional[np.ndarray]:
        self._init_model()
        if self.model is None or Image is None:
            return None
        try:
            img = Image.open(str(image_path))
            emb = self.model.encode(img)
            # Normalize for cosine similarity via inner product
            emb = emb / np.linalg.norm(emb)
            return emb.astype(np.float32)
        except Exception:
            return None

    def store_image_context(self, image_path: str | Path, context: str) -> None:
        """Stores the visual context associated with the image semantic embedding."""
        emb = self.compute_embedding(image_path)
        if emb is not None:
            self._init_faiss(len(emb))
            if self.index is not None:
                path_str = str(image_path)
                if path_str not in self.image_paths:
                    self.index.add(np.expand_dims(emb, axis=0))
                    self.image_paths.append(path_str)
                
                self.memory[path_str] = context
                self._save()

    def find_similar(self, image_path: str | Path, threshold: float = 0.85) -> Optional[Tuple[str, str]]:
        """
        Finds a previously stored image context that is semantically similar using CLIP and FAISS.
        threshold is cosine similarity (0.0 to 1.0).
        """
        emb = self.compute_embedding(image_path)
        if emb is None:
            return None
            
        self._init_faiss(len(emb))
        if self.index is None or self.index.ntotal == 0:
            return None

        try:
            # Search top 2 in case the most similar is the exact same image
            D, I = self.index.search(np.expand_dims(emb, axis=0), k=2)
            
            best_match_path = None
            best_context = None
            
            for i, idx in enumerate(I[0]):
                if idx < 0 or idx >= len(self.image_paths):
                    continue
                score = D[0][i]
                if score >= threshold:
                    match_path = self.image_paths[idx]
                    # If it's literally the same path, skip it if we want "similar but different"
                    # But for RAG, finding the same image's context is also fine.
                    if match_path != str(image_path):
                        return (match_path, self.memory.get(match_path, ""))
                    elif best_match_path is None:
                        # Fallback to the same image if it's the only match above threshold
                        best_match_path = match_path
                        best_context = self.memory.get(match_path, "")
            
            if best_match_path:
                return (best_match_path, best_context)

        except Exception:
            pass
            
        return None

    def get_store_size(self) -> int:
        return len(self.memory)

# Global instance
visual_rag = VisualRAGStore()
