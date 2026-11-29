"""A QR code drawn with OpenCV, which the camera feature already installs. Without it there is none."""


def qr_matrix(text: str):
    """Black (0) and white (255) modules as a square array, or None when it cannot be made here."""
    try:
        import cv2

        return cv2.QRCodeEncoder_create().encode(text)
    except (ImportError, AttributeError):
        return None
    except cv2.error:
        return None
