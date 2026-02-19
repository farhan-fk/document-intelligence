"""
===============================================================================
SIMPLE OCR AGENT - Using OpenAI SDK (No LangChain)
===============================================================================

WHAT IS THIS?
A ReAct (Reasoning + Acting) agent that can:
1. Think about what to do
2. Use OCR tool to read images
3. Extract structured data (tax, total) from invoices

LEARNING OBJECTIVES:
- Understand agent loops (think → act → observe)
- Learn OpenAI function calling
- See how tools work without frameworks
===============================================================================
"""

from PIL import Image
import pytesseract
from openai import OpenAI
import json
import os
from dotenv import load_dotenv

load_dotenv()
client = OpenAI()

# ============================================================================
# STEP 1: Define the OCR Tool
# ============================================================================

def ocr_read_document(image_path):
    """Reads an image and returns extracted text using OCR."""
    try:
        text = pytesseract.image_to_string(Image.open(image_path))
        return text
    except Exception as e:
        return f"Error reading image: {e}"


# ============================================================================
# STEP 2: Define Tool Schema for OpenAI
# ============================================================================

tools = [
    {
        "type": "function",
        "function": {
            "name": "ocr_read_document",
            "description": "Reads an image from the given path and returns extracted text using OCR",
            "parameters": {
                "type": "object",
                "properties": {
                    "image_path": {
                        "type": "string",
                        "description": "The path to the image file"
                    }
                },
                "required": ["image_path"]
            }
        }
    }
]

# Map function names to actual Python functions
available_functions = {
    "ocr_read_document": ocr_read_document
}


# ============================================================================
# STEP 3: Agent Loop (ReAct Pattern)
# ============================================================================

def run_agent(task):
    """
    Simple ReAct agent loop:
    1. Reason: Ask LLM what to do
    2. Act: Execute tool if needed
    3. Observe: Get result and continue
    """
    
    messages = [
        {
            "role": "system",
            "content": """You are a helpful assistant that extracts information from documents.

WORKFLOW:
1. If you don't have the document text yet, use the ocr_read_document tool
2. Once you have the OCR text, extract the requested information
3. Return the final answer - DO NOT call tools again after extracting data

REFLECTION: Before each action, think:
- Do I already have all the information needed to answer?
- If YES: Provide the final answer immediately
- If NO: Use the appropriate tool once

Remember: Only use tools when absolutely necessary. Once you have the data, stop and provide the answer."""
        },
        {
            "role": "user",
            "content": task
        }
    ]
    
    print("🤖 Agent starting...\n")
    
    # Agent loop (max 5 iterations to prevent infinite loops)
    for iteration in range(5):
        print(f"📍 Iteration {iteration + 1}")
        
        # Ask LLM what to do next
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=messages,
            tools=tools,
            tool_choice="auto"
        )
        
        response_message = response.choices[0].message
        
        # Check if LLM wants to use a tool
        if response_message.tool_calls:
            print("🔧 LLM wants to use a tool\n")
            
            # Add LLM response to conversation
            messages.append(response_message)
            
            # Execute each tool call
            for tool_call in response_message.tool_calls:
                function_name = tool_call.function.name
                function_args = json.loads(tool_call.function.arguments)
                
                print(f"   Tool: {function_name}")
                print(f"   Args: {function_args}\n")
                
                # Call the actual function
                function_response = available_functions[function_name](**function_args)
                
                print(f"   ✅ Tool result preview: {function_response[:100]}...\n")
                
                # Add tool result to conversation
                messages.append({
                    "tool_call_id": tool_call.id,
                    "role": "tool",
                    "name": function_name,
                    "content": function_response
                })
        
        else:
            # LLM has final answer
            print("✅ Agent complete!\n")
            print("="*70)
            print("FINAL ANSWER:")
            print("="*70)
            print(response_message.content)
            return response_message.content
    
    return "Agent reached max iterations"


# ============================================================================
# STEP 4: Run the Agent
# ============================================================================

if __name__ == "__main__":
    task = """
    Please process the document at 'invoice_simple.png' using the OCR tool 
    and extract the following information in JSON format:
    - tax (CGST + SGST)
    - total
    """
    
    result = run_agent(task)
