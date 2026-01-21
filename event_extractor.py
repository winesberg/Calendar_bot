import re
import json
import anthropic
from datetime import datetime

from config import ANTHROPIC_API_KEY
from date_utils import get_today, get_tomorrow, get_next_weekday, get_first_of_month

# ============================================================================
# MESSAGE PARSING
# ============================================================================

def parse_multi_event_message(message_text):
    """
    Parse a message that might contain multiple events.
    Handles both bullet points (*) and newline-separated events.
    """
    # Clean up the message - remove bot mention
    message_text = re.sub(r'<@!?\d+>', '', message_text).strip()
    
    # Split by newlines or bullet points
    lines = []
    
    # First try to split by asterisk bullets
    if '*' in message_text:
        parts = message_text.split('*')
        for part in parts:
            cleaned = part.strip()
            if cleaned and len(cleaned) > 3:  # Ignore very short fragments
                lines.append(cleaned)
    else:
        # Split by newlines
        parts = message_text.split('\n')
        for part in parts:
            cleaned = part.strip()
            if cleaned and len(cleaned) > 3:
                lines.append(cleaned)
    
    # If no splits found, treat whole message as single event
    if not lines:
        lines = [message_text]
    
    return lines

# ============================================================================
# LLM EXTRACTION
# ============================================================================

def extract_event_info(message_text):
    """
    Use Claude to extract structured event data from natural language.
    Now supports recurring events!
    """
    if ANTHROPIC_API_KEY is None:
        print("⚠️  Running in MOCK mode (no API key)")
        return create_mock_event(message_text)
    
    try:
        client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
        
        today = get_today()
        current_time = datetime.now().strftime('%H:%M')
        
        prompt = f"""You are an event extraction assistant. Extract event information from natural language and return ONLY valid JSON.

Today's date: {today}
Current time: {current_time}

Input message: "{message_text}"

RULES FOR EXTRACTION:
1. DATE HANDLING:
   - "tmr", "tomorrow" → tomorrow's date
   - "nxt wednesday", "next wednesday", "wednesday" → next occurrence of that weekday
   - "friday", "monday", etc (without "next") → assume next occurrence
   - "some day in July", "in March" → first day of that month (use current year if month hasn't passed, else next year)
   - "today" → today's date
   - If NO date given → use today's date
   - For recurring events, use the first occurrence date
   - Always return date in YYYY-MM-DD format

2. TIME HANDLING:
   - IMPORTANT: Look carefully for time indicators like "5PM", "3pm", "9am", "2:30pm"
   - If you see ANY time in the message, extract it - don't default to "default"
   - Examples: "5PM" → "17:00", "9am" → "09:00", "2:30pm" → "14:30"
   - "go to TD bank 5PM" → time is "17:00" (NOT default)
   - If NO time mentioned at all → return "default" (will be set to 9AM or later if multiple events)
   - Convert to 24-hour format HH:MM
   
3. DURATION:
   - If NO duration given → 60 (default 1 hour)
   - Convert to minutes (e.g., "2 hours" → 120, "30 mins" → 30)

4. ACTION:
   - Extract the main activity/event description
   - Be concise but descriptive
   - Examples: "team meeting", "project MOON", "go to TD bank for nick", "pay tuition to kid school"

5. LOCATION:
   - If NO location given → "None"
   - Always return as plain text (addresses, room numbers, etc.)
   - Examples: "9425 Leslie Street", "room 204", "conference room A"

6. RECURRENCE HANDLING (NEW!):
   - Detect if event repeats: "every Saturday", "1st of each month", "every weekday", "weekly", "daily"
   - For recurring events, set "recurring": true and provide "recurrence_rule"
   - Examples:
     * "every Saturday 11AM skating" → {{"recurring": true, "frequency": "WEEKLY", "by_day": ["SA"]}}
     * "1st of each month from March to June pay tuition" → {{"recurring": true, "frequency": "MONTHLY", "by_month_day": [1], "until": "2026-06-30"}}
     * "every weekday 9AM standup" → {{"recurring": true, "frequency": "WEEKLY", "by_day": ["MO","TU","WE","TH","FR"]}}
     * "every day 8AM workout" → {{"recurring": true, "frequency": "DAILY"}}
     * "every 2 weeks team sync" → {{"recurring": true, "frequency": "WEEKLY", "interval": 2}}
   - If NOT recurring → {{"recurring": false}}
   - For monthly recurrence on specific day: "1st of month" → by_month_day: [1], "15th of month" → by_month_day: [15]

Return ONLY this JSON structure (no markdown, no explanation):
{{
  "date": "YYYY-MM-DD",
  "time": "HH:MM or default",
  "duration": 60,
  "action": "event description",
  "location": "location or None",
  "recurring": false,
  "recurrence_rule": {{
    "frequency": "DAILY|WEEKLY|MONTHLY|YEARLY",
    "interval": 1,
    "by_day": ["SA"],
    "by_month_day": [1],
    "until": "YYYY-MM-DD or null",
    "count": null
  }}
}}

RECURRENCE_RULE DETAILS (only include if recurring is true):
- frequency: DAILY, WEEKLY, MONTHLY, or YEARLY
- interval: Every N days/weeks/months (default 1, omit if 1)
- by_day: Days of week (only for WEEKLY/MONTHLY) - use 2-letter codes: MO, TU, WE, TH, FR, SA, SU
- by_month_day: Day of month (only for MONTHLY) - [1] for 1st, [15] for 15th, [28] for 28th, etc.
- until: End date (YYYY-MM-DD) or null for indefinite
- count: Number of occurrences (alternative to until) or null

Examples of recurrence_rule:
- Every Saturday: {{"frequency": "WEEKLY", "by_day": ["SA"]}}
- 1st of month Mar-Jun: {{"frequency": "MONTHLY", "by_month_day": [1], "until": "2026-06-30"}}
- Every weekday: {{"frequency": "WEEKLY", "by_day": ["MO","TU","WE","TH","FR"]}}
- Daily for 30 days: {{"frequency": "DAILY", "count": 30}}"""

        message = client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=1024,
            messages=[{"role": "user", "content": prompt}]
        )
        
        # Extract JSON from response
        response_text = message.content[0].text.strip()
        
        # Remove markdown code blocks if present
        response_text = re.sub(r'^```json\s*|\s*```$', '', response_text, flags=re.MULTILINE)
        response_text = response_text.strip()
        
        # Parse JSON
        event_data = json.loads(response_text)
        
        # Post-process date interpretations
        event_data = post_process_event_data(event_data, message_text)
        
        # Store raw input for reference
        event_data['raw_input'] = message_text
        
        print(f"✅ Extracted event: {event_data}")
        return event_data
        
    except json.JSONDecodeError as e:
        print(f"❌ JSON parsing error: {e}")
        print(f"Response was: {response_text}")
        return create_mock_event(message_text)
    except Exception as e:
        print(f"❌ Error in LLM extraction: {e}")
        return create_mock_event(message_text)

def post_process_event_data(event_data, original_message):
    """
    Additional processing for date/time edge cases that LLM might miss
    """
    original_lower = original_message.lower()
    
    # Handle common abbreviations
    if 'tmr' in original_lower:
        event_data['date'] = get_tomorrow()
    
    # Detect weekday names and ensure they're in the future
    weekdays = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday']
    for day in weekdays:
        if day in original_lower or 'nxt ' + day in original_lower:
            # Only set date if not recurring on that day
            if not (event_data.get('recurring') and 
                    event_data.get('recurrence_rule', {}).get('by_day')):
                event_data['date'] = get_next_weekday(day)
            break
    
    # Detect month names
    months = ['january', 'february', 'march', 'april', 'may', 'june', 
              'july', 'august', 'september', 'october', 'november', 'december']
    for month in months:
        if month in original_lower and ('some day' in original_lower or 'in ' + month in original_lower):
            if not any(char.isdigit() for char in original_message.split(month)[0]):
                event_data['date'] = get_first_of_month(month)
                break
    
    return event_data

def create_mock_event(message_text):
    """Fallback mock event when API is unavailable"""
    return {
        "date": get_today(),
        "time": "default",
        "duration": 60,
        "action": f"Event: {message_text[:50]}",
        "location": "None",
        "recurring": False,
        "raw_input": message_text
    }

# ============================================================================
# FORMATTING
# ============================================================================

def format_event_summary(event_data):
    """Format extracted event data into a readable summary"""
    time_display = event_data.get('time', 'default')
    if time_display == 'default':
        time_display = "09:00 (default)"
    
    location = event_data.get('location', 'None')
    recurring_indicator = " 🔄 (Recurring)" if event_data.get('recurring') else ""
    
    return f"""**{event_data.get('action', 'Event')}**{recurring_indicator}
📅 {event_data.get('date')} at {time_display} ({event_data.get('duration', 60)}min)
📍 {location}"""