"""
SIMPLE OCR AGENT - Easiest to Understand Version
==================================================
This agent reads invoices and extracts data automatically.
"""

from PIL import Image
import pytesseract
from openai import OpenAI
import json
from dotenv import load_dotenv

load_dotenv()
client = OpenAI()


# Tool: Read text from image
def ocr_read_document(image_path):
    text = pytesseract.image_to_string(Image.open(image_path))
    return text


# Tell OpenAI about our tool
tools = [{
    "type": "function",
    "function": {
        "name": "ocr_read_document",
        "description": "Reads text from an image",
        "parameters": {
            "type": "object",
            "properties": {
                "image_path": {"type": "string"}
            },
            "required": ["image_path"]
        }
    }
}]


# Simple agent
def run_agent(task):
    messages = [
        {"role": "system", "content": "You extract data from documents. Use the OCR tool once, then extract the data."},
        {"role": "user", "content": task}
    ]
    
    # Loop max 5 times
    for i in range(5):
        print(f"\nStep {i+1}:")
        
        # Ask LLM what to do
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=messages,
            tools=tools
        )
        
        message = response.choices[0].message
        
        # If LLM wants to use a tool
        if message.tool_calls:
            print("  Using tool...")
            messages.append(message)
            
            # Run the tool
            for tool in message.tool_calls:
                result = ocr_read_document(json.loads(tool.function.arguments)["image_path"])
                
                # Give result back to LLM
                messages.append({
                    "tool_call_id": tool.id,
                    "role": "tool",
                    "name": "ocr_read_document",
                    "content": result
                })
        
        # If LLM has the answer
        else:
            print("  Done!\n")
            print(message.content)
            return message.content
    
    return "Too many steps"


# Run it
task = "Extract tax and total from invoice_simple.png as JSON"
run_agent(task)
