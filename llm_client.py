from dotenv import load_dotenv
import os
import json
import sqlite3
from datetime import datetime
import requests

load_dotenv()  # This loads the .env file

# ===========================
# Configuration
# ===========================
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "your-api-key-here")
DB_PATH = os.path.join(os.path.dirname(__file__), "expenses.db")

# FREE MODEL with TOOL SUPPORT - Qwen 2.5 7B (Completely Free + Works with Tools!)
MODEL = "qwen/qwen-2.5-7b-instruct:free"

# Load categories from JSON file
with open("categories.json", "r") as f:
    CATEGORIES = json.load(f)

# ===========================
# MCP Tool Functions (Local)
# ===========================
def add_expense(date, amount, category, subcategory="", note=""):
    """Add a new expense entry to the database."""
    with sqlite3.connect(DB_PATH) as c:
        cur = c.execute(
            "INSERT INTO expenses(date, amount, category, subcategory, note) VALUES (?,?,?,?,?)",
            (date, amount, category, subcategory, note)
        )
        return {"status": "ok", "id": cur.lastrowid, "message": f"Expense added successfully with ID {cur.lastrowid}"}

def list_expenses(start_date, end_date):
    """List expense entries within an inclusive date range."""
    with sqlite3.connect(DB_PATH) as c:
        cur = c.execute(
            """
            SELECT id, date, amount, category, subcategory, note
            FROM expenses
            WHERE date BETWEEN ? AND ?
            ORDER BY date DESC, id DESC
            """,
            (start_date, end_date)
        )
        cols = [d[0] for d in cur.description]
        results = [dict(zip(cols, r)) for r in cur.fetchall()]
        return {"expenses": results, "count": len(results)}

def summarize(start_date, end_date, category=None):
    """Summarize expenses by category within an inclusive date range."""
    with sqlite3.connect(DB_PATH) as c:
        query = """
        SELECT category, SUM(amount) AS total_amount
        FROM expenses
        WHERE date BETWEEN ? AND ?
        """
        params = [start_date, end_date]
        
        if category:
            query += " AND category = ?"
            params.append(category)
        
        query += " GROUP BY category ORDER BY total_amount DESC"
        
        cur = c.execute(query, params)
        cols = [d[0] for d in cur.description]
        results = [dict(zip(cols, r)) for r in cur.fetchall()]
        
        # Calculate total
        total = sum(r['total_amount'] for r in results)
        
        return {"summary": results, "total": total, "period": f"{start_date} to {end_date}"}

# ===========================
# Tool Definitions for LLM
# ===========================
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "add_expense",
            "description": "Add a new expense entry to the database. Use today's date if not specified.",
            "parameters": {
                "type": "object",
                "properties": {
                    "date": {
                        "type": "string",
                        "description": "Date in YYYY-MM-DD format"
                    },
                    "amount": {
                        "type": "number",
                        "description": "Amount spent (positive number)"
                    },
                    "category": {
                        "type": "string",
                        "description": f"Expense category. Must be one of: {', '.join(CATEGORIES.keys())}"
                    },
                    "subcategory": {
                        "type": "string",
                        "description": "Optional subcategory within the main category"
                    },
                    "note": {
                        "type": "string",
                        "description": "Optional note or description"
                    }
                },
                "required": ["date", "amount", "category"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "list_expenses",
            "description": "List all expenses within a date range. Returns detailed expense entries.",
            "parameters": {
                "type": "object",
                "properties": {
                    "start_date": {
                        "type": "string",
                        "description": "Start date in YYYY-MM-DD format"
                    },
                    "end_date": {
                        "type": "string",
                        "description": "End date in YYYY-MM-DD format"
                    }
                },
                "required": ["start_date", "end_date"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "summarize",
            "description": "Get a summary of expenses by category for a date range. Shows total spending per category.",
            "parameters": {
                "type": "object",
                "properties": {
                    "start_date": {
                        "type": "string",
                        "description": "Start date in YYYY-MM-DD format"
                    },
                    "end_date": {
                        "type": "string",
                        "description": "End date in YYYY-MM-DD format"
                    },
                    "category": {
                        "type": "string",
                        "description": "Optional: filter by specific category"
                    }
                },
                "required": ["start_date", "end_date"]
            }
        }
    }
]

# ===========================
# LLM Integration
# ===========================
def call_openrouter(messages, tools=None):
    """Call OpenRouter API with tool support."""
    headers = {
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
        "Content-Type": "application/json",
        "HTTP-Referer": "http://localhost:3000",
        "X-Title": "Expense Tracker Assistant"
    }
    
    payload = {
        "model": MODEL,
        "messages": messages,
        "max_tokens": 2000  # Reasonable limit for free tier
    }
    
    if tools:
        payload["tools"] = tools
        payload["tool_choice"] = "auto"
    
    response = requests.post(
        "https://openrouter.ai/api/v1/chat/completions",
        headers=headers,
        json=payload
    )
    
    if response.status_code != 200:
        raise Exception(f"OpenRouter API error: {response.status_code} - {response.text}")
    
    return response.json()

def execute_tool(tool_name, arguments):
    """Execute the requested tool function."""
    tool_functions = {
        "add_expense": add_expense,
        "list_expenses": list_expenses,
        "summarize": summarize
    }
    
    if tool_name not in tool_functions:
        return {"error": f"Unknown tool: {tool_name}"}
    
    try:
        result = tool_functions[tool_name](**arguments)
        return result
    except Exception as e:
        return {"error": str(e)}

# ===========================
# Main Chat Loop
# ===========================
def chat():
    """Main chat interface with the LLM."""
    print("=" * 60)
    print("💰 Expense Tracker Assistant (Powered by Qwen AI)")
    print("=" * 60)
    print(f"Model: {MODEL}")
    print(f"Available categories: {', '.join(CATEGORIES.keys())}")
    print("\nExamples:")
    print("  - 'I spent $50 on groceries today'")
    print("  - 'Show me all expenses this month'")
    print("  - 'What did I spend on food last week?'")
    print("  - 'Add $30 for dinner on 2024-12-25'")
    print("\nType 'quit' or 'exit' to end the conversation.")
    print("=" * 60)
    print()
    
    # System prompt to guide the LLM
    system_message = {
        "role": "system",
        "content": f"""You are a helpful expense tracking assistant. You help users manage their expenses using the available tools.

Today's date is: {datetime.now().strftime('%Y-%m-%d')}

Available expense categories: {json.dumps(list(CATEGORIES.keys()))}

When users mention expenses:
1. Extract the amount, date (use today if not specified), and category
2. Use the add_expense tool to record it
3. Confirm the expense was added

When users ask about their expenses:
1. Determine the appropriate date range
2. Use list_expenses or summarize tool as appropriate
3. Present the information clearly

Be friendly, concise, and helpful. Always confirm actions taken."""
    }
    
    messages = [system_message]
    
    while True:
        # Get user input
        user_input = input("\n👤 You: ").strip()
        
        if user_input.lower() in ['quit', 'exit', 'bye']:
            print("\n👋 Goodbye! Your expenses have been saved.")
            break
        
        if not user_input:
            continue
        
        # Add user message
        messages.append({"role": "user", "content": user_input})
        
        # Call LLM with tools
        try:
            response = call_openrouter(messages, tools=TOOLS)
            assistant_message = response['choices'][0]['message']
            
            # Check if LLM wants to use tools
            if assistant_message.get('tool_calls'):
                # Add assistant's tool call message
                messages.append(assistant_message)
                
                # Execute each tool call
                for tool_call in assistant_message['tool_calls']:
                    tool_name = tool_call['function']['name']
                    tool_args = json.loads(tool_call['function']['arguments'])
                    
                    print(f"\n🔧 Executing: {tool_name}({json.dumps(tool_args, indent=2)})")
                    
                    # Execute the tool
                    tool_result = execute_tool(tool_name, tool_args)
                    
                    # Add tool result to messages
                    messages.append({
                        "role": "tool",
                        "tool_call_id": tool_call['id'],
                        "name": tool_name,
                        "content": json.dumps(tool_result)
                    })
                
                # Get final response from LLM after tool execution
                response = call_openrouter(messages)
                assistant_message = response['choices'][0]['message']
            
            # Display assistant's response
            assistant_text = assistant_message.get('content', '')
            if assistant_text:
                print(f"\n🤖 Assistant: {assistant_text}")
            
            # Add assistant's final message
            messages.append({"role": "assistant", "content": assistant_text})
            
        except Exception as e:
            print(f"\n❌ Error: {e}")
            print("Please try again or check your API key configuration.")

# ===========================
# Entry Point
# ===========================
if __name__ == "__main__":
    # Check for API key
    if OPENROUTER_API_KEY == "your-api-key-here":
        print("⚠️  WARNING: Please set your OPENROUTER_API_KEY environment variable!")
        print("You can get one from: https://openrouter.ai/keys")
        print("\nOn Linux/Mac: export OPENROUTER_API_KEY='your-key-here'")
        print("On Windows: set OPENROUTER_API_KEY=your-key-here")
        print()
    
    chat()