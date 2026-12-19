from datetime import datetime
from zoneinfo import ZoneInfo

local_tz = ZoneInfo("Europe/Berlin")
now = datetime.now(local_tz)
time_hhmm = now.strftime("%H:%M")

# 0 = Monday, 6 = Sunday
is_weekday = now.weekday() < 5  # Monday–Friday

# Greeting
hour = now.hour

if 5 <= hour < 11:
    greeting = "Good morning"
elif 11 <= hour < 18:
    greeting = "Good afternoon"
else:
    greeting = "Good evening"

# Exchange opening hours (weekdays only)
nyse_nasdaq = is_weekday and "15:30" <= time_hhmm <= "22:00"
lse         = is_weekday and "09:30" <= time_hhmm <= "17:30"
tse         = is_weekday and "02:00" <= time_hhmm <= "08:00"
dax_six     = is_weekday and "09:00" <= time_hhmm <= "17:30"
crypto      = True  # Crypto trades 24/7
