import os
from dotenv import load_dotenv

# Load environment variables once
load_dotenv()

# Export configuration
DISCORD_TOKEN = os.getenv('DISCORD_TOKEN')
ANTHROPIC_API_KEY = os.getenv('ANTHROPIC_API_KEY')

# Debug output
print(f"\n{'='*60}")
print(f"Configuration Loaded:")
print(f"{'='*60}")
print(f"Discord Token: {'✅ Found' if DISCORD_TOKEN else '❌ Missing'}")
print(f"Anthropic Key: {'✅ Found' if ANTHROPIC_API_KEY else '❌ Missing'}")
if ANTHROPIC_API_KEY:
    print(f"Key Preview: {ANTHROPIC_API_KEY[:15]}...{ANTHROPIC_API_KEY[-4:]}")
print(f"{'='*60}\n")

# Validation
if DISCORD_TOKEN is None:
    print("\n❌ ERROR: Discord token not found!")
    print("Add to .env: DISCORD_TOKEN=your_token_here")
    exit()

if ANTHROPIC_API_KEY is None:
    print("\n⚠️ WARNING: Anthropic API key not found!")
    print("Add to .env: ANTHROPIC_API_KEY=your_key_here")
    print("Bot will run in mock mode.\n")