"""
LECTURE NOTES: OCR LIBRARY COMPARISON
======================================

PURPOSE:
This script compares different OCR (Optical Character Recognition) approaches
for extracting text from invoice images. We're testing both traditional OCR
libraries and modern AI-based vision models.

WHAT WE'RE COMPARING:
1. Traditional OCR Libraries (pytesseract, easyocr, paddleocr, doctr)
   - Use computer vision and pattern recognition
   - Fast, lightweight, work offline
   - May struggle with complex layouts or poor image quality

2. AI Vision Models (OpenAI GPT-4 Vision)
   - Use large language models with vision capabilities
   - Can understand context and fix errors
   - Requires API calls (online, costs money)
   - Better at understanding document structure

KEY METRICS TO OBSERVE:
- Accuracy: How many numbers/text are correct?
- Speed: How long does each method take?
- Cost: Which ones are free vs paid?
- Use case: When would you use each approach?

EXPECTED RESULTS:
- Traditional OCR: Faster but may have errors on complex documents
- AI Vision: Slower and costs money, but often more accurate
"""

from PIL import Image
import time
import base64
import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# ============================================================================
# SELECT IMAGE TO TEST (uncomment ONE image at a time)
# ============================================================================
# image_file = "invoice.png"
# image_file = "receipt.jpg"
image_file = "table.png"
# image_file = "handwritten.png"

print("="*70)
print(f"OCR LIBRARY COMPARISON - {image_file}")
print("="*70)

# 1. PYTESSERACT (what you currently use)
print("\n[1] PYTESSERACT")
print("-"*70)
try:
    import pytesseract
    start = time.time()
    text = pytesseract.image_to_string(Image.open(image_file))
    elapsed = time.time() - start
    print(f"Time: {elapsed:.2f}s")
    print(text)
except Exception as e:
    print(f"Error: {e}")

# 2. EASYOCR (Deep Learning based - often better accuracy)
print("\n[2] EASYOCR (Deep Learning)")
print("-"*70)
try:
    import easyocr
    start = time.time()
    reader = easyocr.Reader(['en'], gpu=False)
    result = reader.readtext(image_file, detail=0)
    text = '\n'.join(result)
    elapsed = time.time() - start
    print(f"Time: {elapsed:.2f}s")
    print(text)
except ImportError:
    print("Not installed. Install with: pip install easyocr")
except Exception as e:
    print(f"Error: {e}")

# 3. PADDLEOCR (Very accurate, used in production)
print("\n[3] PADDLEOCR (Production-grade)")
print("-"*70)
try:
    from paddleocr import PaddleOCR
    start = time.time()
    ocr = PaddleOCR(use_textline_orientation=True, lang='en')
    result = ocr.ocr(image_file, cls=True)
    text = '\n'.join([line[1][0] for line in result[0]])
    elapsed = time.time() - start
    print(f"Time: {elapsed:.2f}s")
    print(text)
except ImportError:
    print("Not installed. Install with: pip install paddleocr")
except Exception as e:
    print(f"Error: {e}")

# 4. DOCTR (Document Text Recognition - specialized for documents)
print("\n[4] DOCTR (Document-specialized)")
print("-"*70)
try:
    from doctr.io import DocumentFile
    from doctr.models import ocr_predictor
    start = time.time()
    model = ocr_predictor(pretrained=True)
    doc = DocumentFile.from_images(image_file)
    result = model(doc)
    text = result.render()
    elapsed = time.time() - start
    print(f"Time: {elapsed:.2f}s")
    print(text)
except ImportError:
    print("Not installed. Install with: pip install python-doctr")
except Exception as e:
    print(f"Error: {e}")

# 5. OPENAI VISION API (AI-based, context-aware)
print("\n[5] OPENAI VISION API (gpt-4o-mini)")
print("-"*70)
try:
    from openai import OpenAI
    
    # Encode image to base64
    with open(image_file, "rb") as img_file:
        base64_image = base64.b64encode(img_file.read()).decode('utf-8')
    
    client = OpenAI()
    start = time.time()
    
    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{
            "role": "user",
            "content": [
                {"type": "text", "text": "Extract all text from this invoice."},
                {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{base64_image}"}}
            ]
        }]
    )
    
    elapsed = time.time() - start
    print(f"Time: {elapsed:.2f}s")
    # Handle Unicode encoding issues in Windows terminal
    try:
        print(response.choices[0].message.content)
    except UnicodeEncodeError:
        print(response.choices[0].message.content.encode('ascii', 'ignore').decode())
except ImportError:
    print("Not installed. Install with: pip install openai")
except Exception as e:
    print(f"Error: {e}")

print("\n" + "="*70)
print("COMPARISON COMPLETE")
print("="*70)
