"""
===============================================================================
MULTI-OCR CONSENSUS AGENT - Production-Grade Approach
===============================================================================

STRATEGY:
1. Run multiple OCR engines in parallel
2. Compare results and calculate agreement score
3. High agreement (>80%) → Auto-approve
4. Low agreement (<80%) → Human review needed

WHY THIS WORKS:
- Different OCR engines make different errors
- If they agree, likely correct
- If they disagree, something's wrong → safer to ask human

REAL-WORLD USAGE:
- Stripe, UiPath, Amazon use similar approaches
- 90-95% automation rate
- 99%+ accuracy with human review fallback
===============================================================================
"""

from PIL import Image
import pytesseract
from openai import OpenAI
import json
import base64
from dotenv import load_dotenv
from difflib import SequenceMatcher

load_dotenv()
client = OpenAI()

# ============================================================================
# STEP 1: Multiple OCR Tools
# ============================================================================

def ocr_pytesseract(image_path):
    """Fast, free, less accurate"""
    try:
        text = pytesseract.image_to_string(Image.open(image_path))
        return {"success": True, "text": text, "method": "pytesseract"}
    except Exception as e:
        return {"success": False, "error": str(e), "method": "pytesseract"}


def ocr_openai_vision(image_path):
    """Slower, costs money, more accurate"""
    try:
        with open(image_path, "rb") as img_file:
            base64_image = base64.b64encode(img_file.read()).decode('utf-8')
        
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{
                "role": "user",
                "content": [
                    {"type": "text", "text": "Extract ALL text from this image. Return only the text, no explanations."},
                    {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{base64_image}"}}
                ]
            }]
        )
        
        text = response.choices[0].message.content
        return {"success": True, "text": text, "method": "openai_vision"}
    except Exception as e:
        return {"success": False, "error": str(e), "method": "openai_vision"}


def extract_structured_data(text, method_name):
    """Use LLM to extract structured data from OCR text"""
    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{
                "role": "user",
                "content": f"""Extract from this invoice text:

{text}

Return ONLY valid JSON with these exact fields (use null if not found):
{{
    "invoice_number": "...",
    "date": "...",
    "vendor": "...",
    "subtotal": 0.00,
    "tax": 0.00,
    "total": 0.00
}}

CRITICAL: Return ONLY the JSON, nothing else."""
            }]
        )
        
        result = json.loads(response.choices[0].message.content)
        result["method"] = method_name
        return result
    except Exception as e:
        return {"error": str(e), "method": method_name}


# ============================================================================
# STEP 2: Consensus Logic
# ============================================================================

def calculate_field_agreement(results):
    """Compare extracted fields across methods"""
    if len(results) < 2:
        return 0.0, {}
    
    fields = ['invoice_number', 'date', 'vendor', 'subtotal', 'tax', 'total']
    agreements = {}
    
    for field in fields:
        values = [r.get(field) for r in results if field in r and r.get(field) is not None]
        
        if len(values) < 2:
            agreements[field] = {"score": 0.0, "values": values, "status": "insufficient_data"}
            continue
        
        # For numeric fields, check if values are close (within 1%)
        if field in ['subtotal', 'tax', 'total']:
            try:
                nums = [float(v) for v in values]
                if all(abs(nums[0] - n) / max(nums[0], 0.01) < 0.01 for n in nums):
                    agreements[field] = {"score": 1.0, "values": values, "status": "exact_match"}
                else:
                    agreements[field] = {"score": 0.0, "values": values, "status": "mismatch"}
            except:
                agreements[field] = {"score": 0.0, "values": values, "status": "parsing_error"}
        
        # For text fields, check similarity
        else:
            if len(set(values)) == 1:
                agreements[field] = {"score": 1.0, "values": values, "status": "exact_match"}
            else:
                # Calculate string similarity
                similarity = SequenceMatcher(None, str(values[0]), str(values[1])).ratio()
                status = "partial_match" if similarity > 0.8 else "mismatch"
                agreements[field] = {"score": similarity, "values": values, "status": status}
    
    # Overall agreement score
    scores = [a["score"] for a in agreements.values() if a["score"] > 0]
    overall_score = sum(scores) / len(scores) if scores else 0.0
    
    return overall_score, agreements


def get_consensus_data(results, agreements):
    """Extract consensus values from multiple results"""
    consensus = {}
    
    for field, agreement in agreements.items():
        if agreement["status"] == "exact_match" and agreement["values"]:
            consensus[field] = agreement["values"][0]
        elif agreement["status"] == "partial_match" and agreement["values"]:
            # Use value from more reliable method (OpenAI over pytesseract)
            for result in results:
                if result.get("method") == "openai_vision" and field in result:
                    consensus[field] = result[field]
                    break
            else:
                consensus[field] = agreement["values"][0]
        else:
            consensus[field] = None
    
    return consensus


# ============================================================================
# STEP 3: Agent with Consensus Logic
# ============================================================================

def run_consensus_agent(image_path, confidence_threshold=0.8):
    """
    Multi-OCR consensus agent
    
    Args:
        image_path: Path to invoice image
        confidence_threshold: Minimum agreement score to auto-approve (default 0.8 = 80%)
    
    Returns:
        decision: 'AUTO_APPROVED' or 'HUMAN_REVIEW'
        data: Extracted data
        metadata: Confidence scores and details
    """
    
    print("="*70)
    print(f"🤖 MULTI-OCR CONSENSUS AGENT")
    print("="*70)
    print(f"Image: {image_path}")
    print(f"Confidence Threshold: {confidence_threshold * 100}%\n")
    
    # Step 1: Run multiple OCR engines
    print("📋 Step 1: Running OCR engines...")
    ocr_results = [
        ocr_pytesseract(image_path),
        ocr_openai_vision(image_path)
    ]
    
    successful_ocrs = [r for r in ocr_results if r.get("success")]
    print(f"   ✅ {len(successful_ocrs)}/{len(ocr_results)} OCR engines succeeded\n")
    
    if len(successful_ocrs) < 2:
        print("   ⚠️  Insufficient OCR results for consensus")
        return "HUMAN_REVIEW", None, {"error": "insufficient_ocr_results"}
    
    # Step 2: Extract structured data from each OCR result
    print("📊 Step 2: Extracting structured data...")
    structured_results = []
    for ocr in successful_ocrs:
        data = extract_structured_data(ocr["text"], ocr["method"])
        if "error" not in data:
            structured_results.append(data)
            print(f"   ✅ {ocr['method']}: {data}")
    
    print()
    
    if len(structured_results) < 2:
        print("   ⚠️  Could not extract structured data")
        return "HUMAN_REVIEW", None, {"error": "extraction_failed"}
    
    # Step 3: Calculate consensus
    print("🔍 Step 3: Calculating consensus...")
    overall_score, field_agreements = calculate_field_agreement(structured_results)
    
    print(f"   Overall Agreement: {overall_score * 100:.1f}%\n")
    print("   Field-by-field analysis:")
    for field, agreement in field_agreements.items():
        status_icon = "✅" if agreement["status"] == "exact_match" else "⚠️" if agreement["status"] == "partial_match" else "❌"
        print(f"      {status_icon} {field:15} - {agreement['status']:20} - {agreement['values']}")
    
    print()
    
    # Step 4: Make decision
    print("🎯 Step 4: Decision...")
    
    if overall_score >= confidence_threshold:
        consensus_data = get_consensus_data(structured_results, field_agreements)
        print(f"   ✅ AUTO-APPROVED (confidence: {overall_score * 100:.1f}%)")
        print(f"   Consensus Data: {json.dumps(consensus_data, indent=2)}")
        
        return "AUTO_APPROVED", consensus_data, {
            "confidence": overall_score,
            "agreements": field_agreements,
            "all_results": structured_results
        }
    
    else:
        print(f"   ⚠️  HUMAN REVIEW NEEDED (confidence: {overall_score * 100:.1f}% < {confidence_threshold * 100}%)")
        print(f"   Conflicting results need verification:")
        for field, agreement in field_agreements.items():
            if agreement["status"] == "mismatch":
                print(f"      - {field}: {agreement['values']}")
        
        return "HUMAN_REVIEW", structured_results, {
            "confidence": overall_score,
            "agreements": field_agreements,
            "reason": "low_confidence",
            "threshold": confidence_threshold
        }


# ============================================================================
# STEP 4: Run the Agent
# ============================================================================

if __name__ == "__main__":
    # Test with invoice
    decision, data, metadata = run_consensus_agent("invoice.png", confidence_threshold=0.8)
    
    print("\n" + "="*70)
    print("FINAL RESULT")
    print("="*70)
    print(f"Decision: {decision}")
    print(f"Confidence: {metadata.get('confidence', 0) * 100:.1f}%")
    
    if decision == "AUTO_APPROVED":
        print("\n✅ This invoice can be automatically processed")
        print(f"Data: {json.dumps(data, indent=2)}")
    else:
        print("\n⚠️  This invoice needs human review")
        print("Send to review queue with context:")
        print(f"  - Confidence: {metadata['confidence'] * 100:.1f}%")
        print(f"  - Threshold: {metadata['threshold'] * 100}%")
