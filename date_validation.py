from datetime import datetime, timedelta

def validate_date(date: str):
    try:
        res = datetime.strptime(date, "%d-%m-%Y %H:%M")
        if res < datetime.now():
            return "You cannot set a date and time that has already passed."
    except ValueError:
        return "Invalid format. Please use 'day-month-year hour:minute' (e.g., 27-02-2025 23:59)"
    return "ok"

def validate_time(time: str):
    try:
        datetime.strptime(time.strip(), "%H:%M")
        return True
    except ValueError:
        return False 

def is_due(date: str, metric: str) -> bool:
    date = datetime.strptime(date, "%d-%m-%Y %H:%M")
    time_remaining = date - datetime.now()

    time_units = {
        "day": timedelta(days=1),
        "hour": timedelta(hours=1),
        "minute": timedelta(minutes=1),
    }

    unit, value = metric.split("_")
    value = int(value)
    return time_remaining <= time_units[unit] * value
