
from PIL import Image, ImageDraw

image = Image.new("RGB", (400, 400), "white")
draw = ImageDraw.Draw(image)

draw.rectangle((50, 50, 350, 350), fill="skyblue")
draw.ellipse((120, 100, 280, 260), fill="yellow")
draw.text((130, 300), "INVALID TEST IMAGE", fill="black")

image.save("fingerprints/invalid_test.png")

print("Invalid test image created successfully!")
