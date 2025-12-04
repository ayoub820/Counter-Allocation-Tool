# app.py
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
import os
import pandas as pd
from datetime import datetime, timedelta
from method1 import process_all_days, build_output_excel
from method2 import process_all_days as process_all_days_method2, build_output_excel as build_output_excel_method2
from method3 import process_flight_schedule as process_method3



#################################### EXCEL FILTERING #################################### 

app = Flask(__name__)
CORS(app)

# Directory for storing uploaded and processed files
UPLOAD_FOLDER = 'uploads'
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# === Your original functions (unchanged) ===
def filter_excel(file_path, output_path):
    df = pd.read_excel(file_path)
    columns_to_remove = ['tr fly', 'Rsn', 'Term', 'Code', 'Calc Ops', 'A/c', 'TR Tm', 'Org', 'Sv', 'Via']
    df.drop(columns=[col for col in columns_to_remove if col in df.columns], inplace=True)
    df = df[df['A/D'] == 'D']
    df = df[df['Sts'] != '0']
    df = df[df['Ops'] == 'J']
    df.to_excel(output_path, index=False)
    print(f"Filtered Excel file saved as {output_path}")
    return df

def generate_flight_schedule(flight_table):
    flights = []
    for _, row in flight_table.iterrows():
        start = datetime.strptime(str(row['Pd St.']).split()[0], "%Y-%m-%d")
        end = datetime.strptime(str(row['Pd End']).split()[0], "%Y-%m-%d")
        weekday = int(row['Freq.']) - 1
        frequency = int(row['WF'])

        Flt = row['Flt']
        Sts = row['Sts']
        slot = row['slot']
        SLOT = row['SLOT']
        CIE = row['CIE']
        Schd = row['Schd']
        ReqT = row['ReqT']

        current = start + timedelta(days=(weekday - start.weekday()) % 7)
        while current <= end:
            for _ in range(frequency):
                flights.append({
                    'flight_date': current.strftime("%Y-%m-%d"),
                    'CIE': CIE,
                    'Flt': Flt,
                    'Sts': Sts,
                    'Schd': Schd,
                    'ReqT': ReqT,
                    'SLOT': SLOT,
                    'slot': slot,
                })
            current += timedelta(days=7)
    return pd.DataFrame(flights)

def save_flight_schedule(schedule_df, output_file):
    grouped = {date: group for date, group in schedule_df.groupby("flight_date")}
    with pd.ExcelWriter(output_file, engine='xlsxwriter') as writer:
        for date, data in grouped.items():
            sheet_name = str(date)[:31]  # Excel sheet name max 31 characters
            data.to_excel(writer, sheet_name=sheet_name, index=False)
    print(f"Flight schedule saved as {output_file}")

# === Flask routes ===

@app.route("/upload", methods=["POST"])
def upload_file():
    if 'file' not in request.files:
        return jsonify({"error": "No file uploaded"}), 400

    file = request.files['file']
    if file.filename == "":
        return jsonify({"error": "No filename given"}), 400

    # Get the method parameter (default to 1 if not specified)
    method = request.args.get('method', default='1', type=str)

    input_path = os.path.join(UPLOAD_FOLDER, file.filename)
    file.save(input_path)

    # Set output filenames
    filtered_filename = "filtered_" + file.filename
    schedule_filename = "schedule_" + file.filename
    filtered_path = os.path.join(UPLOAD_FOLDER, filtered_filename)
    schedule_path = os.path.join(UPLOAD_FOLDER, schedule_filename)

    try:
        # Step 1: Filter
        df_filtered = filter_excel(input_path, filtered_path)

        # Step 2: Generate flight schedule
        schedule_df = generate_flight_schedule(df_filtered)
        save_flight_schedule(schedule_df, schedule_path)

        # Step 3: Run allocation logic
        if method == '1':
            allocations = process_all_days(schedule_path)
            allocation_filename = "allocation_" + file.filename
            allocation_path = os.path.join(UPLOAD_FOLDER, allocation_filename)
            build_output_excel(allocations, allocation_path)
        elif method == '2':
            allocations = process_all_days_method2(schedule_path)
            allocation_filename = "allocation_" + file.filename
            allocation_path = os.path.join(UPLOAD_FOLDER, allocation_filename)
            build_output_excel_method2(allocations, allocation_path)
        else : 
            # Method 3 has its own processing flow
            allocation_filename = "allocation_method3_" + file.filename
            allocation_path = os.path.join(UPLOAD_FOLDER, allocation_filename)
            process_method3(schedule_path, allocation_path)


        return jsonify({
            "message": "File processed successfully",
            "method_used": method,
            "allocation_file": allocation_filename
        })
    
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/download/<filename>")
def download_file(filename):
    return send_from_directory(UPLOAD_FOLDER, filename, as_attachment=True)

@app.route("/")
def home():
    return "Excel Flight Schedule Processor is running!"

if __name__ == "__main__":
    app.run(debug=True)