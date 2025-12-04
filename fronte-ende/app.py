from flask import Flask, request, jsonify, send_file
from werkzeug.utils import secure_filename
import os
import pandas as pd
from datetime import datetime, timedelta
import math


app = Flask(__name__)

UPLOAD_FOLDER = 'uploads'
OUTPUT_FOLDER = 'outputs'

# Create directories if they don't exist
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(OUTPUT_FOLDER, exist_ok=True)

# Constants
SHIFT_RANGES = {
    "00:00-08:00": (0, 8),
    "08:00-16:00": (8, 16),
    "16:00-00:00": (16, 24),
}

CHECKIN_START_OFFSET = 200  # minutes before departure
CHECKIN_END_OFFSET = 30     # minutes before departure

# Helper functions

def parse_time_str_to_minutes(time_str):
    hour, minute = map(int, time_str.strip().split(":"))
    return hour * 60 + minute

def desks_for_passengers(passenger_count):
    return math.ceil(passenger_count / 50)

# Method 1 processing
def process_all_days_method1(excel_path):
    xl = pd.ExcelFile(excel_path)
    all_days_data = {sheet_name: xl.parse(sheet_name) for sheet_name in xl.sheet_names}
    allocations = {}

    for day_str, df in all_days_data.items():
        for _, row in df.iterrows():
            try:
                flight_date = pd.to_datetime(row["flight_date"]).date()
                airline = str(row["CIE"]).strip()
                pax = int(row["Sts"])
                slot_time = str(row["slot"]).strip()
                dep_minutes = parse_time_str_to_minutes(slot_time)
            except:
                continue

            desks_needed = desks_for_passengers(pax)
            departure_dt = datetime.combine(flight_date, datetime.min.time()) + timedelta(minutes=dep_minutes)
            checkin_start = departure_dt - timedelta(minutes=CHECKIN_START_OFFSET)
            checkin_end = departure_dt - timedelta(minutes=CHECKIN_END_OFFSET)
            checkin_days = set([checkin_start.date(), checkin_end.date()])

            for check_day in checkin_days:
                if check_day not in allocations:
                    allocations[check_day] = {shift: {} for shift in SHIFT_RANGES}

                for shift, (h_start, h_end) in SHIFT_RANGES.items():
                    shift_start = datetime.combine(check_day, datetime.min.time()) + timedelta(hours=h_start)
                    shift_end = datetime.combine(check_day, datetime.min.time()) + timedelta(hours=h_end)

                    if shift_start < checkin_end and shift_end > checkin_start:
                        allocations[check_day][shift][airline] = (
                            allocations[check_day][shift].get(airline, 0) + desks_needed
                        )

    return allocations

def build_output_excel_method1(allocations, output_path):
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

# Method 2 processing
def process_all_days_method2(excel_path):
    print(f"Processing Method 2 for file: {excel_path}")
    xl = pd.ExcelFile(excel_path)
    all_days_data = {sheet_name: xl.parse(sheet_name) for sheet_name in xl.sheet_names}
    allocations = {}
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

    for check_day in timeline:
        allocations[check_day] = {}
        for shift, airline_flights in timeline[check_day].items():
            allocations[check_day][shift] = {}
            for airline, intervals in airline_flights.items():
                events = []
                for start, end in intervals:
                    events.append((start, 1))
                    events.append((end, -1))

                events.sort()
                current = 0
                max_concurrent = 0
                for _, delta in events:
                    current += delta
                    max_concurrent = max(max_concurrent, current)

                allocations[check_day][shift][airline] = max_concurrent * 3

    return allocations

def build_output_excel_method2(allocations, output_path):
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

# Routes

@app.route('/process', methods=['POST'])
def process_excel():
    # Check if the file is included in the request
    print("Received POST request at /process")
    if 'file' not in request.files:
        return jsonify({'error': 'No file uploaded'}), 400

    # Get the file from the request
    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'No selected file'}), 400

    # Secure the filename and save the file
    filename = secure_filename(file.filename)
    filepath = os.path.join(UPLOAD_FOLDER, filename)
    file.save(filepath)

    # Process using Method 1
    method1_result = process_all_days_method1(filepath)
    method1_output_path = os.path.join(OUTPUT_FOLDER, 'method1_output.xlsx')
    build_output_excel_method1(method1_result, method1_output_path)  # Save the result for Method 1

    # Process using Method 2
    method2_result = process_all_days_method2(filepath)
    method2_output_path = os.path.join(OUTPUT_FOLDER, 'method2_output.xlsx')
    build_output_excel_method2(method2_result, method2_output_path)  # Save the result for Method 2
    
    print(f"Method 1 output saved at: {method1_output_path}")
    print(f"Method 2 output saved at: {method2_output_path}")

    # Return a response with links to download both files
    return jsonify({
        'message': 'Files processed successfully',
        'method1_result': 'method1_output.xlsx',
        'method2_result': 'method2_output.xlsx'
    })

@app.route('/download/<method>', methods=['GET'])
def download_file(method):
    # Determine the file path based on the method
    if method == 'method1':
        path = os.path.join(OUTPUT_FOLDER, 'method1_output.xlsx')
    elif method == 'method2':
        path = os.path.join(OUTPUT_FOLDER, 'method2_output.xlsx')
    else:
        return jsonify({'error': 'Invalid method'}), 400

    # Check if the file exists and return it
    if os.path.exists(path):
        return send_file(path, as_attachment=True)
    else:
        return jsonify({'error': 'File not found'}), 404

print(app.url_map)

if __name__ == '__main__':
    app.run(debug=True)
