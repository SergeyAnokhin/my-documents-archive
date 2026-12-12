"""Service layer. Importing any service registers HEIC/HEIF support in Pillow."""

try:
    from pillow_heif import register_heif_opener

    register_heif_opener()
except ImportError:  # optional dependency: HEIC files just stay unreadable without it
    pass
