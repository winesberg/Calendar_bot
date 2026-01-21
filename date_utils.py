from datetime import datetime, timedelta

def get_today():
    """Get today's date in YYYY-MM-DD format"""
    return datetime.now().strftime('%Y-%m-%d')

def get_tomorrow():
    """Get tomorrow's date"""
    tomorrow = datetime.now() + timedelta(days=1)
    return tomorrow.strftime('%Y-%m-%d')

def get_next_weekday(day_name):
    """
    Get the next occurrence of a weekday (e.g., 'Monday', 'Friday')
    """
    days = {
        'monday': 0, 'tuesday': 1, 'wednesday': 2, 'thursday': 3,
        'friday': 4, 'saturday': 5, 'sunday': 6
    }
    
    day_name = day_name.lower()
    if day_name not in days:
        return get_today()
    
    today = datetime.now()
    target_day = days[day_name]
    current_day = today.weekday()
    
    # Calculate days until next occurrence
    days_ahead = target_day - current_day
    if days_ahead <= 0:  # Target day already happened this week
        days_ahead += 7
    
    next_date = today + timedelta(days=days_ahead)
    return next_date.strftime('%Y-%m-%d')

def get_first_of_month(month_name):
    """
    Get the first day of a given month in the current or next year
    """
    months = {
        'january': 1, 'february': 2, 'march': 3, 'april': 4,
        'may': 5, 'june': 6, 'july': 7, 'august': 8,
        'september': 9, 'october': 10, 'november': 11, 'december': 12
    }
    
    month_name = month_name.lower()
    if month_name not in months:
        return get_today()
    
    today = datetime.now()
    target_month = months[month_name]
    year = today.year
    
    # If the month has already passed this year, use next year
    if target_month < today.month:
        year += 1
    
    return f"{year}-{target_month:02d}-01"

def calculate_event_times(events_on_same_day):
    """
    Calculate start times for multiple events on the same day.
    First event at 9AM, subsequent events at 10AM, 11AM, etc.
    """
    base_hour = 9
    for i, event in enumerate(events_on_same_day):
        if event.get('time') == 'default':
            event['time'] = f"{base_hour + i:02d}:00"
    return events_on_same_day