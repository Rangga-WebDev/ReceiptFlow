"""Preprocessing gambar struk sebelum OCR.

Tujuannya menaikkan akurasi OCR dengan langkah klasik computer vision:
resize -> grayscale -> denoise -> (opsional) deskew -> adaptive threshold.
Hasilnya disimpan ke ``data/processed/`` agar bisa diperiksa ulang.
"""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

from ..config import config
from ..utils.file_utils import ensure_directory
from ..utils.logger import get_logger

logger = get_logger(__name__)


class ImagePreprocessor:
    """Memperbaiki kualitas gambar struk agar lebih mudah dibaca OCR."""

    def __init__(
        self,
        processed_dir: str | Path | None = None,
        target_width: int = 1000,
        denoise: bool = True,
        deskew: bool = True,
    ) -> None:
        self.processed_dir = Path(processed_dir) if processed_dir else config.processed_dir
        self.target_width = target_width
        self.enable_denoise = denoise
        self.enable_deskew = deskew

    # ----- Langkah-langkah individual -----
    def load_image(self, image_path: str | Path) -> np.ndarray:
        """Baca gambar dari disk. Raise :class:`FileNotFoundError` bila gagal."""
        path = Path(image_path)
        if not path.exists():
            raise FileNotFoundError(f"Gambar tidak ditemukan: {path}")
        image = cv2.imread(str(path))
        if image is None:
            raise ValueError(f"Gagal membaca gambar (format tidak didukung?): {path}")
        return image

    def resize(self, image: np.ndarray) -> np.ndarray:
        """Skala gambar agar lebar mendekati ``target_width`` (mempertahankan rasio)."""
        height, width = image.shape[:2]
        if width == 0:
            return image
        scale = self.target_width / float(width)
        # Hanya skala bila perbedaannya cukup signifikan.
        if abs(scale - 1.0) < 0.1:
            return image
        new_size = (self.target_width, max(1, int(height * scale)))
        interpolation = cv2.INTER_CUBIC if scale > 1 else cv2.INTER_AREA
        return cv2.resize(image, new_size, interpolation=interpolation)

    @staticmethod
    def to_grayscale(image: np.ndarray) -> np.ndarray:
        if image.ndim == 2:
            return image
        return cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

    @staticmethod
    def denoise(image: np.ndarray) -> np.ndarray:
        """Kurangi noise dengan tetap menjaga ketajaman tepi teks."""
        return cv2.fastNlMeansDenoising(image, h=10, templateWindowSize=7, searchWindowSize=21)

    @staticmethod
    def _compute_skew_angle(gray: np.ndarray) -> float:
        """Estimasi sudut kemiringan teks (derajat)."""
        thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]
        coords = np.column_stack(np.where(thresh > 0))
        if coords.shape[0] < 10:
            return 0.0
        angle = cv2.minAreaRect(coords.astype(np.float32))[-1]
        if angle < -45:
            angle = -(90 + angle)
        else:
            angle = -angle
        return float(angle)

    def deskew(self, gray: np.ndarray) -> np.ndarray:
        """Koreksi kemiringan ringan (lewati bila sudut terlalu kecil/ekstrem)."""
        angle = self._compute_skew_angle(gray)
        # Lewati bila nyaris lurus atau bila deteksi tampak tidak masuk akal.
        if abs(angle) < 0.5 or abs(angle) > 20:
            return gray
        height, width = gray.shape[:2]
        center = (width // 2, height // 2)
        matrix = cv2.getRotationMatrix2D(center, angle, 1.0)
        rotated = cv2.warpAffine(
            gray, matrix, (width, height),
            flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE,
        )
        logger.info("Deskew diterapkan: %.2f derajat", angle)
        return rotated

    @staticmethod
    def threshold(image: np.ndarray) -> np.ndarray:
        """Adaptive thresholding agar teks menjadi hitam-putih tegas."""
        return cv2.adaptiveThreshold(
            image, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY, blockSize=31, C=15,
        )

    # ----- Pipeline utama -----
    def preprocess(self, image_path: str | Path, save: bool = True) -> tuple[np.ndarray, Path | None]:
        """Jalankan seluruh pipeline preprocessing.

        Returns
        -------
        (processed_image, saved_path)
            ``saved_path`` bernilai ``None`` bila ``save=False``.
        """
        logger.info("Mulai preprocessing gambar: %s", image_path)
        image = self.load_image(image_path)
        image = self.resize(image)
        gray = self.to_grayscale(image)

        if self.enable_denoise:
            gray = self.denoise(gray)
        if self.enable_deskew:
            gray = self.deskew(gray)

        processed = self.threshold(gray)

        saved_path: Path | None = None
        if save:
            saved_path = self._save(processed, image_path)
        return processed, saved_path

    def process(self, image_path: str | Path) -> Path:
        """Versi ringkas: jalankan pipeline lalu kembalikan path hasil yang tersimpan."""
        _, saved_path = self.preprocess(image_path, save=True)
        assert saved_path is not None
        return saved_path

    def _save(self, image: np.ndarray, original_path: str | Path) -> Path:
        ensure_directory(self.processed_dir)
        out_name = f"processed_{Path(original_path).stem}.png"
        out_path = self.processed_dir / out_name
        cv2.imwrite(str(out_path), image)
        logger.info("Gambar hasil preprocessing disimpan: %s", out_path)
        return out_path
