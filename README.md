# FHWS Student Transport Dashboard

Decision-support dashboard for clinical placement transport planning at CPUT Faculty of Health and Wellness Sciences (FHWS).

## Dashboard sections

- Executive Overview and Project Findings
- Transport Analytics: 2024 bookings, 2025 planning, coordination and diagnostics
- Transport Optimisation: selected 2026 MITS groups, scenario comparison, passenger service, fleet workload and driving-only sensitivity
- Routes and Schedules: route maps, schedules, clinical stops and fleet occupancy
- Data Quality and Explorer: completeness, demand reconciliation and dataset exploration
- About the Project: methodology, assumptions and limitations

## Run locally

```bash
pip install -r requirements.txt
streamlit run app.py
```

Keep both analytical workbooks beside app.py:

- FHWS_Student_Transport_Dashboard_Data.xlsx
- FHWS_2026_Optimisation_Results.xlsx

## Interpretation

2024 recorded booking costs are not verified payments; corrected booking units are not confirmed trips. 2025 listed student entries are not unique students or observed attendance. Reporting periods and measures differ between years.

The 2026 service-aware model covers 33 selected MITS groups only. The baseline is a modelled separate-trip scenario, not observed operations. Reductions in allocations, distance and driving time are modelled, not realised savings. Fleet size applies to the selected fixed schedule. The sensitivity analysis covers drop-off driving delay only, not the full service-aware model. Geocodes, vehicle availability and service assumptions require FHWS confirmation.

Online street tiles and OSRM road geometry are optional and require permission to use external map services. The offline schematic shows stop order, not road geometry.

## Public demonstration and data governance

Publish only datasets approved by FHWS and reviewed for confidentiality. Do not publish identifiable student information or restricted operational records. Public repository files and downloadable dashboard datasets are accessible to visitors; hiding a dashboard control does not protect a public workbook. Publication approval must be confirmed separately.

## Technology

Python, pandas, openpyxl, Plotly and Streamlit.
