import os
import pickle
import asyncio
from datetime import datetime, timedelta
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

# If modifying these scopes, delete the file token.pickle
SCOPES = ['https://www.googleapis.com/auth/calendar']

def get_calendar_service():
    """
    Authenticate and return Google Calendar service object.
    Creates token.pickle file on first run for future authentication.
    """
    creds = None
    
    # Token file stores user's access and refresh tokens
    if os.path.exists('token.pickle'):
        with open('token.pickle', 'rb') as token:
            creds = pickle.load(token)
    
    # If no valid credentials, let user log in
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not os.path.exists('credentials.json'):
                raise FileNotFoundError(
                    "credentials.json not found! Please download OAuth credentials from Google Cloud Console."
                )
            flow = InstalledAppFlow.from_client_secrets_file('credentials.json', SCOPES)
            creds = flow.run_local_server(port=0)
        
        # Save credentials for next run
        with open('token.pickle', 'wb') as token:
            pickle.dump(creds, token)
    
    service = build('calendar', 'v3', credentials=creds)
    return service

async def create_calendar_event(event_data):
    """
    Create a single event in Google Calendar (async).
    Now supports recurring events!
    
    Args:
        event_data: Dictionary with keys: date, time, duration, action, location, recurring, recurrence_rule
    
    Returns:
        Created event object or None if failed
    """
    try:
        # Run blocking Google API call in executor
        loop = asyncio.get_event_loop()
        created_event = await loop.run_in_executor(None, _create_event_sync, event_data)
        
        if created_event:
            recurring_label = " 🔄" if event_data.get('recurring') else ""
            print(f"✅ Created event{recurring_label}: {created_event.get('summary')} - {created_event.get('htmlLink')}")
        return created_event
        
    except Exception as e:
        print(f"❌ Error creating event: {e}")
        return None

def _create_event_sync(event_data):
    """Synchronous helper for creating calendar event (now supports recurrence)"""
    service = get_calendar_service()
    
  # Parse date and time
    date_str = event_data.get('date')
    time_str = event_data.get('time', '09:00')
    duration = event_data.get('duration', 60)

# Handle "default" time
    if time_str == 'default':
        time_str = '09:00'

print(f"📅 Date: {date_str}, Time: {time_str}, Duration: {duration}min")

# Create datetime objects
start_datetime = datetime.strptime(f"{date_str} {time_str}", "%Y-%m-%d %H:%M")
    
    # Create datetime objects
    start_datetime = datetime.strptime(f"{date_str} {time_str}", "%Y-%m-%d %H:%M")
    end_datetime = start_datetime + timedelta(minutes=duration)
    
    # Build event object
    event = {
        'summary': event_data.get('action', 'Event'),
        'start': {
            'dateTime': start_datetime.isoformat(),
            'timeZone': 'America/Toronto',  # Change to your timezone
        },
        'end': {
            'dateTime': end_datetime.isoformat(),
            'timeZone': 'America/Toronto',
        },
        'description': f"Created by Discord Bot\n\nRaw input: {event_data.get('raw_input', 'N/A')}",
    }
    
    # Add location if provided
    location = event_data.get('location', 'None')
    if location and location != 'None':
        event['location'] = location
    
    # ADD RECURRENCE RULE IF APPLICABLE
    if event_data.get('recurring', False):
        rrule = build_rrule(event_data.get('recurrence_rule', {}))
        if rrule:
            event['recurrence'] = [rrule]
            print(f"🔄 Adding recurrence: {rrule}")
    
    # Create the event
    created_event = service.events().insert(calendarId='primary', body=event).execute()
    return created_event

def build_rrule(recurrence_rule):
    """
    Build RFC 5545 RRULE string from recurrence_rule dictionary.
    
    Examples:
    - RRULE:FREQ=WEEKLY;BYDAY=SA
    - RRULE:FREQ=MONTHLY;BYMONTHDAY=1;UNTIL=20260630T235959Z
    - RRULE:FREQ=DAILY;COUNT=10
    
    Args:
        recurrence_rule: Dictionary with frequency, interval, by_day, by_month_day, until, count
    
    Returns:
        RRULE string or None
    """
    if not recurrence_rule or not recurrence_rule.get('frequency'):
        return None
    
    parts = [f"FREQ={recurrence_rule['frequency']}"]
    
    # Interval (e.g., every 2 weeks)
    interval = recurrence_rule.get('interval', 1)
    if interval and interval > 1:
        parts.append(f"INTERVAL={interval}")
    
    # By day (for weekly/monthly - e.g., MO,TU,FR)
    by_day = recurrence_rule.get('by_day')
    if by_day and isinstance(by_day, list) and len(by_day) > 0:
        parts.append(f"BYDAY={','.join(by_day)}")
    
    # By month day (for monthly - e.g., 1st, 15th)
    by_month_day = recurrence_rule.get('by_month_day')
    if by_month_day and isinstance(by_month_day, list) and len(by_month_day) > 0:
        parts.append(f"BYMONTHDAY={','.join(map(str, by_month_day))}")
    
    # Until date (end date for recurrence)
    until = recurrence_rule.get('until')
    if until and until != "null":
        # Convert to datetime format required by RRULE
        try:
            until_dt = datetime.strptime(until, "%Y-%m-%d")
            until_str = until_dt.strftime("%Y%m%dT235959Z")
            parts.append(f"UNTIL={until_str}")
        except ValueError:
            print(f"⚠️ Invalid until date: {until}")
    
    # Count (number of occurrences - alternative to UNTIL)
    count = recurrence_rule.get('count')
    if count and not until:  # Only use COUNT if no UNTIL
        parts.append(f"COUNT={count}")
    
    rrule = f"RRULE:{';'.join(parts)}"
    return rrule

async def create_multiple_events(events_list):
    """
    Create multiple events in Google Calendar (async).
    
    Args:
        events_list: List of event dictionaries
    
    Returns:
        Dictionary with success/failure counts and created events
    """
    results = {
        'success': 0,
        'failed': 0,
        'created_events': [],
        'errors': []
    }
    
    for i, event_data in enumerate(events_list, 1):
        recurring_label = " 🔄" if event_data.get('recurring') else ""
        print(f"\n📅 Creating event{recurring_label} {i}/{len(events_list)}: {event_data.get('action', 'Unknown')}")
        
        created_event = await create_calendar_event(event_data)
        
        if created_event:
            results['success'] += 1
            results['created_events'].append({
                'summary': created_event.get('summary'),
                'link': created_event.get('htmlLink'),
                'start': created_event['start'].get('dateTime'),
                'recurrence': created_event.get('recurrence')  # Include recurrence info
            })
        else:
            results['failed'] += 1
            results['errors'].append(event_data.get('action', 'Unknown event'))
    
    return results

async def test_calendar_connection():
    """
    Test Google Calendar API connection by listing next 5 events (async).
    """
    try:
        # Run blocking call in executor
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(None, _test_connection_sync)
        return result
        
    except Exception as e:
        print(f"❌ Calendar connection failed: {e}")
        return False

def _test_connection_sync():
    """Synchronous helper for testing connection"""
    service = get_calendar_service()
    
    # Get upcoming events
    now = datetime.utcnow().isoformat() + 'Z'
    print("\n🔍 Testing Calendar Connection - Fetching next 5 events...")
    
    events_result = service.events().list(
        calendarId='primary',
        timeMin=now,
        maxResults=5,
        singleEvents=True,
        orderBy='startTime'
    ).execute()
    
    events = events_result.get('items', [])
    
    if not events:
        print("✅ Connected! No upcoming events found.")
    else:
        print(f"✅ Connected! Found {len(events)} upcoming events:")
        for event in events:
            start = event['start'].get('dateTime', event['start'].get('date'))
            print(f"  - {start}: {event['summary']}")
    
    return True

async def delete_event_by_description(description):
    """
    Delete a calendar event by searching for description/summary.
    
    Args:
        description: Natural language description to search for
    
    Returns:
        Dictionary with success status and message
    """
    try:
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(None, _delete_event_sync, description)
        return result
    except Exception as e:
        print(f"❌ Error deleting event: {e}")
        return {'success': False, 'message': str(e)}

def _delete_event_sync(description):
    """Synchronous helper for deleting event by description"""
    service = get_calendar_service()
    
    # Search for events matching description
    now = datetime.utcnow().isoformat() + 'Z'
    future = (datetime.utcnow() + timedelta(days=365)).isoformat() + 'Z'
    
    events_result = service.events().list(
        calendarId='primary',
        timeMin=now,
        timeMax=future,
        q=description,
        singleEvents=True,
        orderBy='startTime'
    ).execute()
    
    events = events_result.get('items', [])
    
    if not events:
        return {'success': False, 'message': f"No events found matching '{description}'"}
    
    # Delete the first matching event
    event_to_delete = events[0]
    service.events().delete(calendarId='primary', eventId=event_to_delete['id']).execute()
    
    print(f"✅ Deleted: {event_to_delete.get('summary')}")
    return {
        'success': True,
        'deleted_event': event_to_delete.get('summary'),
        'message': 'Event deleted successfully'
    }

async def delete_events_in_timeframe(timeframe_description):
    """
    Delete all events in a given timeframe.
    
    Args:
        timeframe_description: Natural language like "tomorrow", "from 12 Jan to 15 Jan"
    
    Returns:
        Dictionary with success status and deleted events
    """
    try:
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(None, _delete_timeframe_sync, timeframe_description)
        return result
    except Exception as e:
        print(f"❌ Error deleting events: {e}")
        return {'success': False, 'message': str(e)}

def _delete_timeframe_sync(timeframe_description):
    """Synchronous helper for deleting events in timeframe"""
    service = get_calendar_service()
    
    # Parse timeframe
    start_date, end_date = _parse_timeframe(timeframe_description)
    
    if not start_date or not end_date:
        return {'success': False, 'message': f"Couldn't understand timeframe: '{timeframe_description}'"}
    
    # Get events in timeframe
    events_result = service.events().list(
        calendarId='primary',
        timeMin=start_date,
        timeMax=end_date,
        singleEvents=True,
        orderBy='startTime'
    ).execute()
    
    events = events_result.get('items', [])
    
    if not events:
        return {
            'success': True,
            'deleted_count': 0,
            'deleted_events': [],
            'message': 'No events found in timeframe'
        }
    
    # Delete all events in timeframe
    deleted_events = []
    for event in events:
        try:
            service.events().delete(calendarId='primary', eventId=event['id']).execute()
            deleted_events.append(event.get('summary', 'Untitled'))
            print(f"✅ Deleted: {event.get('summary')}")
        except Exception as e:
            print(f"❌ Failed to delete {event.get('summary')}: {e}")
    
    return {
        'success': True,
        'deleted_count': len(deleted_events),
        'deleted_events': deleted_events,
        'message': f'Deleted {len(deleted_events)} events'
    }

def _parse_timeframe(description):
    """
    Parse natural language timeframe into start/end dates.
    
    Returns:
        Tuple of (start_date_iso, end_date_iso)
    """
    description_lower = description.lower()
    now = datetime.now()
    
    # Handle "tomorrow"
    if 'tomorrow' in description_lower or 'tmr' in description_lower:
        tomorrow = now + timedelta(days=1)
        start = tomorrow.replace(hour=0, minute=0, second=0, microsecond=0)
        end = tomorrow.replace(hour=23, minute=59, second=59, microsecond=0)
        return start.isoformat() + 'Z', end.isoformat() + 'Z'
    
    # Handle "today"
    if 'today' in description_lower:
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        end = now.replace(hour=23, minute=59, second=59, microsecond=0)
        return start.isoformat() + 'Z', end.isoformat() + 'Z'
    
    # Handle "next week"
    if 'next week' in description_lower:
        start = now + timedelta(days=(7 - now.weekday()))
        end = start + timedelta(days=7)
        start = start.replace(hour=0, minute=0, second=0, microsecond=0)
        end = end.replace(hour=23, minute=59, second=59, microsecond=0)
        return start.isoformat() + 'Z', end.isoformat() + 'Z'
    
    # Handle "from X to Y" - basic parsing
    if 'from' in description_lower and 'to' in description_lower:
        # Simple date extraction - you can enhance this
        # For now, default to next 7 days
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        end = (now + timedelta(days=7)).replace(hour=23, minute=59, second=59, microsecond=0)
        return start.isoformat() + 'Z', end.isoformat() + 'Z'
    
    # Default: couldn't parse
    return None, None