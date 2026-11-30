from pathlib import Path

# Uploaded product photos. Served publicly at /media/<file> because Instagram's
# servers download the image from a public URL when we publish.
UPLOAD_DIR = Path(__file__).resolve().parent.parent / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)
