# allocation_method3.py
import numpy as np
import pandas as pd
import scipy.stats as stats
from scipy.special import gamma
from datetime import datetime, timedelta, time
import math


# Pearson Type III parameters
PHI = 30                         # Lower bound (shift) in minutes
MAX_TIME = 200                   # Maximum time (in minutes before departure)
PSI = 0.088                      # Rate (inverse scale) parameter
K = 4.3                          # Shape parameter

# Other constants
PROCESSING_TIME_PER_PASSENGER = 96  # seconds per passenger
SLOT_DURATION_SECONDS = 15 * 60     # 900 seconds per 15-min interval
SHIFT_RANGES = {
    "00:00-08:00": (0, 8),
    "08:00-16:00": (8, 16),
    "16:00-00:00": (16, 24)
}

# =============================================================================
# Pearson Type III Functions
# =============================================================================
def pearson_type3_cdf(x, psi, K, phi):
    """
    Compute the cumulative distribution function (CDF) of the Pearson Type III distribution.

    The Pearson Type III distribution is a shifted Gamma distribution. For values x >= phi,
    the CDF is computed as the Gamma CDF for (x - phi) with shape K and scale 1/psi.
    For x < phi, the CDF is zero.

    Parameters:
    -----------
    x : array-like
        Values (e.g., minutes before departure) at which to compute the CDF.
    psi : float
        The rate (inverse scale) parameter.
    K : float
        The shape parameter.
    phi : float
        The location (shift) parameter; distribution is nonzero only for x >= phi.

    Returns:
    --------
    numpy.ndarray
        Array of CDF values corresponding to x.
    """
    x = np.asarray(x)
    cdf = np.zeros_like(x, dtype=float)
    valid = x >= phi  # Only compute the CDF for valid values.
    cdf[valid] = stats.gamma.cdf(x[valid] - phi, a=K, scale=1/psi)
    return cdf

# =============================================================================
# Bin Calculation Functions
# =============================================================================
def compute_bin_statistics(phi, max_time, psi, K, bin_size=5):
    """
    Divide the time period from phi to max_time into bins and compute the probability mass
    in each bin using the Pearson Type III distribution.

    Parameters:
    -----------
    phi : float
        Lower bound (shift) parameter.
    max_time : float
        Maximum time (in minutes before departure) to consider.
    psi : float
        The rate (inverse scale) parameter.
    K : float
        The shape parameter.
    bin_size : int, optional
        The width (in minutes) of each bin (default is 5).

    Returns:
    --------
    dict
        A dictionary with keys:
          - "edges": numpy array of bin edges (including the rightmost edge)
          - "probs": numpy array of probability masses for each bin.
    """
    # Create bin edges from phi to max_time (inclusive) in steps of bin_size.
    edges = np.arange(phi, max_time + bin_size, bin_size)
    # Compute the CDF at each edge.
    cdf_vals = pearson_type3_cdf(edges, psi, K, phi)
    # The probability mass in each bin is the difference between successive CDF values.
    probs = np.diff(cdf_vals)
    return {"edges": edges, "probs": probs}

# =============================================================================
# Time Slot Helper Functions
# =============================================================================
def get_15min_slot_label(dt):
    """
    Determine the 15-minute time slot for a given datetime.

    For example, if dt is 12:07, the function returns "12:00-12:15".

    Parameters:
    -----------
    dt : datetime.datetime
        The datetime for which to determine the 15-minute time slot.

    Returns:
    --------
    str
        A string representing the time slot, formatted as "HH:MM-HH:MM".
    """
    total_minutes = dt.hour * 60 + dt.minute
    slot_start = (total_minutes // 15) * 15
    slot_end = slot_start + 15
    return f"{slot_start//60:02d}:{slot_start%60:02d}-{slot_end//60:02d}:{slot_end%60:02d}"

def generate_all_time_slots():
    """
    Generate a list of all 15-minute time slots for a full day.

    The day is divided into 15-minute intervals starting at 00:00 until 23:45.

    Returns:
    --------
    list of str
        A list of strings where each string is a time slot in "HH:MM-HH:MM" format.
    """
    return [f"{m//60:02d}:{m%60:02d}-{(m+15)//60:02d}:{(m+15)%60:02d}" for m in range(0, 1440, 15)]

# =============================================================================
# Flight Data Processing Functions
# =============================================================================
def read_flight_data(input_file):
    """
    Read flight schedule data from an Excel file, concatenating all sheets.

    This function expects the input Excel file to contain at least these columns:
      - 'flight_date': The scheduled date of the flight.
      - 'Flt': Flight number.
      - 'slot': Scheduled time of departure (STD) in "HH:MM" format.
      - 'Sts': Total number of passengers.

    It converts and cleans the necessary columns and returns a DataFrame with:
      - 'flight_date': as datetime,
      - 'Flt': flight number,
      - 'slot': STD string,
      - 'departure_dt': full departure datetime (combined from flight_date and slot),
      - 'total_passengers': passenger count (as numeric).

    Parameters:
    -----------
    input_file : str
        The file path to the input Excel file.

    Returns:
    --------
    pandas.DataFrame
        The cleaned flight data.
    """
    # Read all sheets from the Excel file and concatenate into one DataFrame.
    sheets = pd.read_excel(input_file, sheet_name=None)
    flights = pd.concat(sheets.values(), ignore_index=True)

    # Convert 'flight_date' to datetime; drop rows with invalid dates.
    flights['flight_date'] = pd.to_datetime(flights['flight_date'], errors='coerce')
    flights = flights.dropna(subset=['flight_date'])

    # Clean the 'slot' column and combine with 'flight_date' to form the full departure datetime.
    flights['slot'] = flights['slot'].astype(str).str.strip()
    flights['departure_dt'] = pd.to_datetime(
        flights['flight_date'].dt.strftime("%Y-%m-%d") + " " + flights['slot'],
        errors='coerce'
    )
    flights = flights.dropna(subset=['departure_dt'])

    # Convert passenger counts to numeric and drop any rows with invalid data.
    flights['total_passengers'] = pd.to_numeric(flights['Sts'], errors='coerce')
    flights = flights.dropna(subset=['total_passengers'])

    return flights

def prepare_bins(phi, max_time, psi, K, bin_size=5):
    """
    Compute bin midpoints and probability masses using the Pearson Type III model.

    Parameters:
    -----------
    phi : float
        Lower bound (shift) parameter for the distribution.
    max_time : float
        Maximum time (in minutes before departure) to consider.
    psi : float
        Rate (inverse scale) parameter.
    K : float
        Shape parameter.
    bin_size : int, optional
        Width (in minutes) of each bin (default is 5).

    Returns:
    --------
    pandas.DataFrame
        A DataFrame with:
          - 'bin_mid': The midpoint (in minutes) of each bin.
          - 'bin_prob': The probability mass of each bin.
    """
    # Compute bin edges and probability masses.
    stats_dict = compute_bin_statistics(phi, max_time, psi, K, bin_size)
    edges = stats_dict["edges"]
    # Compute the midpoint of each bin.
    bin_mid = (edges[:-1] + edges[1:]) / 2
    # Create and return a DataFrame with the bin information.
    return pd.DataFrame({
        'bin_mid': bin_mid,
        'bin_prob': stats_dict["probs"]
    })

def compute_arrival_times(flights, bins_df):
    """
    For each flight and each time bin, compute the estimated arrival datetime,
    the corresponding arrival date, the 15-minute slot, and the expected passenger count.

    This is done via a cross join between the flight data and the bin information.

    Parameters:
    -----------
    flights : pandas.DataFrame
        The DataFrame containing flight data with a 'departure_dt' column and 'total_passengers'.
    bins_df : pandas.DataFrame
        The DataFrame containing bin information ('bin_mid' and 'bin_prob').

    Returns:
    --------
    pandas.DataFrame
        A DataFrame with additional columns:
          - 'arrival_dt': Estimated arrival datetime for the bin.
          - 'arrival_date': Calendar date (as string) for the arrival.
          - 'Time Slot': 15-minute time slot label for the arrival.
          - 'Passengers': Expected passengers for the bin.
    """
    # Add a temporary key for cross join.
    flights['key'] = 1
    bins_df['key'] = 1
    # Perform the cross join.
    merged = pd.merge(flights, bins_df, on='key').drop('key', axis=1)

    # Compute the estimated arrival datetime by subtracting the bin midpoint (in minutes) from departure_dt.
    merged['arrival_dt'] = merged['departure_dt'] - pd.to_timedelta(merged['bin_mid'], unit='m')
    # Extract the arrival date as a string (e.g., "2022-03-27").
    merged['arrival_date'] = merged['arrival_dt'].dt.date.astype(str)
    # Determine the 15-minute time slot for each arrival datetime.
    merged['Time Slot'] = merged['arrival_dt'].apply(get_15min_slot_label)
    # Compute the expected passenger count for each flight-bin combination.
    merged['Passengers'] = merged['total_passengers'] * merged['bin_prob']

    return merged

def aggregate_arrivals(merged_df):
    """
    Aggregate the passenger counts by arrival date and 15-minute time slot.
    Inserts a row under headers showing the departure time for each flight.
    Ensures 'Time Slot' remains the first column.
    """
    all_slots = generate_all_time_slots()
    output_dict = {}

    # Create a map of flight number to departure time
    flight_info = merged_df[['Flt', 'departure_dt']].drop_duplicates()
    flight_info['departure_time_str'] = flight_info['departure_dt'].dt.strftime('%H:%M')
    flight_times = flight_info.set_index('Flt')['departure_time_str'].to_dict()

    for arrival_date, group in merged_df.groupby('arrival_date'):
        # Pivot: Time Slot x Flight
        pivot = group.pivot_table(
            index='Time Slot',
            columns='Flt',
            values='Passengers',
            aggfunc='sum',
            fill_value=0
        )
        pivot = pivot.reindex(all_slots, fill_value=0)

        # Add 'Total' column
        pivot['Total'] = pivot.sum(axis=1)

        # Reset index (Time Slot becomes a column)
        pivot = pivot.reset_index()

        # Prepare the departure time row
        columns_order = pivot.columns.tolist()  # Ensures original column order
        time_row = {col: flight_times.get(col, '') if col != 'Time Slot' and col != 'Total' else '' for col in columns_order}

        # Insert the time row on top
        top = pd.DataFrame([time_row])
        pivot = pd.concat([top, pivot], ignore_index=True)

        # Reorder columns so 'Time Slot' is first
        cols = ['Time Slot'] + [col for col in pivot.columns if col != 'Time Slot']
        pivot = pivot[cols]

        output_dict[arrival_date] = pivot

    return output_dict



def write_output(output_dict, output_file):
    """
    Write the aggregated arrival data to an Excel file.

    Each key in output_dict (an arrival date) becomes a sheet name in the output Excel file.

    Parameters:
    -----------
    output_dict : dict
        Dictionary mapping arrival_date strings to pivoted DataFrames.
    output_file : str
        The file path where the Excel output will be saved.
    """
    with pd.ExcelWriter(output_file) as writer:
        for sheet_name, df in output_dict.items():
            df.to_excel(writer, sheet_name=sheet_name, index=False)
    print("Output saved to", output_file)

# =============================================================================
# Main Processing Function
# =============================================================================
def process_flight(input_file, output_file, phi, max_time, psi, K, bin_size=5):
    """
    Process the flight schedule data to compute expected arrival distributions and
    output the aggregated results to an Excel file.

    The process involves:
      1. Reading and cleaning the flight data from the Excel file.
      2. Computing time bins and their probability masses using the Pearson Type III model.
      3. Computing estimated arrival times for each flight and each bin.
      4. Aggregating the passenger counts by arrival date and 15-minute time slots.
      5. Writing the results to an Excel file (one sheet per arrival date).

    Parameters:
    -----------
    input_file : str
        The path to the input Excel file containing flight schedule data.
    output_file : str
        The path to the output Excel file.
    phi : float
        Lower bound (shift) parameter for the Pearson Type III distribution.
    max_time : float
        Maximum time (in minutes before departure) to consider.
    psi : float
        The rate (inverse scale) parameter.
    K : float
        The shape parameter.
    bin_size : int, optional
        The width (in minutes) of each bin (default is 5).

    Returns:
    --------
    None
    """
    # Step 1: Read and clean the flight data.
    flights = read_flight_data(input_file)

    # Step 2: Compute the bin information (midpoints and probabilities).
    bins_df = prepare_bins(phi, max_time, psi, K, bin_size)

    # Step 3: Compute the estimated arrival times and expected passengers.
    merged_df = compute_arrival_times(flights, bins_df)

    # Step 4: Aggregate the results by arrival date and time slot.
    output_dict = aggregate_arrivals(merged_df)

    # Step 5: Write the aggregated data to the output Excel file.
    write_output(output_dict, output_file)


def parse_slot_start(slot_str, base_date):
    """
    Given a 15-min slot string (e.g., "00:00-00:15"), return the starting datetime.
    """
    start_time_str = slot_str.split('-')[0].strip()
    slot_dt = datetime.combine(base_date, datetime.strptime(start_time_str, "%H:%M").time())
    return slot_dt

def desks_required(passenger_count):
    """
    Given a number of passengers arriving in one 15-min slot for a flight,
    compute the desks required using:
       desks = ceil((passenger_count * 96) / 900)
    """
    if passenger_count == 0:
        return 0
    return math.ceil((passenger_count * PROCESSING_TIME_PER_PASSENGER) / SLOT_DURATION_SECONDS)

def process_sheet(sheet_df, day_date):
    """
    Process one day's sheet.
    
    Assumptions:
    - The first column is "Time Slot" (with values like "00:00-00:15", etc.)
    - The next columns are flights. The first row contains flight codes,
      the second row (in the header area) contains departure times (not used in these calculations)
      and from the third row onward the cells contain the passenger count for that interval.
      
    This function aggregates by airline (extracted as the first two letters of the flight code)
    and computes, for each interval in the sheet, how many check-in desks are needed.
    
    It then groups these into shifts, computing for each airline the worst-case number (maximum
    over intervals in the shift) that the airline requires.
    """
    # Skip the first column ("Time Slot") and the last column ("Total"), if it's present.
    flight_codes = list(sheet_df.columns[1:-1])
    
    # Assume the first row has flight codes and second row departure times;
    # the actual data starts at row index 2.
    data_df = sheet_df.iloc[2:].copy()
    
    # Dictionary of airline allocations.
    # Structure: { airline_code: { datetime_of_interval: desks_needed } }
    airline_allocations = {}
    
    # Iterate over each interval (each row in the data)
    for index, row in data_df.iterrows():
        # Parse the row's time slot into a datetime using the day's date.
        slot_str = row.iloc[0]
        try:
            slot_dt = parse_slot_start(str(slot_str), day_date)
        except Exception as e:
            print(f"Error parsing time slot {slot_str}: {e}")
            continue
        
        # Iterate over all flights in the row.
        for col in flight_codes:
            # Airline code: first two characters of the flight code.
            airline = col.strip()[:2]
            try:
                # Convert to a float. Replace comma with dot if needed.
                cell_val = str(row[col]).replace(',', '.')
                passenger_count = float(cell_val)
            except Exception:
                passenger_count = 0
                
            # Calculate the desks required for this flight in the interval.
            flight_desks = desks_required(passenger_count)
            
            # Update allocation for this airline.
            if airline not in airline_allocations:
                airline_allocations[airline] = {}
            # Since flights in the same airline cannot share the same desk in one interval, we add them.
            airline_allocations[airline][slot_dt] = airline_allocations[airline].get(slot_dt, 0) + flight_desks
                
    # Now, for each airline and for each shift, take the maximum desks required in any interval.
    airline_shift_requirements = {}
    for airline, intervals in airline_allocations.items():
        shift_req = {shift: 0 for shift in SHIFT_RANGES}
        for slot_dt, desks in intervals.items():
            hour = slot_dt.hour
            for shift, (start_hour, end_hour) in SHIFT_RANGES.items():
                if start_hour <= hour < end_hour:
                    shift_req[shift] = max(shift_req[shift], desks)
                    break
        # Also compute a total for the day (sum of maximum requirements per shift)
        shift_req["total"] = sum(shift_req.values())
        airline_shift_requirements[airline] = shift_req

    # Finally, compute the overall total desks needed per shift across all airlines,
    # which is the sum of the worst-case values for each airline in that shift.
    total_per_shift = {shift: 0 for shift in SHIFT_RANGES}
    for shift in SHIFT_RANGES:
        for req in airline_shift_requirements.values():
            total_per_shift[shift] += req.get(shift, 0)

    return {"airlines": airline_shift_requirements, "total_per_shift": total_per_shift}

def process_excel_file(file_path):
    """
    Process the entire Excel file. Each sheet is assumed to represent one day.
    The sheet name should be convertible to a date string (e.g. "2025-04-16").
    
    Returns:
      A dictionary mapping sheet_name (day) to its computed desk allocations.
    """
    xl = pd.ExcelFile(file_path)
    results = {}
    for sheet_name in xl.sheet_names:
        df = xl.parse(sheet_name)
        try:
            day_date = datetime.strptime(sheet_name.strip(), "%Y-%m-%d").date()
        except Exception:
            print(f"Sheet name {sheet_name} is not in expected date format (YYYY-MM-DD). Using today's date.")
            day_date = datetime.today().date()
        day_results = process_sheet(df, day_date)
        results[sheet_name] = day_results
    return results

def process_flight_schedule(input_file, output_file):
    """
    Main function to process flight schedule using method 3
    """
    # First process with Pearson Type III distribution
    intermediate_file = "method3_intermediate.xlsx"
    process_flight(input_file, intermediate_file, PHI, MAX_TIME, PSI, K)
    
    # Then process the intermediate file to get desk allocations
    final_results = process_excel_file(intermediate_file)
    
    # Save final output
    with pd.ExcelWriter(output_file, engine='openpyxl') as writer:
        for sheet_name, result in final_results.items():
            shifts_order = list(SHIFT_RANGES.keys())
            airlines = sorted(result["airlines"].keys())
            
            table_rows = []
            for shift in shifts_order:
                row = {"Shift": shift}
                total_for_shift = 0
                for airline in airlines:
                    desks_for_shift = result["airlines"][airline].get(shift, 0)
                    row[airline] = desks_for_shift
                    total_for_shift += desks_for_shift
                row["total"] = total_for_shift
                table_rows.append(row)
            
            df_output = pd.DataFrame(table_rows)
            df_output.set_index("Shift", inplace=True)
            df_output.to_excel(writer, sheet_name=sheet_name)
    
    return output_file