# allocation_method2.py
import pandas as pd
from datetime import datetime, timedelta

# Shift definitions
SHIFT_RANGES = {
    "00:00-08:00": (0, 8),
    "08:00-16:00": (8, 16),
    "16:00-00:00": (16, 24),
}

# Constants
CHECKIN_START_OFFSET = 200  # minutes before departure
CHECKIN_END_OFFSET = 30     # minutes before departure

def parse_time_str_to_minutes(time_str):
    """Convert HH:MM string to minutes past midnight."""
    hour, minute = map(int, time_str.strip().split(":"))
    return hour * 60 + minute

def process_all_days(excel_path):
    xl = pd.ExcelFile(excel_path)
    all_days_data = {sheet_name: xl.parse(sheet_name) for sheet_name in xl.sheet_names}
    allocations = {}

    # Store check-in intervals per flight for each airline
    timeline = {}

    for day_str, df in all_days_data.items():
        for _, row in df.iterrows():
            try:
                flight_date = pd.to_datetime(row["flight_date"]).date()
                airline = str(row["CIE"]).strip()
                slot_time = str(row["slot"]).strip()
                dep_minutes = parse_time_str_to_minutes(slot_time)
            except:
                continue

            departure_dt = datetime.combine(flight_date, datetime.min.time()) + timedelta(minutes=dep_minutes)
            checkin_start = departure_dt - timedelta(minutes=CHECKIN_START_OFFSET)
            checkin_end = departure_dt - timedelta(minutes=CHECKIN_END_OFFSET)

            for check_day in {checkin_start.date(), checkin_end.date()}:
                if check_day not in timeline:
                    timeline[check_day] = {shift: {} for shift in SHIFT_RANGES}

                for shift, (h_start, h_end) in SHIFT_RANGES.items():
                    shift_start = datetime.combine(check_day, datetime.min.time()) + timedelta(hours=h_start)
                    shift_end = datetime.combine(check_day, datetime.min.time()) + timedelta(hours=h_end)

                    if shift_start < checkin_end and shift_end > checkin_start:
                        if airline not in timeline[check_day][shift]:
                            timeline[check_day][shift][airline] = []
                        timeline[check_day][shift][airline].append((checkin_start, checkin_end))

    # Now compute max concurrent flights per airline per shift
    for check_day in timeline:
        allocations[check_day] = {}
        for shift, airline_flights in timeline[check_day].items():
            allocations[check_day][shift] = {}
            for airline, intervals in airline_flights.items():
                events = []
                for start, end in intervals:
                    events.append((start, 1))   # flight starts
                    events.append((end, -1))   # flight ends

                events.sort()
                current = 0
                max_concurrent = 0
                for _, delta in events:
                    current += delta
                    max_concurrent = max(max_concurrent, current)

                allocations[check_day][shift][airline] = max_concurrent * 3  # 3 desks per overlapping flight

    return allocations

def build_output_excel(allocations, output_path):
    with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
        for day, shifts in sorted(allocations.items()):
            all_airlines = sorted(set(airline for shift in shifts.values() for airline in shift))
            rows = []

            for shift_name in SHIFT_RANGES:
                row = {"Shift": shift_name}
                total = 0
                for airline in all_airlines:
                    desks = shifts[shift_name].get(airline, 0)
                    row[airline] = desks
                    total += desks
                row["total"] = total
                rows.append(row)

            df = pd.DataFrame(rows)
            df.set_index("Shift", inplace=True)
            df.to_excel(writer, sheet_name=day.strftime("%Y-%m-%d"))

    print(f"✅ Output saved to: {output_path}")