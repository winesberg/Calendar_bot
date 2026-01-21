# Discord Calendar Bot with Recurring Events

A Discord bot that creates Google Calendar events from natural language, with full support for recurring events.

## Features
- Create single events: `@bot tmr 9am team meeting`
- Create recurring events: `@bot every Saturday 11AM skating`
- Monthly recurring: `@bot 1st of each month pay rent until May`
- Delete events: `!clear team meeting`

## Setup
1. Clone this repo
2. Create `.env` file with:
```
   DISCORD_TOKEN=your_discord_token
   ANTHROPIC_API_KEY=your_anthropic_key  #or any LLMs that you use
```
3. Download `credentials.json` from Google Cloud Console
4. Run: `python calendar_bot04.py`

## Requirements
See `requirements.txt`