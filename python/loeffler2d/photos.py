"""Photo set and size pyramid of the image-size experiments.

Every photo ships with scikit-image or scikit-learn, so the experiments run
offline. Colour photos are converted to 8-bit luma with the BT.601 weights.

A photo is centre-cropped once to a multiple of 64 pixels in both directions;
the size pyramid then averages k x k pixel squares (k = 1, 2, 4, 8). All sizes
of a photo therefore show the same scene, every size is a multiple of 8, and no
image is ever upsampled.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

SCALES = (1, 2, 4, 8)
ALIGN = 8 * max(SCALES)


@dataclass(frozen=True)
class Photo:
    name: str
    package: str          # "skimage" or "sklearn"
    content: str
    source: str
    licence: str


PHOTOS = (
    Photo("retina", "skimage", "fundus photograph, smooth with fine vessels",
          "Wikimedia Commons, M. Häggström", "CC0 1.0"),
    Photo("hubble_deep_field", "skimage", "astronomy, dark sky with sparse objects",
          "NASA / HubbleSite", "public domain"),
    Photo("cell", "skimage", "quantitative phase microscopy, banded background",
          "scikit-image sample data (qpformat)", "CC0"),
    Photo("china", "sklearn", "architecture and landscape",
          "danielbuechele, Flickr", "CC BY 2.0"),
    Photo("flower", "sklearn", "macro photograph, blurred background",
          "vultilion, Flickr", "CC BY 2.0"),
    Photo("coffee", "skimage", "still life, mixed smooth and textured",
          "R. Michetti", "CC0"),
    Photo("rocket", "skimage", "launch scene, sky and smoke",
          "SpaceX", "public domain"),
    Photo("camera", "skimage", "outdoor scene with a person",
          "L. Varshney", "CC0"),
    Photo("chelsea", "skimage", "cat, fur texture", "S. van der Walt", "CC0"),
    Photo("immunohistochemistry", "skimage", "stained tissue, dense texture",
          "CMMI", "no known restrictions"),
    Photo("coins", "skimage", "museum objects on a flat background",
          "Brooklyn Museum", "no known restrictions"),
    Photo("clock", "skimage", "motion-blurred wall clock", "S. van der Walt", "public domain"),
    Photo("moon", "skimage", "low-contrast lunar surface", "scikit-image sample data", "public domain"),
    Photo("brick", "skimage", "brick wall texture", "CC0Textures", "CC0"),
    Photo("grass", "skimage", "grass texture", "linolafett, DeviantArt", "CC0"),
    Photo("gravel", "skimage", "gravel texture", "CC0Textures", "CC0"),
)

PHOTO_NAMES = tuple(p.name for p in PHOTOS)

#: eight photos drawn in the size-study figures (one validated palette slot each)
FIGURE_PHOTOS = ("retina", "hubble_deep_field", "cell", "china", "flower", "coffee", "camera", "gravel")


def to_luma(im: np.ndarray) -> np.ndarray:
    """8-bit luma: BT.601 weights for colour, round half up, no cropping."""
    im = np.asarray(im)
    if im.dtype == bool:
        return im.astype(np.uint8) * 255
    if im.ndim == 3:
        im = im[..., :3].astype(np.float64) @ np.array([0.299, 0.587, 0.114])
        return np.clip(np.floor(im + 0.5), 0, 255).astype(np.uint8)
    if im.dtype != np.uint8:
        im = np.asarray(im, np.float64)
        if im.max() <= 1.0:
            im = im * 255.0
        return np.clip(np.floor(im + 0.5), 0, 255).astype(np.uint8)
    return im.copy()


def load_photo(name: str) -> np.ndarray:
    """Full-size 8-bit luma of a photo of :data:`PHOTOS` (no crop)."""
    photo = next(p for p in PHOTOS if p.name == name)
    if photo.package == "sklearn":
        from sklearn.datasets import load_sample_image

        return to_luma(load_sample_image(f"{name}.jpg"))
    import skimage.data as skd

    return to_luma(getattr(skd, name)())


def centre_crop(img: np.ndarray, align: int = ALIGN) -> np.ndarray:
    h, w = img.shape
    hh, ww = h - h % align, w - w % align
    y0, x0 = (h - hh) // 2, (w - ww) // 2
    return np.ascontiguousarray(img[y0:y0 + hh, x0:x0 + ww])


def downscale(img: np.ndarray, k: int) -> np.ndarray:
    """Mean of every k x k square, rounded half up (exact area averaging)."""
    if k == 1:
        return img.copy()
    h, w = img.shape
    m = img.reshape(h // k, k, w // k, k).astype(np.float64).mean(axis=(1, 3))
    return np.floor(m + 0.5).astype(np.uint8)


def pyramid(name: str, scales=SCALES) -> dict[int, np.ndarray]:
    """{k: image at 1/k of the cropped photo's resolution}."""
    base = centre_crop(load_photo(name))
    return {k: downscale(base, k) for k in scales}
