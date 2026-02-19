from PIL import Image
import pytesseract

def ocr_read_document(image_path: str) -> str:
    """Reads an image from the given path and returns extracted text using OCR."""
    try:
        text = pytesseract.image_to_string(Image.open(image_path))
        return text
    except Exception as e:
        return f"Error reading image: {e}"

# Test OCR without any LLM
ocr_text = ocr_read_document("invoice.png")
print("Raw OCR Output (pytesseract only):\n" + "="*50)
print(ocr_text)
print("="*50)