---
icon: material/eye-outline
---

# :material-eye-outline: Vision Features (Experimental)

IntenseRP Next now includes experimental Vision features that allow the AI to "see" and "remember" images using local object detection and semantic embedding models. 

These features enable powerful multimodal workflows without relying on the primary provider's vision capabilities (which can be expensive or censored).

---

## :material-cube-scan: Scene Graph Generator (YOLO)

The `SceneGraphGenerator` uses Ultralytics YOLO models (e.g., `yolo11n.pt`, `yolov8n.pt`) to detect objects in an image and generate a text-based "Scene Graph". This graph describes what objects are present, their relative sizes, and their spatial relationships to one another (e.g., "The cup is to the left of the laptop and below it.").

This text can then be injected into your prompt so the language model understands the composition of an image.

**Requirements:**
- Python packages: `ultralytics`
- Model weights: `yolo11n.pt` or `yolov8n.pt` (automatically downloaded if not present).

---

## :material-brain: Visual RAG Store (CLIP + FAISS)

The `VisualRAGStore` acts as a long-term memory for images. When an image is processed, it is converted into a semantic vector embedding using a small local CLIP model (`clip-ViT-B-32`).

You can attach text context to an image (e.g., "This is the layout of the space station's command deck.") and store it. Later, if a visually similar image is provided, IntenseRP uses FAISS (Facebook AI Similarity Search) to retrieve the stored context and inject it into the conversation.

**Features:**
- **Semantic Search:** Finds similar images based on meaning and content, not just exact pixel matches.
- **Local Processing:** Embeddings are generated locally using `sentence-transformers`, meaning your images aren't sent to a third-party embedding API.
- **Fast Retrieval:** Uses FAISS for sub-millisecond similarity lookups.

**Requirements:**
- Python packages: `sentence-transformers`, `faiss-cpu`, `Pillow`, `imagehash`
