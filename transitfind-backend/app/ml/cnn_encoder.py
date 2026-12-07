"""Image analysis: ResNet50 features + label when PyTorch is available, with a colour-layout
fallback so the app still works without PyTorch or without internet (ResNet weights are
downloaded on first use)."""
import io
import logging
import numpy as np
from PIL import Image

logger = logging.getLogger(__name__)

EMBEDDING_DIM = 2048  # ResNet50 pooled feature size; the fallback uses the same size

TRANSIT_CATEGORY_MAP = {
    "backpack": "Bags", "mailbag": "Bags", "purse": "Bags", "briefcase": "Bags", "suit": "Bags",
    "bag": "Bags", "pouch": "Bags", "wallet": "Accessories",
    "cellular_telephone": "Electronics", "cellular telephone": "Electronics", "laptop": "Electronics",
    "notebook": "Electronics", "ipod": "Electronics", "headphone": "Electronics",
    "umbrella": "Accessories", "sunglasses": "Accessories", "watch": "Accessories",
    "water_bottle": "Bottles", "water bottle": "Bottles", "pill_bottle": "Bottles",
    "pill bottle": "Bottles", "pop_bottle": "Bottles", "pop bottle": "Bottles", "bottle": "Bottles",
}

COLOR_PALETTE = {
    "Black": (30, 30, 30), "White": (235, 235, 235), "Silver": (175, 180, 185),
    "Blue": (40, 90, 180), "Red": (190, 45, 45), "Green": (45, 140, 75), "Brown": (120, 75, 45),
}


def _detect_dominant_color(img: Image.Image) -> str:
    w, h = img.size
    crop = img.crop((int(w * 0.25), int(h * 0.25), int(w * 0.75), int(h * 0.75))).resize((32, 32))
    pixels = np.asarray(crop, dtype=np.float32).reshape(-1, 3)
    mean_rgb = pixels.mean(axis=0)
    best_color, best_dist = "Black", float("inf")
    for name, rgb in COLOR_PALETTE.items():
        dist = float(np.linalg.norm(mean_rgb - np.array(rgb, dtype=np.float32)))
        if dist < best_dist:
            best_dist, best_color = dist, name
    return best_color


def _fallback_embedding(img: Image.Image) -> np.ndarray:
    """2x2 spatial grid x 8x8x8 RGB histogram = 2048 dims, L2-normalised."""
    small = np.asarray(img.resize((64, 64)), dtype=np.int32)
    bins = (small // 32)  # 0..7 per channel
    idx = bins[..., 0] * 64 + bins[..., 1] * 8 + bins[..., 2]
    feats = []
    for ys in (slice(0, 32), slice(32, 64)):
        for xs in (slice(0, 32), slice(32, 64)):
            hist = np.bincount(idx[ys, xs].ravel(), minlength=512).astype(np.float32)
            feats.append(hist)
    vec = np.concatenate(feats)
    norm = np.linalg.norm(vec)
    return vec / norm if norm > 0 else vec


class CNNVisualExtractor:
    def __init__(self):
        self._loaded = False
        self._load_failed = False
        self.device = None
        self.classifier = None
        self.feature_extractor = None
        self.categories = []
        self.preprocess = None
        self._torch = None

    def _ensure_loaded(self) -> bool:
        if self._loaded:
            return True
        if self._load_failed:
            return False
        try:
            import torch
            import torch.nn as nn
            from torchvision import models, transforms

            self._torch = torch
            self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
            self.preprocess = transforms.Compose([
                transforms.Resize((224, 224)),
                transforms.ToTensor(),
                transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
            ])
            weights = models.ResNet50_Weights.DEFAULT
            self.categories = weights.meta["categories"]
            full_model = models.resnet50(weights=weights).to(self.device)
            full_model.eval()
            self.classifier = full_model
            self.feature_extractor = nn.Sequential(*list(full_model.children())[:-1]).to(self.device)
            self.feature_extractor.eval()
            self._loaded = True
            return True
        except Exception as exc:
            logger.warning("ResNet50 unavailable (%s). Using colour-layout fallback.", exc)
            self._load_failed = True
            return False

    def analyze_image(self, image_bytes: bytes) -> dict:
        img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        detected_color = _detect_dominant_color(img)

        if self._ensure_loaded():
            try:
                torch = self._torch
                tensor = self.preprocess(img).unsqueeze(0).to(self.device)
                with torch.no_grad():
                    logits = self.classifier(tensor)
                    probs = torch.softmax(logits, dim=1)[0]
                    top_idx = int(torch.argmax(probs).item())
                    raw_label = self.categories[top_idx]
                    confidence = float(probs[top_idx].item())
                    feat = self.feature_extractor(tensor).flatten().cpu().numpy()
                    norm = np.linalg.norm(feat)
                    if norm > 0:
                        feat = feat / norm

                mapped_category = "Accessories"
                label_lower = raw_label.lower()
                for key, cat in TRANSIT_CATEGORY_MAP.items():
                    if key in label_lower:
                        mapped_category = cat
                        break
                return {
                    "embedding": feat.tolist(),
                    "predicted_label": raw_label,
                    "mapped_category": mapped_category,
                    "detected_color": detected_color,
                    "confidence": round(confidence * 100, 2),
                }
            except Exception as exc:
                logger.warning("ResNet50 inference failed (%s). Using fallback.", exc)

        return {
            "embedding": _fallback_embedding(img).tolist(),
            "predicted_label": "general_item",
            "mapped_category": "Accessories",
            "detected_color": detected_color,
            "confidence": 0.0,
        }


cnn_extractor = CNNVisualExtractor()
