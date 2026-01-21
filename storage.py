import json
from datetime import datetime

PENDING_EVENTS_FILE = 'pending_events.json'

def save_event_to_pending(event_data):
    """
    Save extracted event to JSON file
    """
    try:
        events = load_pending_events()
        event_data['created_at'] = datetime.now().isoformat()
        events.append(event_data)
        
        with open(PENDING_EVENTS_FILE, 'w') as f:
            json.dump(events, f, indent=2)
        
        print(f"💾 Saved: {event_data.get('action', 'Unknown')}")
    except Exception as e:
        print(f"❌ Error saving: {e}")
        raise

def load_pending_events():
    """
    Load pending events from JSON file
    """
    try:
        with open(PENDING_EVENTS_FILE, 'r') as f:
            return json.load(f)
    except FileNotFoundError:
        return []
    except Exception as e:
        print(f"❌ Error loading events: {e}")
        return []

def clear_pending_events():
    """
    Clear all pending events
    """
    with open(PENDING_EVENTS_FILE, 'w') as f:
        json.dump([], f)
    print("✅ Cleared all pending events")