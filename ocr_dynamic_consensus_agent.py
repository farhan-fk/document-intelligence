"""
===============================================================================
DYNAMIC DOCUMENT CONSENSUS AGENT - For Unknown/Varying Document Types
===============================================================================

CHALLENGE:
- Don't know document type in advance (could be invoice, receipt, contract, form, letter, etc.)
- Don't know what fields exist
- Different documents have completely different structures
- Can't hardcode field comparisons

SOLUTION:
1. Multiple OCR engines extract text
2. LLM analyzes EACH result independently to understand what's important
3. Compare semantic similarity (not field-by-field)
4. Flag discrepancies for human review

USE CASES:
- Processing mixed document types
- Unknown/new document formats
- Research papers, reports, contracts
- Anything where schema isn't known upfront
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
# STEP 1: Multiple OCR Engines (Same as before)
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
                    {"type": "text", "text": "Extract ALL text from this image exactly as it appears. Preserve structure and formatting."},
                    {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{base64_image}"}}
                ]
            }]
        )
        
        text = response.choices[0].message.content
        return {"success": True, "text": text, "method": "openai_vision"}
    except Exception as e:
        return {"success": False, "error": str(e), "method": "openai_vision"}


# ============================================================================
# STEP 2: Dynamic Analysis (No Predefined Schema)
# ============================================================================

def analyze_document_dynamically(text, method_name):
    """
    Let LLM figure out what's important in this document
    WITHOUT predefined schema
    """
    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{
                "role": "user",
                "content": f"""Analyze this document text and extract ALL important information.

DOCUMENT TEXT:
{text}

INSTRUCTIONS:
1. First, identify what TYPE of document this is
2. Extract ALL key information (don't assume schema - find what's actually there)
3. Identify critical data points (numbers, dates, names, amounts, etc.)
4. Rate your confidence 0-100 for the overall extraction

Return as JSON:
{{
    "document_type": "invoice|receipt|contract|table|form|letter|other",
    "confidence": 0-100,
    "key_information": {{
        "descriptive_key_1": "value",
        "descriptive_key_2": "value",
        ...
    }},
    "critical_numbers": [
        {{"description": "what this number represents", "value": 123.45}},
        ...
    ],
    "important_dates": [
        {{"description": "what this date means", "date": "YYYY-MM-DD"}},
        ...
    ],
    "entities": {{
        "names": ["person/company names"],
        "locations": ["addresses/places"],
        "identifiers": ["IDs, reference numbers"]
    }}
}}

Return ONLY valid JSON."""
            }]
        )
        
        result = json.loads(response.choices[0].message.content)
        result["method"] = method_name
        result["raw_text"] = text[:500]  # Keep sample for comparison
        return result
    except Exception as e:
        return {"error": str(e), "method": method_name}


# ============================================================================
# STEP 3: Semantic Consensus (Compare Content, Not Fields)
# ============================================================================

def calculate_semantic_agreement(results):
    """
    Compare results semantically when we don't know the schema
    """
    if len(results) < 2:
        return 0.0, {}
    
    r1, r2 = results[0], results[1]
    
    agreements = {
        "document_type": {},
        "numbers": {},
        "dates": {},
        "entities": {},
        "raw_text": {}
    }
    
    # 1. Document type agreement
    if r1.get("document_type") == r2.get("document_type"):
        agreements["document_type"] = {"score": 1.0, "status": "match", "values": [r1.get("document_type")]}
    else:
        agreements["document_type"] = {"score": 0.5, "status": "mismatch", "values": [r1.get("document_type"), r2.get("document_type")]}
    
    # 2. Critical numbers agreement
    nums1 = {n["value"] for n in r1.get("critical_numbers", [])}
    nums2 = {n["value"] for n in r2.get("critical_numbers", [])}
    
    if nums1 and nums2:
        common_nums = nums1.intersection(nums2)
        all_nums = nums1.union(nums2)
        num_score = len(common_nums) / len(all_nums) if all_nums else 0
        
        agreements["numbers"] = {
            "score": num_score,
            "status": "match" if num_score > 0.8 else "partial" if num_score > 0.5 else "mismatch",
            "common": list(common_nums),
            "only_in_method1": list(nums1 - nums2),
            "only_in_method2": list(nums2 - nums1)
        }
    else:
        agreements["numbers"] = {"score": 0, "status": "insufficient_data"}
    
    # 3. Dates agreement
    dates1 = {d["date"] for d in r1.get("important_dates", [])}
    dates2 = {d["date"] for d in r2.get("important_dates", [])}
    
    if dates1 and dates2:
        common_dates = dates1.intersection(dates2)
        all_dates = dates1.union(dates2)
        date_score = len(common_dates) / len(all_dates) if all_dates else 0
        
        agreements["dates"] = {
            "score": date_score,
            "status": "match" if date_score > 0.8 else "mismatch",
            "common": list(common_dates),
            "discrepancies": list(dates1.symmetric_difference(dates2))
        }
    else:
        agreements["dates"] = {"score": 0, "status": "insufficient_data"}
    
    # 4. Entity agreement (names, locations, IDs)
    entities_score = 0
    entity_count = 0
    
    for entity_type in ["names", "locations", "identifiers"]:
        e1 = set(r1.get("entities", {}).get(entity_type, []))
        e2 = set(r2.get("entities", {}).get(entity_type, []))
        
        if e1 and e2:
            common = e1.intersection(e2)
            all_entities = e1.union(e2)
            score = len(common) / len(all_entities) if all_entities else 0
            entities_score += score
            entity_count += 1
    
    if entity_count > 0:
        agreements["entities"] = {"score": entities_score / entity_count, "status": "checked"}
    else:
        agreements["entities"] = {"score": 0, "status": "insufficient_data"}
    
    # 5. Raw text similarity (fallback check)
    text_similarity = SequenceMatcher(None, r1.get("raw_text", ""), r2.get("raw_text", "")).ratio()
    agreements["raw_text"] = {"score": text_similarity, "status": "similarity_check"}
    
    # Overall score (weighted)
    weights = {
        "document_type": 0.1,
        "numbers": 0.4,  # Critical for invoices/receipts
        "dates": 0.2,
        "entities": 0.2,
        "raw_text": 0.1
    }
    
    overall_score = sum(
        agreements[key]["score"] * weight 
        for key, weight in weights.items() 
        if agreements[key].get("score") is not None
    )
    
    return overall_score, agreements


# ============================================================================
# STEP 4: Dynamic Consensus Agent
# ============================================================================

def run_dynamic_consensus_agent(image_path, confidence_threshold=0.8):
    """
    Multi-OCR consensus for UNKNOWN document types
    
    This agent doesn't assume what fields exist - it discovers them dynamically
    """
    
    print("="*70)
    print(f"🤖 DYNAMIC DOCUMENT CONSENSUS AGENT")
    print("="*70)
    print(f"Image: {image_path}")
    print(f"Confidence Threshold: {confidence_threshold * 100}%")
    print("Note: No predefined schema - discovering structure dynamically\n")
    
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
    
    # Step 2: Analyze each OCR result dynamically (no predefined schema)
    print("🔍 Step 2: Analyzing documents dynamically (discovering structure)...")
    analyzed_results = []
    for ocr in successful_ocrs:
        analysis = analyze_document_dynamically(ocr["text"], ocr["method"])
        if "error" not in analysis:
            analyzed_results.append(analysis)
            print(f"   ✅ {ocr['method']}:")
            print(f"      - Type: {analysis.get('document_type')}")
            print(f"      - Confidence: {analysis.get('confidence')}%")
            print(f"      - Found {len(analysis.get('critical_numbers', []))} critical numbers")
            print(f"      - Found {len(analysis.get('important_dates', []))} dates")
    
    print()
    
    if len(analyzed_results) < 2:
        print("   ⚠️  Could not analyze documents")
        return "HUMAN_REVIEW", None, {"error": "analysis_failed"}
    
    # Step 3: Calculate semantic consensus
    print("🧠 Step 3: Calculating semantic agreement...")
    overall_score, agreements = calculate_semantic_agreement(analyzed_results)
    
    print(f"   Overall Agreement: {overall_score * 100:.1f}%\n")
    print("   Agreement breakdown:")
    for category, details in agreements.items():
        score = details.get("score", 0)
        status = details.get("status", "unknown")
        icon = "✅" if score > 0.8 else "⚠️" if score > 0.5 else "❌"
        print(f"      {icon} {category:15} - {score*100:5.1f}% - {status}")
    
    print()
    
    # Step 4: Check for discrepancies
    print("🔍 Step 4: Checking for critical discrepancies...")
    discrepancies = []
    
    if agreements["numbers"].get("only_in_method1") or agreements["numbers"].get("only_in_method2"):
        discrepancies.append({
            "type": "numbers_mismatch",
            "details": {
                "only_in_pytesseract": agreements["numbers"].get("only_in_method1", []),
                "only_in_openai": agreements["numbers"].get("only_in_method2", [])
            }
        })
        print(f"   ⚠️  Number discrepancies found:")
        print(f"      - Only in pytesseract: {agreements['numbers'].get('only_in_method1', [])}")
        print(f"      - Only in OpenAI: {agreements['numbers'].get('only_in_method2', [])}")
    
    if agreements["dates"].get("discrepancies"):
        discrepancies.append({
            "type": "date_mismatch",
            "details": agreements["dates"]["discrepancies"]
        })
        print(f"   ⚠️  Date discrepancies: {agreements['dates']['discrepancies']}")
    
    if agreements["document_type"].get("status") == "mismatch":
        discrepancies.append({
            "type": "document_type_confusion",
            "details": agreements["document_type"]["values"]
        })
        print(f"   ⚠️  Document type disagreement: {agreements['document_type']['values']}")
    
    if not discrepancies:
        print(f"   ✅ No critical discrepancies found")
    
    print()
    
    # Step 5: Make decision
    print("🎯 Step 5: Decision...")
    
    # Use the higher-confidence result (usually OpenAI)
    best_result = max(analyzed_results, key=lambda x: x.get("confidence", 0))
    
    if overall_score >= confidence_threshold and not discrepancies:
        print(f"   ✅ AUTO-APPROVED (agreement: {overall_score * 100:.1f}%)")
        print(f"   Using result from: {best_result['method']}")
        print(f"   Document type: {best_result.get('document_type')}")
        
        return "AUTO_APPROVED", best_result, {
            "confidence": overall_score,
            "agreements": agreements,
            "all_results": analyzed_results
        }
    
    else:
        print(f"   ⚠️  HUMAN REVIEW NEEDED")
        reasons = []
        if overall_score < confidence_threshold:
            reasons.append(f"Low agreement ({overall_score * 100:.1f}% < {confidence_threshold * 100}%)")
        if discrepancies:
            reasons.append(f"{len(discrepancies)} critical discrepancies found")
        
        print(f"   Reasons: {', '.join(reasons)}")
        
        return "HUMAN_REVIEW", {
            "all_analyses": analyzed_results,
            "discrepancies": discrepancies,
            "suggested_result": best_result
        }, {
            "confidence": overall_score,
            "agreements": agreements,
            "reasons": reasons
        }


# ============================================================================
# STEP 5: Test with Different Document Types
# ============================================================================

if __name__ == "__main__":
    print("TESTING DYNAMIC CONSENSUS AGENT")
    print("This agent handles ANY document type without predefined schema\n")
    
    # Test 1: Invoice (known type)
    print("\n" + "🧾 TEST 1: INVOICE")
    decision, data, metadata = run_dynamic_consensus_agent("invoice.png", confidence_threshold=0.75)
    
    print("\n" + "="*70)
    print("RESULT:")
    print(f"  Decision: {decision}")
    print(f"  Confidence: {metadata.get('confidence', 0) * 100:.1f}%")
    
    if decision == "AUTO_APPROVED":
        print(f"  ✅ Can be auto-processed")
        print(f"  Data preview: {json.dumps({k: v for k, v in data.items() if k not in ['raw_text', 'method']}, indent=2)}")
    else:
        print(f"  ⚠️  Needs human review")
        print(f"  Reasons: {metadata.get('reasons', [])}")
    
    # Note: You can test with other images too
    # decision, data, metadata = run_dynamic_consensus_agent("table.png", confidence_threshold=0.75)
    # decision, data, metadata = run_dynamic_consensus_agent("receipt.jpg", confidence_threshold=0.75)
