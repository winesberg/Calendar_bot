import discord
from discord.ext import commands

from config import DISCORD_TOKEN
from event_extractor import extract_event_info, parse_multi_event_message, format_event_summary
from storage import save_event_to_pending, load_pending_events, clear_pending_events
from date_utils import calculate_event_times, get_today
from calendar_sync import create_multiple_events, delete_event_by_description, delete_events_in_timeframe

# Create bot instance (disable built-in help to use custom one)
bot = commands.Bot(command_prefix='!', intents=discord.Intents.all(), help_command=None)

# ============================================================================
# BOT EVENTS
# ============================================================================

@bot.event
async def on_ready():
    print(f'\n✅ {bot.user} has connected to Discord!')
    print(f'📡 Bot is in {len(bot.guilds)} server(s)')
    for guild in bot.guilds:
        print(f'   - {guild.name} (id: {guild.id})')
    print(f'\n💡 Usage: @mention me with events to create them instantly!')
    print(f'💡 Example: @bot tmr 9am team meeting')
    print(f'💡 Recurring: @bot every Saturday 11AM skating class\n')

@bot.event
async def on_message(message):
    """Handle messages that mention the bot - extract and create events instantly"""
    
    # Don't respond to ourselves
    if message.author == bot.user:
        await bot.process_commands(message)
        return
    
    # Check if bot is mentioned
    if bot.user.mentioned_in(message):
        content = message.content
        
        # Parse into individual events
        event_lines = parse_multi_event_message(content)
        
        if not event_lines:
            await message.channel.send("❌ I couldn't find any event information. Try: `@bot tmr 9am meeting`")
            await bot.process_commands(message)
            return
        
        # Send initial processing message
        total_events = len(event_lines)
        processing_msg = await message.channel.send(f"🔄 Processing {total_events} event(s)...")
        
        extracted_events = []
        
        # Process each event line
        for i, event_line in enumerate(event_lines, 1):
            try:
                print(f"\n🔍 Processing event {i}/{total_events}: {event_line}")
                event_data = extract_event_info(event_line)
                extracted_events.append(event_data)
                
            except Exception as e:
                print(f"❌ Error processing event {i}: {e}")
                await message.channel.send(f"⚠️ Error processing event {i}: {event_line[:50]}...")
        
        # Delete processing message
        await processing_msg.delete()
        
        if not extracted_events:
            await message.channel.send("❌ No events could be extracted.")
            await bot.process_commands(message)
            return
        
        # Calculate smart times for non-recurring events on same day
        events_by_date = {}
        recurring_events = []
        
        for event in extracted_events:
            if event.get('recurring'):
                recurring_events.append(event)
            else:
                date = event.get('date', get_today())
                if date not in events_by_date:
                    events_by_date[date] = []
                events_by_date[date].append(event)
        
        final_events = []
        for date in events_by_date:
            processed = calculate_event_times(events_by_date[date])
            final_events.extend(processed)
        
        # Add recurring events (don't adjust their times)
        final_events.extend(recurring_events)
        
        # Create events in Google Calendar
        await message.channel.send(f"📅 Creating {len(final_events)} event(s) in Google Calendar...")
        
        try:
            results = await create_multiple_events(final_events)
            
            # Build response
            if results['success'] > 0:
                response = f"✅ **Created {results['success']} event(s):**\n\n"
                for evt in results['created_events']:
                    start_time = evt['start'].split('T')[1][:5] if 'T' in evt['start'] else 'TBD'
                    recurring_indicator = " 🔄 (Recurring)" if evt.get('recurrence') else ""
                    response += f"• **{evt['summary']}**{recurring_indicator} - {start_time}\n"
                    response += f"  [Open in Calendar]({evt['link']})\n"
                
                await message.channel.send(response)
            
            if results['failed'] > 0:
                error_msg = f"⚠️ Failed to create {results['failed']} event(s): {', '.join(results['errors'])}"
                await message.channel.send(error_msg)
                
        except Exception as e:
            await message.channel.send(f"❌ Error creating calendar events: {str(e)}")
            print(f"Calendar error: {e}")
    
    # Process commands
    await bot.process_commands(message)

# ============================================================================
# BOT COMMANDS
# ============================================================================

@bot.command(name='clear')
async def clear_event(ctx, *, event_description):
    """
    Delete a specific event from Google Calendar.
    Usage: !clear go to TD bank
    """
    await ctx.send(f"🔍 Searching for event: '{event_description}'...")
    
    try:
        result = await delete_event_by_description(event_description)
        
        if result['success']:
            await ctx.send(f"✅ Deleted event: **{result['deleted_event']}**")
        else:
            await ctx.send(f"❌ {result['message']}")
            
    except Exception as e:
        await ctx.send(f"❌ Error: {str(e)}")
        print(f"Delete error: {e}")

@bot.command(name='clear_all')
async def clear_all_events(ctx, *, timeframe):
    """
    Delete all events in a given timeframe.
    Usage: 
      !clear_all tomorrow
      !clear_all from 12 Jan to 15 Jan
      !clear_all next week
    """
    await ctx.send(f"🔍 Searching for events in: '{timeframe}'...")
    
    try:
        result = await delete_events_in_timeframe(timeframe)
        
        if result['success']:
            count = result['deleted_count']
            if count > 0:
                response = f"✅ Deleted {count} event(s):\n"
                for event_name in result['deleted_events'][:10]:  # Show max 10
                    response += f"• {event_name}\n"
                if count > 10:
                    response += f"... and {count - 10} more"
                await ctx.send(response)
            else:
                await ctx.send(f"🔭 No events found in '{timeframe}'")
        else:
            await ctx.send(f"❌ {result['message']}")
            
    except Exception as e:
        await ctx.send(f"❌ Error: {str(e)}")
        print(f"Delete error: {e}")

@bot.command(name='ping')
async def ping(ctx):
    """Check bot status and latency"""
    await ctx.send(f'🏓 Pong! Latency: {round(bot.latency * 1000)}ms')

@bot.command(name='help')
async def help_command(ctx):
    """Show usage instructions"""
    help_text = f"""
📖 **Event Summarizer Bot - Core Functions**

**1️⃣ Create Events (Main Function)**
Just @mention me with your events - they're created instantly!

**Examples:**
```
@{bot.user.name} tmr 9am team meeting
@{bot.user.name} today 5PM go to TD bank for nick
@{bot.user.name}
* tmr 9am standup
* friday 2pm dentist
* nxt wednesday project review
```

**🔄 NEW: Recurring Events**
```
@{bot.user.name} every Saturday 11AM take kid to skating class
@{bot.user.name} 1st of each month from March to June pay tuition
@{bot.user.name} every weekday 9AM standup meeting
@{bot.user.name} every day 8AM morning workout until June 30
@{bot.user.name} every 2 weeks team sync
```

**2️⃣ Delete Specific Event**
`!clear <event description>`
```
!clear go to TD bank
!clear team meeting
```

**3️⃣ Delete All Events in Timeframe**
`!clear_all <timeframe>`
```
!clear_all tomorrow
!clear_all from 12 Jan to 15 Jan
!clear_all next week
```

**4️⃣ Check Bot Status**
`!ping` - Shows bot latency

**Smart Features:**
✅ "tmr" = tomorrow
✅ "nxt wednesday" = next Wednesday
✅ "5PM" extracts correctly
✅ No time? Defaults to 9AM
✅ Location saved as text in event
✅ 🔄 Recurring events with flexible patterns

**Recurring Patterns Supported:**
• Daily: "every day"
• Weekly: "every Saturday", "every Monday and Friday"
• Monthly: "1st of each month", "15th of every month"
• Custom: "every 2 weeks", "every weekday"
• Time-limited: "until June 30", "for 10 occurrences"
"""
    await ctx.send(help_text)

# ============================================================================
# RUN BOT
# ============================================================================

if __name__ == "__main__":
    print("\n" + "="*60)
    print("🤖 Discord Event Summarizer Bot - Starting...")
    print("🔄 Now with Recurring Events Support!")
    print("="*60)
    bot.run(DISCORD_TOKEN)