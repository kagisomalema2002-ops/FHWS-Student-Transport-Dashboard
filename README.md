# FHWS Student Transport Dashboard

## Project Overview

Interactive dashboard for analysing CPUT Faculty of
Health and Wellness Sciences student transport data.

The dashboard covers:
- 2024 transport booking analysis
- 2025 weekly transport planning
- Routes and schedules
- Potential coordination opportunities
- Project findings
- Interactive data exploration

## Installation

Install the required Python libraries:

    pip install -r requirements.txt

## Running the Dashboard

Open a terminal in the project folder and run:

    streamlit run app.py

The dashboard will open in your web browser.

## Data

The application reads:

FHWS_Student_Transport_Dashboard_Data.xlsx

Keep this Excel file in the same folder as app.py.

## Important Data Limitations

2024 booking records are not verified completed trips.
Recorded booking costs are not confirmed payments.
Corrected booking units are estimates requiring verification.

2025 weekly student totals represent summed listed
entries, not unique students or confirmed attendance.

Potential coordination opportunities are not confirmed
operational changes or financial savings.

2024 and 2025 records are not directly comparable.

## Data Privacy

The workbook may contain operational or student-related
information. Do not publish it on a public repository
or deploy the dashboard publicly without permission
and an appropriate data privacy review.


## 2026 extension
Keep both Excel workbooks beside app.py. The eighth page covers selected MITS groups only. Run `streamlit run app.py`. Keep the repository private pending FHWS approval.
