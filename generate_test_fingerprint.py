
import cv2
import numpy as np
from pathlib import Path

# Create a synthetic fingerprint-like image
width, height = 400, 400
y, x = np.mgrid[0:height, 0:width]

# Create curved ridge patterns
cx, cy = 200, 200
dx = x - cx
dy = y - cy

angle = np.arctan2(dy, dx)
radius = np.sqrt(dx**2 + dy**2)

phase = (
    radius * 0.20
    + 2.5 * np.sin(angle * 2)
    + 1.2 * np.sin(angle * 3)
)

pattern = np.sin(phase * 2 * np.pi)
image = np.where(pattern > 0, 35, 225).astype(np.uint8)

# Make the fingerprint oval-shaped
mask = (
    ((x - 200) / 155) ** 2
    + ((y - 200) / 180) ** 2
) <= 1

image[~mask] = 245

# Add slight texture
noise = np.random.default_rng(42).normal(
    0, 5, (height, width)
).astype(np.int16)

image = np.clip(image.astype(np.int16) + noise, 0, 255)
image = image.astype(np.uint8)

# Smooth the image slightly
image = cv2.GaussianBlur(image, (3, 3), 0)

# Save inside fingerprints folder
output_folder = Path("fingerprints")
output_folder.mkdir(exist_ok=True)

output_path = output_folder / "test_student_2.png"
cv2.imwrite(str(output_path), image)

print("Synthetic fingerprint image created successfully!")
print("Saved at:", output_path.resolve())
