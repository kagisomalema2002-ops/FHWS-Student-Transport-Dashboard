
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import json

DEPT_COLOURS = {"DEMS": "#1764A0", "MITS": "#68AFD6", "Nursing": "#17364E"}
px.defaults.color_discrete_sequence = ["#1764A0", "#68AFD6", "#17364E", "#16835B", "#64748B", "#D97706"]
px.defaults.color_discrete_map = DEPT_COLOURS
px.defaults.template = "plotly_white"
px.defaults.height = 330

st.set_page_config(
    page_title="CPUT FHWS Student Transport Dashboard",
    page_icon=":material/blank:",
    layout="wide"
)

@st.cache_data
def load_data():
    datasets = pd.read_excel(
        "FHWS_Student_Transport_Dashboard_Data.xlsx",
        sheet_name=None
    )

    for df in datasets.values():
        for column in df.columns:
            if column == "Date":
                df[column] = df[column].astype("string")

    return datasets

data = load_data()


@st.cache_data
def load_optimisation():
    return pd.read_excel("FHWS_2026_Optimisation_Results.xlsx", sheet_name=None)

opt = load_optimisation()
k = opt["Performance Indicators"].set_index("Indicator")["Value"]

# Geocoded model nodes from the original project location output.
NODE_COORDS = [(-33.931838,18.6421452),(-33.9136613,18.6143021),(-34.0502418,18.6753814),(-33.9542466,18.4879348),(-33.9497748,18.4743603),(-33.9411697,18.4626165),(-33.9051098,18.4163086),(-33.9493346,18.5818222)]
NODE_NAMES = list(opt["Distance Matrix km"].columns[1:])

@st.cache_data(ttl=86400, show_spinner=False)
def road_geometry(nodes):
    # Only public institutional coordinates are sent, never passenger or schedule records.
    from urllib.request import urlopen
    coords = ";".join(f"{NODE_COORDS[i][1]},{NODE_COORDS[i][0]}" for i in nodes)
    url = f"https://router.project-osrm.org/route/v1/driving/{coords}?overview=full&geometries=geojson&steps=false"
    try:
        with urlopen(url, timeout=8) as response:
            result = json.load(response)
        if result.get("code") == "Ok":
            return result["routes"][0]["geometry"]["coordinates"]
    except Exception:
        pass
    return None


def route_map():
    st.subheader("2026 modelled route map")
    st.caption("Geocoded locations require FHWS confirmation. Road geometry is illustrative, not a GPS record of actual trips.")
    routes = opt["Vehicle Schedule"]
    c1, c2 = st.columns(2)
    vehicle = c1.selectbox("Assigned vehicle", sorted(routes.Assigned_Vehicle.unique()), key="map_vehicle")
    routes = routes[routes.Assigned_Vehicle == vehicle]
    route = c2.selectbox("Route allocation", routes.Route_ID.tolist(), key="map_route")
    r = routes.loc[routes.Route_ID == route].iloc[0]
    nodes = tuple(json.loads(r.Route_Nodes))
    c1, c2, c3 = st.columns(3)
    c1.metric("Modelled road distance", f"{r.Distance_km:.2f} km")
    c2.metric("Estimated driving time", f"{r.Driving_Time_min:.1f} min")
    c3.metric("Passenger movements", int(r.Passenger_Demand))
    external = st.checkbox("Enable online street map and road routing", value=False, key="map_online", help="Uses external map tiles and sends public campus and hospital coordinates to OSRM. Enable only if FHWS permits external map services.")
    geometry = road_geometry(nodes) if external else None
    line = geometry or [[NODE_COORDS[i][1], NODE_COORDS[i][0]] for i in nodes]
    short = ["CPUT Bellville Campus", "Tygerberg Hospital", "Khayelitsha District Hospital", "Red Cross Children's Hospital", "Mowbray Maternity Hospital", "Groote Schuur Hospital", "New Somerset Hospital", "Bishop Lavis CHC"]
    fig = go.Figure()
    fig.add_trace(go.Scattermapbox(lat=[p[1] for p in line], lon=[p[0] for p in line], mode="lines", line=dict(width=5,color="#16835b"), name="Road geometry" if geometry else "Schematic connection", hoverinfo="skip"))
    for i in range(len(NODE_COORDS)):
        selected = i in nodes
        positions = [str(j) for j,n in enumerate(nodes) if n == i]
        label = (" / ".join(positions) + " · " if selected else "") + short[i]
        fig.add_trace(go.Scattermapbox(lat=[NODE_COORDS[i][0]], lon=[NODE_COORDS[i][1]], text=[label], hovertext=[NODE_NAMES[i]], hoverinfo="text", mode="markers+text", textposition="top right" if i % 2 else "bottom left", textfont=dict(size=12,color="#17364e"), marker=dict(size=16 if selected else 9,color="#1764a0" if i==0 else "#16835b" if selected else "#64748b"), showlegend=False))
    fig.update_layout(mapbox=dict(style="open-street-map" if external else "white-bg",center=dict(lat=sum(NODE_COORDS[i][0] for i in set(nodes))/len(set(nodes)),lon=sum(NODE_COORDS[i][1] for i in set(nodes))/len(set(nodes))),zoom=10),height=600,margin=dict(l=0,r=0,t=0,b=0),showlegend=False)
    st.plotly_chart(fig,width="stretch")
    if not geometry:
        st.caption("Straight lines indicate stop order only. " + ("Road routing is currently unavailable." if external else "Online street mapping is disabled."))
    else:
        st.caption("Map © OpenStreetMap contributors; road geometry from OSRM. Original model distances and times remain unchanged.")
    st.caption("Enable the online map above for street context if external map services are authorised. Hospital markers are geocoded estimates.")
    st.write(f"{r.Operation} · Stop sequence")
    st.dataframe(pd.DataFrame({"Stop": range(len(nodes)), "Location": [NODE_NAMES[i] for i in nodes]}), hide_index=True, width="stretch")

def impact_table():
    t=opt["Performance Comparison"].copy()
    t.columns=["Measure","Baseline","Final model","Reduction","Reduction (%)"]
    st.dataframe(t.style.format({c:"{:,.2f}" for c in t.columns[1:]}),hide_index=True,width="stretch")


def diagnostic_analytics():
    st.header("Transport diagnostics")
    b = data["2024 Bookings"].copy()
    departments = st.multiselect("Departments", sorted(b.Department_Clean.dropna().unique()), default=sorted(b.Department_Clean.dropna().unique()), key="diagnostic_depts")
    b = b[b.Department_Clean.isin(departments)]
    g = b.groupby("Department_Clean").agg(Bookings=("Total costs","size"), Recorded_cost=("Total costs","sum"), Corrected_units=("Units_Clean","sum")).reset_index()
    g["Cost per booking"] = g.Recorded_cost / g.Bookings
    g["Cost per corrected unit"] = g.Recorded_cost / g.Corrected_units.replace(0,float("nan"))
    st.dataframe(g,hide_index=True,width="stretch")
    if not b.empty:
        st.plotly_chart(px.box(b,x="Department_Clean",y="Total costs",color="Department_Clean",points="all",labels={"Department_Clean":"Department","Total costs":"Recorded booking cost (R)"},title="Distribution of recorded booking costs"),width="stretch")
    st.caption("Cost differences do not establish inefficiency: vehicle sizes, routes and service requirements differ.")
    w=data["2025 Weekly Planning"].copy()
    w=w[w.Department.isin(departments)]
    if not w.empty:
        st.plotly_chart(px.scatter(w,x="Bus_Capacity",y="Students_Clean",color="Department",hover_data=["Week","Route"],title="Listed student demand versus vehicle capacity",labels={"Bus_Capacity":"Listed capacity","Students_Clean":"Listed student entries"}),width="stretch")
        st.plotly_chart(px.box(w,x="Department",y="Capacity_Utilisation_Pct",color="Department",points="all",title="Planned capacity utilisation (%)"),width="stretch")
    st.caption("2025 planning records are not observed passenger loads.")


def quality_analytics():
    st.header("Data quality and reconciliation")
    b=data["2024 Bookings"]; u=data["2024 Unresolved Bookings"]
    a,c,d=st.columns(3)
    a.metric("Unresolved bookings",len(u)); c.metric("Unresolved booking share",f"{len(u)/len(b):.2%}"); d.metric("Units with unresolved dates",f"{u.Units_Clean.sum()/b.Units_Clean.sum():.2%}")
    collection={**data,**opt}
    name=st.selectbox("Inspect dataset completeness",list(collection),key="quality_sheet")
    frame=collection[name]
    q=pd.DataFrame({"Field":frame.columns.astype(str),"Missing":frame.isna().sum().values,"Missing (%)":frame.isna().mean().values*100})
    if q.Missing.gt(0).any():
        st.plotly_chart(px.bar(q[q.Missing>0].sort_values("Missing (%)"),x="Missing (%)",y="Field",orientation="h",title="Missing values by field"),width="stretch")
    else:
        st.info("No null values detected in this dataset. This does not establish data accuracy.")
    st.dataframe(q,hide_index=True,width="stretch")
    st.caption("Missing fields may be structurally inapplicable, not necessarily errors.")
    v=opt["Demand Validation"].copy(); v["Difference"]=v.Scheduled_Demand-v.Expected_Demand
    a,c,d=st.columns(3); a.metric("Expected movements",int(v.Expected_Demand.sum())); c.metric("Scheduled movements",int(v.Scheduled_Demand.sum())); d.metric("Mismatched destination records",int((v.Difference!=0).sum()))
    st.dataframe(v,hide_index=True,width="stretch")


def occupancy_analytics(schedule=None):
    st.subheader("Fleet occupancy by hour")
    f=opt["Vehicle Schedule"].copy() if schedule is None else schedule.copy()
    if f.empty:
        st.info("No allocations match the selected filters.")
        return
    start=pd.to_datetime(f.Departure_DateTime); end=pd.to_datetime(f.Available_DateTime)
    days=pd.date_range(start.min().normalize(),end.max().normalize(),freq="D")
    day=pd.Timestamp(st.selectbox("Occupancy date",[d.date() for d in days],key="occupancy_day"))
    vehicles=sorted(f.Assigned_Vehicle.unique()); values=[]
    for vehicle in vehicles:
        mask=f.Assigned_Vehicle.eq(vehicle); row=[]
        for h in range(24):
            lo=day+pd.Timedelta(hours=h); hi=lo+pd.Timedelta(hours=1)
            intervals=sorted((max(a,lo),min(b,hi)) for a,b in zip(start[mask],end[mask]) if a<hi and b>lo)
            merged=[]
            for a,b in intervals:
                if merged and a<=merged[-1][1]: merged[-1]=(merged[-1][0],max(b,merged[-1][1]))
                else: merged.append((a,b))
            row.append(sum((b-a).total_seconds()/60 for a,b in merged))
        values.append(row)
    fig=go.Figure(go.Heatmap(z=values,x=[f"{h:02d}:00" for h in range(24)],y=vehicles,zmin=0,zmax=60,colorscale="Blues",colorbar=dict(title="Occupied min"),hovertemplate="%{y} · %{x}<br>%{z:.1f} occupied minutes<extra></extra>"))
    fig.update_layout(height=280,margin=dict(l=10,r=10,t=10,b=10)); st.plotly_chart(fig,width="stretch")
    st.caption("Minutes occupied per hour for displayed allocations, including turnaround and overnight carryover. Zero indicates no displayed modelled allocation, not confirmed real-world availability.")


def sensitivity_analytics():
    from itertools import permutations
    st.subheader("Additional driving-time sensitivity")
    v=opt["Demand Validation"]; v=v[v.Operation.eq("Drop-off")]
    d=opt["Distance Matrix km"].iloc[:,1:].to_numpy(float); t=opt["Travel Time Matrix min"].iloc[:,1:].to_numpy(float)
    results=[]
    for limit in [0,5,10,15,20,30,40]:
        km=0; allocations=0
        for _,g in v.groupby("Group_ID"):
            nodes=list(g.Node_ID.astype(int)); demand=g.Expected_Demand.sum()
            candidates=[(sum(d[0,n]+d[n,0] for n in nodes),len(nodes))]
            if demand<=7:
                for order in permutations(nodes):
                    elapsed=0; previous=0; feasible=True
                    for n in order:
                        elapsed+=t[previous,n]; previous=n
                        if elapsed-t[0,n]>limit+1e-8: feasible=False
                    if feasible:
                        path=(0,)+order+(0,); candidates.append((sum(d[a,b] for a,b in zip(path,path[1:])),1))
            cost,count=min(candidates); km+=cost; allocations+=count
        results.append((limit,km,allocations))
    r=pd.DataFrame(results,columns=["Delay limit (min)","Distance (km)","Allocations"])
    r["Distance reduction (%)"]=100*(1-r["Distance (km)"]/r.iloc[0]["Distance (km)"])
    choice=st.select_slider("Permitted additional driving time (minutes)",options=r["Delay limit (min)"].tolist(),value=15)
    selected=r[r["Delay limit (min)"].eq(choice)].iloc[0]
    a,b,c=st.columns(3); a.metric("Distance",f"{selected['Distance (km)']:,.2f} km"); b.metric("Allocations",int(selected.Allocations)); c.metric("Distance reduction",f"{selected['Distance reduction (%)']:.2f}%")
    st.plotly_chart(px.line(r,x="Delay limit (min)",y="Distance (km)",markers=True),width="stretch")
    st.dataframe(r,hide_index=True,width="stretch")
    st.caption("Recomputed from exported road matrices and drop-off demand. Seven seats; driving-only delay constraint; excludes stop service, collection waiting and fleet scheduling. Not the final service-aware model.")


# DASHBOARD DESIGN

st.markdown("""
<style>
    .block-container {
        padding-top: 1.5rem;
        padding-bottom: 2rem;
        max-width: 1500px;
    }

    h1 {
        color: #174A67;
        font-weight: 750;
        padding-bottom: 0.5rem;
    }

    h2, h3 {
        color: #245B75;
    }

    [data-testid="stSidebar"] {
        background-color: #EDF3F7;
    }

    [data-testid="stMetric"] {
        background-color: #F3F7FA;
        border: 1px solid #DCE6ED;
        border-radius: 12px;
        padding: 15px;
    }

    [data-testid="stMetricLabel"] {
        font-weight: 600;
    }

    [data-testid="stMetricValue"] {
        color: #174A67;
    }

    [data-testid="stDataFrame"] {
        border-radius: 10px;
        overflow: hidden;
    }

    div.stButton > button,
    div.stDownloadButton > button {
        border-radius: 8px;
        font-weight: 600;
    }

    @media (max-width: 768px) {
        .block-container {
            padding-left: 1rem;
            padding-right: 1rem;
        }
    }
</style>
""", unsafe_allow_html=True)


st.title("CPUT FHWS Student Transport Dashboard")
st.caption("Faculty of Health and Wellness Sciences | 2024–2026")

st.sidebar.header("Navigation")
section = st.sidebar.radio("Section", ["Executive Overview", "Transport Analytics", "Transport Optimisation", "Routes and Schedules", "Data Quality and Explorer", "About the Project"], label_visibility="collapsed")
page = section
if section == "Transport Analytics":
    page = st.radio("Historical analysis", ["2024 Booking Analysis", "2025 Transport Planning", "Coordination Opportunities", "Transport diagnostics"], horizontal=True)
elif section == "Executive Overview":
    page = st.radio("Overview", ["Executive Overview", "Project Findings"], horizontal=True, label_visibility="collapsed")
elif section == "Transport Optimisation":
    page = "2026 Transport Optimisation"
elif section == "About the Project":
    page = "Methodology and Limitations"

st.sidebar.divider()
st.sidebar.info(
    "2024 contains recorded bookings and inferred schedule entries. "
    "2025 contains weekly planning records and DEMS location-shift records. "
    "These are not directly comparable measures of actual transport activity."
)

if page == "Executive Overview":
    st.header("Executive Overview")
    st.info("Internal planning dashboard. Reporting periods and measures differ by year; figures are not directly comparable actual transport activity.")
    st.subheader("2024 | Historical bookings")
    a,b,c,d=st.columns(4)
    a.metric("Recorded booking costs",f"R {data['2024 Bookings']['Total costs'].sum():,.0f}")
    b.metric("Booking records",len(data['2024 Bookings']))
    c.metric("Coordination cases",len(data['2024 Coordination']))
    d.metric("Unresolved bookings",len(data['2024 Unresolved Bookings']))
    st.subheader("2025 | Weekly planning")
    a,b,c,d=st.columns(4)
    a.metric("Weekly planning records",len(data['2025 Weekly Planning']))
    b.metric("Listed student entries",int(data['2025 Weekly Planning'].Students_Clean.sum()))
    c.metric("MITS coordination cases",len(data['2025 MITS Coordination']))
    d.metric("DEMS coordination groups",len(data['2025 DEMS Coordination']))
    st.subheader("2026 | Service-aware optimisation")
    a,b,c,d=st.columns(4)
    a.metric("Distance reduction",f"{k['Distance Reduction (%)']:.2f}%")
    b.metric("Driving time reduction",f"{k['Driving Time Reduction (%)']:.2f}%")
    c.metric("Allocation reduction",f"{k['Allocation Reduction (%)']:.2f}%")
    d.metric("Demand coverage",f"{k['Passenger Demand Coverage (%)']:.0f}%")
    impact_table()
    st.caption("2026: 33 selected MITS groups only. Modelled reductions, not realised financial savings.")

elif page == "2024 Booking Analysis":
    st.header("2024 Booking Analysis")

    bookings = data["2024 Bookings"].copy()

    st.info(
        "Financial values represent recorded booking costs, not verified payments. "
        "Corrected booking units and inferred department labels require verification."
    )

    departments = sorted(bookings["Department_Clean"].dropna().unique())

    selected_departments = st.multiselect(
        "Select Department",
        departments,
        default=departments
    )

    filtered = bookings[
        bookings["Department_Clean"].isin(selected_departments)
    ].copy()

    col1, col2, col3 = st.columns(3)

    col1.metric("Booking Records", f"{len(filtered):,}")

    col2.metric(
        "Recorded Booking Costs",
        f"R {filtered['Total costs'].sum():,.2f}"
    )

    col3.metric(
        "Corrected Booking Units",
        f"{filtered['Units_Clean'].sum():,.0f}"
    )

    st.divider()

    department_summary = (
        filtered.groupby("Department_Clean", as_index=False)
        .agg(
            Booking_Records=("Department_Clean", "size"),
            Recorded_Cost=("Total costs", "sum"),
            Corrected_Units=("Units_Clean", "sum")
        )
    )

    left, right = st.columns(2)
    total = department_summary.Recorded_Cost.sum()
    department_summary["Cost_Share_Pct"] = 100 * department_summary.Recorded_Cost / total if total else 0
    department_summary["Average_Cost_Per_Booking"] = department_summary.Recorded_Cost / department_summary.Booking_Records
    department_summary["Cost_Per_Corrected_Unit"] = department_summary.Recorded_Cost / department_summary.Corrected_Units.where(department_summary.Corrected_Units > 0)
    unresolved = data["2024 Unresolved Bookings"].groupby("Department_Clean").size()
    department_summary["Unresolved_Bookings"] = department_summary.Department_Clean.map(unresolved).fillna(0).astype(int)
    if department_summary.empty:
        st.info("Select at least one department to display results.")
    else:
        with left:
            st.subheader("Share of recorded booking costs")
            fig = px.pie(department_summary, names="Department_Clean", values="Recorded_Cost", hole=.62, color="Department_Clean")
            fig.update_traces(textinfo="percent", hovertemplate="%{label}<br>R %{value:,.2f}<br>%{percent}<extra></extra>")
            fig.add_annotation(text=f"R {total:,.0f}", x=.5, y=.5, showarrow=False, font_size=17)
            fig.update_layout(height=310, margin=dict(l=10,r=10,t=10,b=10), legend=dict(orientation="h", y=-.05))
            st.plotly_chart(fig, width="stretch")
        with right:
            st.subheader("Booking activity by department")
            fig = px.bar(department_summary.sort_values("Booking_Records"), x="Booking_Records", y="Department_Clean", color="Department_Clean", orientation="h", text="Booking_Records", labels={"Booking_Records":"Booking records", "Department_Clean":"Department"})
            fig.update_traces(textposition="outside", cliponaxis=False)
            fig.update_layout(showlegend=False, height=310, margin=dict(l=10,r=25,t=10,b=10), yaxis_title=None)
            fig.update_xaxes(range=[0,department_summary.Booking_Records.max()*1.2])
            st.plotly_chart(fig, width="stretch")
    st.subheader("Departmental cost and activity comparison")
    summary = department_summary.rename(columns={"Department_Clean":"Department", "Booking_Records":"Bookings", "Recorded_Cost":"Recorded cost (R)", "Corrected_Units":"Corrected units", "Cost_Share_Pct":"Cost share (%)", "Average_Cost_Per_Booking":"Cost per booking (R)", "Cost_Per_Corrected_Unit":"Cost per corrected unit (R)", "Unresolved_Bookings":"Unresolved bookings"})
    st.dataframe(summary.style.format({"Recorded cost (R)":"{:,.2f}","Cost share (%)":"{:.1f}","Cost per booking (R)":"{:,.2f}","Cost per corrected unit (R)":"{:,.2f}"}, na_rep="—"), width="stretch", hide_index=True)
    st.caption("Cost ratios describe recorded booking costs, not efficiency or actual expenditure. Routes, vehicle capacities and booking requirements differ.")

    st.subheader("Search Booking Records")

    search_text = st.text_input(
        "Search by route, department or booking reference"
    )

    if search_text:
        search_columns = [
            "route", "Department_Clean", "TSQT number"
        ]

        search_mask = (
            filtered[search_columns]
            .astype(str)
            .apply(
                lambda col: col.str.contains(
                    search_text,
                    case=False,
                    regex=False,
                    na=False
                )
            )
            .any(axis=1)
        )

        filtered = filtered[search_mask]

    st.dataframe(
        filtered,
        width="stretch",
        hide_index=True
    )

    st.download_button(
        "Download Filtered Bookings",
        filtered.to_csv(index=False).encode("utf-8-sig"),
        file_name="FHWS_2024_Filtered_Bookings.csv",
        mime="text/csv"
    )

elif page == "2025 Transport Planning":
    st.header("2025 Transport Planning")

    planning = data["2025 Weekly Planning"].copy()

    st.info(
        "Figures represent weekly planning entries, not unique students, "
        "actual passenger counts or confirmed completed trips."
    )

    departments = sorted(planning["Department"].dropna().unique())
    weeks = sorted(planning["Week_Number"].dropna().unique())

    col1, col2 = st.columns(2)

    with col1:
        selected_departments = st.multiselect(
            "Select Department",
            departments,
            default=departments,
            key="planning_department"
        )

    with col2:
        selected_weeks = st.multiselect(
            "Select Week",
            weeks,
            default=weeks,
            key="planning_week"
        )

    filtered = planning[
        planning["Department"].isin(selected_departments)
        & planning["Week_Number"].isin(selected_weeks)
    ].copy()

    listed_students = filtered["Students_Clean"].sum()
    listed_seats = filtered["Bus_Capacity"].sum()
    available_seats = filtered["Available_Seats"].sum()

    c1, c2, c3, c4 = st.columns(4)

    c1.metric("Planning Records", len(filtered))
    c2.metric("Listed Student Entries", f"{listed_students:,.0f}")
    c3.metric("Summed Listed Seats", f"{listed_seats:,.0f}")
    c4.metric("Unallocated Seat Entries", f"{available_seats:,.0f}")

    st.caption(
        "Seat totals are summed across planning records. "
        "They do not represent distinct vehicles or verified daily availability."
    )

    department_summary = (
        filtered.groupby("Department", as_index=False)
        .agg(
            Planning_Records=("Department", "size"),
            Listed_Students=("Students_Clean", "sum"),
            Listed_Seats=("Bus_Capacity", "sum"),
            Unallocated_Seats=("Available_Seats", "sum")
        )
    )

    if not department_summary.empty:
        department_summary["Utilisation_Pct"] = (
            100 * department_summary["Listed_Students"]
            / department_summary["Listed_Seats"]
        ).round(2)

        left, right = st.columns(2)

        with left:
            st.subheader("Listed Student Entries by Department")

            fig_students = px.bar(
                department_summary,
                x="Department",
                y="Listed_Students",
                color="Department",
                labels={"Listed_Students": "Listed Student Entries"}
            )

            fig_students.update_layout(showlegend=False)
            st.plotly_chart(fig_students, width="stretch")

        with right:
            st.subheader("Listed Capacity Utilisation")

            fig_utilisation = px.bar(
                department_summary,
                x="Department",
                y="Utilisation_Pct",
                color="Department",
                labels={"Utilisation_Pct": "Listed Utilisation (%)"}
            )

            fig_utilisation.update_layout(showlegend=False)
            st.plotly_chart(fig_utilisation, width="stretch")

        st.subheader("Department Planning Summary")
        st.dataframe(
            department_summary,
            width="stretch",
            hide_index=True
        )

        st.subheader("Weekly Student Demand")

        weekly_summary = (
            filtered.groupby(
                ["Week_Number", "Department"],
                as_index=False
            )
            .agg(Listed_Students=("Students_Clean", "sum"))
        )

        weekly_summary = weekly_summary.sort_values("Week_Number")
        weekly_summary["Week_Label"] = (
            "Week " + weekly_summary["Week_Number"].astype(str)
        )

        fig_weekly = px.line(
            weekly_summary,
            x="Week_Label",
            y="Listed_Students",
            color="Department",
            markers=True,
            labels={
                "Week_Label": "Planning Week",
                "Listed_Students": "Listed Student Entries"
            }
        )

        st.plotly_chart(fig_weekly, width="stretch")

    st.subheader("Weekly Planning Records")

    st.dataframe(
        filtered,
        width="stretch",
        hide_index=True
    )

    st.download_button(
        "Download Filtered Planning Records",
        filtered.to_csv(index=False).encode("utf-8-sig"),
        file_name="FHWS_2025_Filtered_Planning.csv",
        mime="text/csv"
    )

    st.caption(
        "DEMS records use a different reporting structure and will "
        "be presented separately in the coordination and route analysis."
    )

elif page == "Routes and Schedules":
    st.header("Routes and Schedules")

    selected_year = st.radio(
        "Select Reporting Year",
        ["2024", "2025", "2026"],
        horizontal=True
    )

    if selected_year == "2024":

        st.info(
            "The 2024 schedule contains inferred date-level entries "
            "derived from booking records. These are not confirmed trips."
        )

        routes = data["2024 Proposed Schedule"].copy()

        departments = sorted(
            routes["Department_Clean"].dropna().unique()
        )

        selected_departments = st.multiselect(
            "Select Department",
            departments,
            default=departments,
            key="routes_2024_department"
        )

        search_route = st.text_input(
            "Search Destination or Route",
            key="routes_2024_search"
        )

        filtered = routes[
            routes["Department_Clean"].isin(selected_departments)
        ].copy()

        if search_route:
            filtered = filtered[
                filtered["route"].astype(str).str.contains(
                    search_route,
                    case=False,
                    regex=False,
                    na=False
                )
            ]

        c1, c2 = st.columns(2)

        c1.metric("Proposed Schedule Entries", len(filtered))
        c2.metric(
            "Departments Represented",
            filtered["Department_Clean"].nunique()
        )

        st.subheader("Most Frequently Listed Routes")

        route_summary = (
            filtered.groupby("route", dropna=False)
            .size()
            .reset_index(name="Proposed_Entries")
            .sort_values("Proposed_Entries", ascending=False)
            .head(15)
        )

        if not route_summary.empty:

            fig_routes = px.bar(
                route_summary,
                x="Proposed_Entries",
                y="route",
                orientation="h",
                labels={
                    "Proposed_Entries": "Proposed Date-Level Entries",
                    "route": "Route"
                }
            )

            fig_routes.update_layout(
                yaxis={"categoryorder": "total ascending"}
            )

            st.plotly_chart(fig_routes, width="stretch")

        st.subheader("2024 Proposed Schedule Records")

        st.dataframe(
            filtered,
            width="stretch",
            hide_index=True
        )

    elif selected_year == "2025":

        st.info(
            "The 2025 data represents weekly planning records. "
            "Trip frequencies are planned values, not confirmed completed trips."
        )

        routes = data["2025 Weekly Planning"].copy()

        departments = sorted(routes["Department"].dropna().unique())
        weeks = sorted(routes["Week_Number"].dropna().unique())

        c1, c2 = st.columns(2)

        with c1:
            selected_departments = st.multiselect(
                "Select Department",
                departments,
                default=departments,
                key="routes_2025_department"
            )

        with c2:
            selected_weeks = st.multiselect(
                "Select Week",
                weeks,
                default=weeks,
                key="routes_2025_week"
            )

        search_route = st.text_input(
            "Search Destination or Route",
            key="routes_2025_search"
        )

        filtered = routes[
            routes["Department"].isin(selected_departments)
            & routes["Week_Number"].isin(selected_weeks)
        ].copy()

        if search_route:
            filtered = filtered[
                filtered["Route"].astype(str).str.contains(
                    search_route,
                    case=False,
                    regex=False,
                    na=False
                )
            ]

        c1, c2, c3 = st.columns(3)

        c1.metric("Planning Records", len(filtered))
        c2.metric(
            "Listed Student Entries",
            f"{filtered['Students_Clean'].sum():,.0f}"
        )
        c3.metric(
            "Summed Weekly Trip Frequencies",
            f"{filtered['Trips_Clean'].sum():,.0f}"
        )

        st.subheader("Routes by Listed Student Entries")

        route_summary = (
            filtered.groupby(
                ["Department", "Route"],
                as_index=False
            )
            .agg(
                Listed_Students=("Students_Clean", "sum"),
                Weekly_Trip_Frequencies=("Trips_Clean", "sum")
            )
            .sort_values("Listed_Students", ascending=False)
        )

        if not route_summary.empty:

            fig_routes = px.bar(
                route_summary,
                x="Listed_Students",
                y="Route",
                color="Department",
                orientation="h",
                labels={
                    "Listed_Students": "Listed Student Entries"
                }
            )

            fig_routes.update_layout(
                yaxis={"categoryorder": "total ascending"}
            )

            st.plotly_chart(fig_routes, width="stretch")

        st.subheader("2025 Weekly Route Schedules")

        schedule_columns = [
            "Department",
            "Week",
            "Cluster/Trip",
            "Route",
            "Students_Clean",
            "Trips_Clean",
            "Bus_Capacity",
            "Pick-up Time",
            "Return Time"
        ]

        st.dataframe(
            filtered[schedule_columns],
            width="stretch",
            hide_index=True
        )

    else:
        route_tabs = st.tabs(["Route map", "Vehicle schedule", "Clinical stops"])
        with route_tabs[0]:
            route_map()
        with route_tabs[1]:
            schedule = opt["Vehicle Schedule"].copy()
            vehicles = st.multiselect("Vehicle", sorted(schedule.Assigned_Vehicle.unique()), default=sorted(schedule.Assigned_Vehicle.unique()))
            operations = st.multiselect("Operation", sorted(schedule.Operation.unique()), default=sorted(schedule.Operation.unique()))
            schedule = schedule[schedule.Assigned_Vehicle.isin(vehicles) & schedule.Operation.isin(operations)]
            dates = pd.to_datetime(schedule.Departure_DateTime).dt.date
            available_dates = sorted(dates.dropna().unique())
            selected_dates = st.multiselect("Departure date (optional)", available_dates)
            if selected_dates:
                schedule = schedule[dates.isin(selected_dates)]
            a,b,c = st.columns(3)
            a.metric("Displayed allocations", len(schedule))
            b.metric("Passenger movements", int(schedule.Passenger_Demand.sum()))
            c.metric("Distance", f"{schedule.Distance_km.sum():,.2f} km")
            occupancy_analytics(schedule)
            st.subheader("Vehicle occupancy timeline")
            if not schedule.empty:
                timeline = schedule.copy()
                for col in ["Departure_DateTime","Return_DateTime","Available_DateTime"]:
                    timeline[col] = pd.to_datetime(timeline[col])
                day = st.selectbox("Timeline departure date",sorted(timeline.Departure_DateTime.dt.date.unique()),key="timeline_day")
                timeline = timeline[timeline.Departure_DateTime.dt.date == day]
                fig = px.timeline(timeline,x_start="Departure_DateTime",x_end="Available_DateTime",y="Assigned_Vehicle",color="Operation",hover_data=["Route_ID","Return_DateTime","Passenger_Demand"],labels={"Assigned_Vehicle":"Vehicle"})
                fig.update_yaxes(autorange="reversed")
                st.plotly_chart(fig,width="stretch")
                st.caption("Occupancy includes driving, stop service and turnaround. Overnight allocations may extend into the next day. This view selects departures, not all overlapping operations.")
            else:
                st.info("No allocations match the selected filters.")
            st.dataframe(schedule,hide_index=True)
            st.download_button("Download filtered vehicle schedule",schedule.to_csv(index=False),"vehicle_schedule.csv","text/csv")
        with route_tabs[2]:
            stops = opt["Clinical Stop Schedule"]
            sites = st.multiselect("Clinical site", sorted(stops.Clinical_Site.unique()),default=sorted(stops.Clinical_Site.unique()))
            stops = stops[stops.Clinical_Site.isin(sites)]
            st.dataframe(stops,hide_index=True)
            st.download_button("Download filtered clinical stops",stops.to_csv(index=False),"clinical_stops.csv","text/csv")


    if selected_year != "2026":
        st.download_button(
            "Download Filtered Route Records",
            filtered.to_csv(index=False).encode("utf-8-sig"),
            file_name=f"FHWS_{selected_year}_Routes.csv",
            mime="text/csv"
        )

elif page == "Coordination Opportunities":
    st.header("Coordination Opportunities")

    st.warning(
        "All coordination cases are preliminary. Shared transport feasibility, "
        "route compatibility, timing, contracts and financial savings "
        "have not been verified."
    )

    selected_category = st.selectbox(
        "Select Coordination Dataset",
        [
            "2024 Booking Overlaps",
            "2025 MITS Coordination",
            "2025 DEMS Coordination"
        ]
    )

    coordination_sources = {
        "2024 Booking Overlaps": "2024 Coordination",
        "2025 MITS Coordination": "2025 MITS Coordination",
        "2025 DEMS Coordination": "2025 DEMS Coordination"
    }

    selected_data = data[
        coordination_sources[selected_category]
    ].copy()

    c1, c2 = st.columns(2)

    c1.metric("Potential Cases", len(selected_data))
    c2.metric("Available Fields", len(selected_data.columns))

    if selected_category == "2024 Booking Overlaps":

        st.subheader("2024 Potential Booking Overlaps")

        st.info(
            "These cases represent same-date booking overlaps. "
            "They are not confirmed duplicate trips or avoidable costs."
        )

    elif selected_category == "2025 MITS Coordination":

        st.subheader("2025 MITS Capacity-Compatible Cases")

        st.info(
            "Two weekly Trip 2 and Trip 3 combinations were identified "
            "as capacity-compatible based on listed student entries. "
            "Geographical and operational feasibility remains unverified."
        )

    else:

        st.subheader("2025 DEMS Location-Shift Coordination")

        st.info(
            "These cases identify multiple locations recorded for "
            "the same date and shift. The meaning of recorded counts "
            "and transport-sharing feasibility require confirmation."
        )

    st.subheader("Coordination Records")

    st.dataframe(
        selected_data,
        width="stretch",
        hide_index=True
    )

    st.subheader("Operational Verification Checklist")

    verification_items = [
        "Confirm actual transport dates and attendance",
        "Verify pickup and return times",
        "Check route geography and travel duration",
        "Confirm vehicle capacity and accessibility requirements",
        "Review contractual and service restrictions",
        "Verify costs before estimating financial savings"
    ]

    for item in verification_items:
        st.checkbox(
            item,
            key="coordination_" + item
        )

    st.caption(
        "Checklist selections are temporary dashboard inputs "
        "and do not establish that verification has occurred."
    )

    st.download_button(
        "Download Coordination Records",
        selected_data.to_csv(index=False).encode("utf-8-sig"),
        file_name=selected_category.replace(" ", "_") + ".csv",
        mime="text/csv"
    )

elif page == "Project Findings":
    st.header("Project Findings and Recommendations")

    findings = data["Project Findings"].copy()
    extra = pd.DataFrame([
        ["2026-01",2026,"MITS",f"Modelled distance reduction {k['Distance Reduction (%)']:.2f}% for 33 selected groups.","Validate locations and travel estimates before implementation.","Modelled; FHWS confirmation required"],
        ["2026-02",2026,"MITS",f"Final schedule uses {int(k['Minimum Physical Fleet'])} vehicles with zero modelled scheduling conflicts.","Confirm fleet availability and fixed schedule assumptions.","Modelled; FHWS confirmation required"],
        ["2026-03",2026,"MITS","Final model satisfies the selected passenger service limits.","Confirm shift arrival deadlines and service thresholds.","Modelled; FHWS confirmation required"]],columns=findings.columns)
    findings = pd.concat([findings,extra],ignore_index=True)
    findings["Year"] = findings["Year"].astype(str)

    st.info(
        "Findings cover 2024 and 2025 records and the selected 2026 model scenario. "
        "Recommendations identify actions requiring further verification."
    )

    c1, c2, c3 = st.columns(3)

    with c1:
        selected_years = st.multiselect(
            "Select Year",
            sorted(findings["Year"].dropna().unique()),
            default=sorted(findings["Year"].dropna().unique())
        )

    with c2:
        selected_departments = st.multiselect(
            "Select Department",
            sorted(findings["Department"].dropna().unique()),
            default=sorted(findings["Department"].dropna().unique())
        )

    with c3:
        selected_statuses = st.multiselect(
            "Verification Status",
            sorted(findings["Verification_Status"].dropna().unique()),
            default=sorted(findings["Verification_Status"].dropna().unique())
        )

    filtered = findings[
        findings["Year"].isin(selected_years)
        & findings["Department"].isin(selected_departments)
        & findings["Verification_Status"].isin(selected_statuses)
    ].copy()

    search_text = st.text_input(
        "Search Findings and Recommendations"
    )

    if search_text:
        search_mask = (
            filtered[["Finding", "Recommendation"]]
            .astype(str)
            .apply(
                lambda col: col.str.contains(
                    search_text,
                    case=False,
                    regex=False,
                    na=False
                )
            )
            .any(axis=1)
        )

        filtered = filtered[search_mask]

    c1, c2 = st.columns(2)

    c1.metric("Displayed Findings", len(filtered))
    c2.metric(
        "Departments Represented",
        filtered["Department"].nunique()
    )

    st.subheader("Findings by Department")

    if not filtered.empty:
        summary = (
            filtered.groupby("Department", as_index=False)
            .size()
            .rename(columns={"size": "Findings_Count"})
        )

        fig_findings = px.bar(
            summary,
            x="Department",
            y="Findings_Count",
            color="Department",
            labels={"Findings_Count": "Number of Findings"}
        )

        fig_findings.update_layout(showlegend=False)
        st.plotly_chart(fig_findings, width="stretch")

    st.subheader("Findings and Recommendations")

    st.dataframe(
        filtered,
        width="stretch",
        hide_index=True
    )

    st.download_button(
        "Download Filtered Findings",
        filtered.to_csv(index=False).encode("utf-8-sig"),
        file_name="FHWS_Project_Findings.csv",
        mime="text/csv"
    )

elif page == "Transport diagnostics":
    diagnostic_analytics()

elif page == "Data Quality and Explorer":
    quality_analytics()
    st.divider()
    st.header("Data Explorer")

    source = st.radio("Dataset collection", ["2024–2025", "2026 optimisation"], horizontal=True)
    collection = data if source == "2024–2025" else opt
    selected_dataset = st.selectbox(
        "Select dataset",
        list(collection.keys())
    )

    st.dataframe(
        collection[selected_dataset],
        width="stretch",
        hide_index=True
    )

    st.download_button(
        "Download selected dataset as CSV",
        collection[selected_dataset].to_csv(index=False).encode("utf-8-sig"),
        file_name=selected_dataset.replace(" ", "_") + ".csv",
        mime="text/csv"
    )

elif page == "2026 Transport Optimisation":
    st.header("2026 Transport Optimisation")
    st.info("Planning scenario for 33 selected MITS groups only. Results are modelled, not actual trips or realised financial savings. Locations and service assumptions require FHWS confirmation.")
    a,b,c,d = st.columns(4)
    a.metric("Projected distance saved", f"{k['Distance Saved (km)']:,.2f} km", f"{k['Distance Reduction (%)']:.2f}% reduction")
    b.metric("Driving hours saved", f"{k['Driving Time Saved (hours)']:.2f} h", f"{k['Driving Time Reduction (%)']:.2f}% reduction")
    c.metric("Minimum physical fleet", f"{k['Minimum Physical Fleet']:.0f} vehicles")
    d.metric("Demand coverage", f"{k['Passenger Demand Coverage (%)']:.0f}%")
    a,b,c,d = st.columns(4)
    a.metric("Vehicle allocations saved", int(k['Vehicle Allocations Saved']), f"{k['Allocation Reduction (%)']:.2f}% reduction")
    b.metric("Passenger movements", int(k['Passenger Movements']))
    c.metric("Scheduling conflicts", int(k['Scheduling Conflicts']))
    d.metric("Service violations", int(k['Passenger Service Violations']))
    tabs = st.tabs(["Scenario comparison", "Passenger service", "Fleet workload", "Assumptions and data", "Sensitivity analysis"])
    with tabs[0]:
        scenarios = opt["Scenario Comparison"]
        st.markdown("**Why the service-aware model is preferred**")
        st.write("The initial model reduces allocations to 66 but does not meet all passenger service constraints. The final model uses 106 allocations to satisfy the modelled 15-minute additional travel and collection waiting limits while maintaining full demand coverage. The baseline represents separate modelled trips, not observed operations.")
        colours = {"Original Baseline": "#0066B3", "Initial Optimisation": "#94A3B8", "Service-Aware Optimisation": "#16835B"}
        from plotly.subplots import make_subplots
        ordered = scenarios.set_index("Scenario").loc[list(colours)]
        short_labels = ["Baseline", "Initial", "Final"]
        panels = [("Vehicle_Allocations", "(a) Vehicle allocations", ",.0f"),
                  ("Distance_km", "(b) Distance (km)", ",.2f"),
                  ("Driving_Time_hours", "(c) Driving hours", ",.2f")]
        fig = make_subplots(rows=1, cols=3, subplot_titles=[p[1] for p in panels],
                            horizontal_spacing=0.10)
        for col, (metric, label, fmt) in enumerate(panels, start=1):
            values = ordered[metric].tolist()
            fig.add_trace(go.Bar(x=short_labels, y=values,
                                 marker_color=list(colours.values()),
                                 text=[format(v, fmt) for v in values],
                                 textposition="outside", cliponaxis=False,
                                 customdata=list(colours),
                                 hovertemplate="%{customdata}: %{text}<extra></extra>",
                                 showlegend=False), row=1, col=col)
            fig.update_yaxes(range=[0, max(values)*1.23], row=1, col=col,
                             gridcolor="#E5E7EB", zeroline=False)
            fig.update_xaxes(tickfont=dict(size=12), row=1, col=col)
        for name, colour in colours.items():
            fig.add_trace(go.Bar(x=[None], y=[None], name=name,
                                 marker_color=colour, showlegend=True), row=1, col=1)
        fig.update_layout(template="plotly_white", height=370,
                          font=dict(family="Times New Roman, serif", size=14),
                          margin=dict(l=55, r=30, t=55, b=85),
                          legend=dict(orientation="h", x=0.5, xanchor="center",
                                      y=-0.20, yanchor="top"),
                          bargap=0.24)
        st.plotly_chart(fig, width="stretch",
                        config={"displaylogo": False, "toImageButtonOptions": {
                            "format": "png", "filename": "FHWS_Final_Optimisation_Comparison",
                            "width": 1200, "height": 400, "scale": 3}})
        impact_table()
        st.caption("The initial model fails service constraints; the service-aware scenario is the recommended planning option.")
    with tabs[1]:
        a,b,c = st.columns(3)
        a.metric("Maximum additional travel",f"{k['Maximum Passenger Delay (min)']:.2f} min")
        b.metric("Maximum collection waiting",f"{k['Maximum Collection Waiting (min)']:.2f} min")
        c.metric("Service violations",int(k['Passenger Service Violations']))
        st.caption("Modelled limit: 15 minutes for additional travel and collection waiting.")

        compliance_values = [float(k["Maximum Passenger Delay (min)"]),
                             float(k["Maximum Collection Waiting (min)"])]
        compliance = go.Figure(go.Bar(
            x=["Additional travel time", "Collection waiting time"],
            y=compliance_values,
            marker_color=["#1764A0", "#16835B"],
            text=[f"{v:.2f}" for v in compliance_values],
            textposition="outside", cliponaxis=False,
            hovertemplate="%{x}: %{y:.2f} min<extra></extra>"))
        compliance.add_hline(y=15, line_dash="dash", line_color="#B91C1C",
                             annotation_text="15-minute service limit",
                             annotation_position="top right")
        compliance.update_layout(
            title="Passenger service compliance",
            template="plotly_white", height=360,
            font=dict(family="Times New Roman, serif", size=14),
            margin=dict(l=65, r=35, t=65, b=55),
            bargap=0.55, showlegend=False)
        compliance.update_yaxes(title="Time (minutes)",
                                range=[0, max(20, max(compliance_values)*1.25)],
                                gridcolor="#E5E7EB")
        st.plotly_chart(compliance, width="stretch",
                        config={"displaylogo": False, "toImageButtonOptions": {
                            "format": "png", "filename": "FHWS_Passenger_Service_Compliance",
                            "width": 1000, "height": 450, "scale": 3}})
        st.caption("Maximum times across the full final model; not affected by the filters below.")

        st.dataframe(opt["Service Summary"],hide_index=True)
        service = opt["Passenger Service"]
        selected_sites = st.multiselect("Passenger service sites", sorted(service.Clinical_Site.unique()), default=sorted(service.Clinical_Site.unique()))
        selected_ops = st.multiselect("Passenger service operation", sorted(service.Operation.unique()), default=sorted(service.Operation.unique()))
        service = service[service.Clinical_Site.isin(selected_sites) & service.Operation.isin(selected_ops)]
        if not service.empty:
            st.plotly_chart(px.box(service,x="Operation",y="Additional_Travel_Time_min",color="Operation",points="all",hover_data=["Clinical_Site","Passenger_Demand"],title="Additional travel time by destination record"),width="stretch")
            st.plotly_chart(px.scatter(service,x="Direct_Travel_Time_min",y="Actual_Travel_Time_min",color="Operation",size="Passenger_Demand",hover_name="Clinical_Site",title="Direct versus modelled passenger travel time"),width="stretch")
        st.dataframe(service,hide_index=True)
        st.download_button("Download filtered passenger service", service.to_csv(index=False), "passenger_service.csv", "text/csv")
    with tabs[2]:
        fleet = opt["Fleet Workload"]
        from plotly.subplots import make_subplots
        fleet_plot = fleet.sort_values("Assigned_Vehicle")
        vehicles = fleet_plot["Assigned_Vehicle"].tolist()
        vehicle_colours = ["#1764A0", "#68AFD6", "#17364E"]
        panels = [("Operations", "(a) Vehicle allocations", ",.0f"),
                  ("Total_Distance_km", "(b) Distance (km)", ",.2f"),
                  ("Driving_Time_hours", "(c) Driving hours", ",.2f")]
        fig = make_subplots(rows=3, cols=1, subplot_titles=[p[1] for p in panels],
                            vertical_spacing=0.12)
        for row, (metric, label, fmt) in enumerate(panels, start=1):
            values = fleet_plot[metric].tolist()
            fig.add_trace(go.Bar(y=vehicles, x=values, orientation="h",
                                 marker_color=[vehicle_colours[i % len(vehicle_colours)] for i in range(len(vehicles))],
                                 text=[format(v, fmt) for v in values],
                                 textposition="outside", cliponaxis=False,
                                 hovertemplate="%{y}: %{text}<extra></extra>",
                                 showlegend=False), row=row, col=1)
            fig.update_xaxes(range=[0, max(values)*1.25], gridcolor="#E5E7EB",
                             row=row, col=1)
            fig.update_yaxes(autorange="reversed", row=row, col=1)
        fig.update_layout(template="plotly_white", height=610,
                          font=dict(family="Times New Roman, serif", size=14),
                          margin=dict(l=100, r=35, t=45, b=35), bargap=0.30)
        st.plotly_chart(fig, width="stretch",
                        config={"displaylogo": False, "toImageButtonOptions": {
                            "format": "png", "filename": "FHWS_Final_Fleet_Workload",
                            "width": 1000, "height": 650, "scale": 3}})
        st.dataframe(fleet,hide_index=True)
        st.caption("Minimum fleet for the selected fixed schedule; workload balancing was not an optimisation objective.")
    with tabs[4]:
        sensitivity_analytics()
    with tabs[3]:
        st.dataframe(opt["Model Assumptions"],hide_index=True)
        sheet = st.selectbox("Optimisation dataset",list(opt))
        st.dataframe(opt[sheet],hide_index=True)
        st.download_button("Download selected dataset",opt[sheet].to_csv(index=False),"optimisation_data.csv","text/csv")


elif page == "Methodology and Limitations":
    st.header("About the Project")
    st.subheader("Data preparation and coordination")
    st.write("2024: standardised booking records, checked recorded costs and inferred dates, and screened overlapping routes. 2025: standardised weekly planning records and screened capacity-compatible coordination cases and DEMS location-shift groups.")
    st.subheader("2026 mathematical model")
    st.write("For selected two-destination groups, compare separate and consolidated campus round trips. Choose feasible routes under capacity, additional travel and collection waiting constraints. Assign vehicles to fixed operation intervals including turnaround.")
    st.latex(r"\min \sum_{i,j} d_{ij}x_{ij}")
    st.caption("Distance objective within each selected group; not a claim of joint global fleet and routing optimality.")
    st.dataframe(opt["Model Assumptions"],hide_index=True,width="stretch")
    st.subheader("Implementation checks")
    st.write("Confirm geocodes, actual fleet availability, shift arrival deadlines, traffic variability and service limits with FHWS. Nursing and DEMS are not included in the 2026 optimisation scenario. Recorded bookings are not confirmed payments or completed trips.")
