from pathlib import Path
import folium
import geopandas as gpd
import leafmap.foliumap as leafmap
import pandas as pd
import streamlit as st


# PAGE SETUP
st.set_page_config(
    page_title="Understanding Public Staircase Mobility in Pittsburgh",
    layout="wide",
)

CLEAN_DIR = Path(__file__).resolve().parent / "dataclean"

INCOME_COLORS = {
    "Lower Income": "#e34a33",   # Red
    "Middle Income": "#3182bd",  # Blue
    "Higher Income": "#2ca25f",  # Green
}

DOMI_DASHBOARD_URL = (
    "https://pittsburghpa.maps.arcgis.com/apps/dashboards/"
    "84a0e248c87f4712baa1afd836f3ea4f#"
)



# DATA LOADING
@st.cache_data
def load_data():
    tracts = gpd.read_file(CLEAN_DIR / "tracts_summary.geojson")
    steps = gpd.read_file(CLEAN_DIR / "steps_audited.geojson")
    tickets = gpd.read_file(CLEAN_DIR / "tickets_311_steps.geojson")
    return tracts, steps, tickets


def make_map(center, zoom):
    return leafmap.Map(center=center, zoom=zoom, tiles="OpenStreetMap")


def add_stair_lines(feature_group, steps_df):
    for row in steps_df.itertuples():
        geom = row.geometry
        if geom is None or geom.is_empty:
            continue

        lines = list(geom.geoms) if geom.geom_type == "MultiLineString" else [geom]
        color = "#111111" if row.has_assessment_score else "#7b2cbf"

        score_txt = f"{int(row.overall_score)} / 10" if pd.notna(row.overall_score) else "Missing"
        steps_txt = int(row.number_of_steps) if pd.notna(row.number_of_steps) else "Unknown"
        material_txt = row.material if pd.notna(row.material) and row.material else "Unknown"

        popup_html = (
            f"<b>{row.name}</b><br>"
            f"<b>2018 Score:</b> {score_txt}<br>"
            f"<b>Material:</b> {material_txt} ({steps_txt} steps)<br>"
            f"<b>Income Group:</b> {row.income_group if pd.notna(row.income_group) else 'Non-residential/Park'}"
        )

        for line in lines:
            coords = [(lat, lon) for lon, lat in line.coords]
            folium.PolyLine(
                locations=coords,
                color=color,
                weight=3.5,
                opacity=0.9,
                popup=folium.Popup(popup_html, max_width=240),
                tooltip=str(row.name),
            ).add_to(feature_group)


tracts, steps, tickets = load_data()
st.title("Understanding Public Staircase Mobility in Pittsburgh")

(
    tab_home,
    tab_context,
    tab_data,
    tab_viz,
    tab_findings,
) = st.tabs(
    [
        "Home",
        "Context",
        "Data Collection",
        "Data Visualization",
        "Findings",
    ]
)

# TAB 1: HOME
with tab_home:
    col1, col2 = st.columns([2, 1])

    with col1:
        st.subheader("Hey there, I'm Cass.")
        st.markdown(
            "I am a student at the University of Michigan studying Urban Technology. "
            "My work focuses on active transportation, public "
            "transit connectivity, and how cities use data to maintain infrastructure."
        )
        st.markdown(
            "This project was created to help understand and visualize the state of Pittsburgh's "
            "public staircases; looking at where they are concentrated across income groups, "
            "how residents report maintenance issues through 311, and where gaps in municipal "
            "data make it harder to see mobility barriers."
        )

    with col2:
        st.image("images/lis.png", caption="Public steps in Upper Hill", use_container_width=True)
        pass



# TAB 2: CONTEXT
with tab_context:
    col1, col2 = st.columns([2, 1])

    with col1:
        st.subheader("Contextualizing Public Staircases in Pittsburgh")
        st.markdown(
        "In most American cities, pedestrian infrastructure means sidewalks and crosswalks, maybe some bridges. "
        "In Pittsburgh, A city formed by hills and river valleys, there is also another major type of pedestrian infrastructure: public staircases. "
        "public staircases in Pittsburgh are often treated as if they were streets, and they primarily " \
        "link hillside neighborhoods directly to bus stops, "
        "schools, and business districts. As Laura Zurowski documents in *City Steps of "
        "Pittsburgh*, these flights are not recreational amenities; for many residents, they "
        "are the most direct way to get around on foot."
    )
        st.markdown(
        "Maintaining more than 1,100 public staircase segments is an incredible challenge. While "
        "the City of Pittsburgh created a City Steps Plan in 2018 to finally tackle much needed repairs, and also"
        f"maintains a separate [ArcGIS Closed Steps Dashboard]({DOMI_DASHBOARD_URL}), the "
        "the information residents need is spread across many different places and is more often than not incomplete. "
        "The City Steps Plan assigned priority scores, i.e scores that sum up how much a stair is in need of repair (based on factors like condition, transit access, and detour distance,) but they are missing for nearly half the network, and 311 requests "
        "are not linked directly to individual staircase IDs, instead going off of coordinates."
    )
        st.markdown(
        "This project combines open datasets from the Western Pennsylvania Regional Data "
        "Center (WPRDC) and the U.S. Census to explore three questions: how Pittsburgh's "
        "staircase infrastructure and 311 requests vary across income groups, how closures "
        "and blockages affect mobility for residents, and how the city could better display this "
        "data for the public."
    )

    with col2:
        st.image("images/BIGstair.jpg", caption="Rising Main Public steps in Spring Hill", use_container_width=True)
        pass


# TAB 3: DATA COLLECTION
with tab_data:
    col1, col2 = st.columns([2, 1])

    with col1:
        st.subheader("Data Collection Methodology")
        st.markdown(
        "All three datasets used in this project are publicly available, and were accessed "
        "through the Western Pennsylvania Regional Data Center (WPRDC) and the U.S. Census Bureau."
    )
        st.markdown(
        "The first dataset is Pittsburgh's **City Steps Inventory**, which includes line "
        "geometries, material, step counts, and 2018 City Steps Plan "
        "priority scores (`overall_score`, a 1–10 scale where higher scores indicate higher "
        "urgency based on condition, transit access, and detour distance). The dataset was "
        "audited to note which flights were missing a 2018 priority score or installation date."
    )
        st.markdown(
            "The second dataset is **Pittsburgh 311 Service Requests**, filtered down to around 5100"
            "staircase-related tickets covering *Repair City Steps* (structural hazards) and "
            "*Blocked City Steps* (snow, ice, debris, or overgrowth). Tickets were cleaned to "
            "keep request category, neighborhood, status, timestamps, and coordinates."
        )
        st.markdown(
        "The third dataset is **U.S. Census ACS 5-Year Estimates** paired with TIGER/Line "
        "census tract boundaries for Pittsburgh. The 116 residential tracts were divided into "
        "three equal median household income groups—Lower, Middle, and Higher Income—and "
        "spatially joined with the staircase and 311 layers in Python (`geopandas` and "
        "`pandas`) to produce the cleaned GeoJSON files mapped here." #reused from my midterm project
    )

        with col2:
            st.image("images/oakleyway.jpeg", caption="Oakley Way steps, which have a mural on them", use_container_width=True)
            pass




# TAB 5: DATA VISUALIZATION
with tab_viz:
    view = st.radio(
        "Select Map View",
        ["Citywide Inventory & Data Gaps", "Neighborhood Comparison (311)"],
        horizontal=True,
    )

    # VIEW 1: CITYWIDE INVENTORY & DATA GAPS
    if view == "Citywide Inventory & Data Gaps":
        ctrl1, ctrl2 = st.columns(2)
        with ctrl1:
            selected_incomes = st.multiselect(
                "Select Income Group(s)",
                options=["Lower Income", "Middle Income", "Higher Income"],
                default=["Lower Income", "Middle Income", "Higher Income"],
            )
        with ctrl2:
            score_filter = st.selectbox(
                "Select Staircases Displayed",
                ["All Staircases", "Only Unscored (Missing 2018 Score)", "Only Scored"],
            )

        tracts_v = tracts[tracts["income_group"].isin(selected_incomes)]
        steps_v = steps[
            steps["income_group"].isin(selected_incomes) | steps["income_group"].isna()
        ]
        if score_filter == "Only Unscored (Missing 2018 Score)":
            steps_v = steps_v[~steps_v["has_assessment_score"]]
        elif score_filter == "Only Scored":
            steps_v = steps_v[steps_v["has_assessment_score"]]

        st.markdown(
            f"You're viewing **{score_filter}** (**{len(steps_v):,}** flights) across "
            f"**{', '.join(selected_incomes) if selected_incomes else 'No'}** census tracts. "
            "Stairs are drawn in **Black (Scored in 2018)** or **Purple (Unscored)**; click "
            "any staircase to view its details."
        )

        m1 = make_map(center=[40.4406, -79.9959], zoom=12)

        folium.GeoJson(
            tracts_v,
            name="Income Tertiles",
            style_function=lambda feat: {
                "fillColor": INCOME_COLORS.get(feat["properties"]["income_group"], "#cccccc"),
                "color": "#333333",
                "weight": 0.7,
                "fillOpacity": 0.45,
            },
            tooltip=folium.GeoJsonTooltip(
                fields=["NAME", "income_group", "median_hh_income", "stairway_count", "unscored_stair_count"],
                aliases=["Tract:", "Income:", "Median Income ($):", "Stairs:", "Unscored Stairs:"],
            ),
        ).add_to(m1)

        fg_stairs = folium.FeatureGroup(name="City Staircases")
        add_stair_lines(fg_stairs, steps_v)
        fg_stairs.add_to(m1)

        folium.LayerControl().add_to(m1)
        m1.to_streamlit(height=550)

    # VIEW 2: NEIGHBORHOOD COMPARISON (PERRY SOUTH VS. PERRY NORTH)
    else:
        all_hoods = sorted(tickets["neighborhood"].dropna().unique().tolist())
        default_a = "Terrace Village" if "Terrace Village" in all_hoods else all_hoods[0]
        default_b = "Beechview" if "Beechview" in all_hoods else all_hoods[-1]

        col_a, col_b = st.columns(2)
        with col_a:
            hood_a = st.selectbox("Neighborhood A", all_hoods, index=all_hoods.index(default_a))
        with col_b:
            hood_b = st.selectbox("Neighborhood B", all_hoods, index=all_hoods.index(default_b))

        st.markdown(
            f"You're comparing **{hood_a}** and **{hood_b}**. "
            "Pins show 311 step requests (**Red = Repair**, **Orange = Blocked**), and the blue "
            "outline marks the neighborhood's core census tracts."
        )

        def render_hood_panel(hood_name):
            sub_t = tickets[tickets["neighborhood"] == hood_name]
            hood_geoids = sub_t["GEOID"].dropna().unique()
            sub_tracts = tracts[tracts["GEOID"].isin(hood_geoids)]
            sub_steps = steps[steps["GEOID"].isin(hood_geoids)]

            # Keep core tracts (>1 ticket) so stray geocoded points don't distort the boundary
            core_tracts = sub_tracts
            if not sub_t.empty and not sub_tracts.empty:
                counts = sub_t["GEOID"].value_counts()
                filtered = sub_tracts[sub_tracts["GEOID"].isin(counts[counts > 1].index)]
                if not filtered.empty:
                    core_tracts = filtered

            m_a, m_b, m_c = st.columns(3)
            m_a.metric("311 Tickets", f"{len(sub_t):,}")
            m_b.metric("Stairs", f"{len(sub_steps):,}")
            m_c.metric(
                "Median Income",
                f"${sub_tracts['median_hh_income'].median():,.0f}" if not sub_tracts.empty else "N/A",
            )

            m_hood = make_map(center=[sub_t.geometry.y.mean(), sub_t.geometry.x.mean()], zoom=14)

            fg_s = folium.FeatureGroup(name="Staircases")
            add_stair_lines(fg_s, sub_steps)
            fg_s.add_to(m_hood)

            for row in sub_t.itertuples():
                pin_color = "#d7191c" if "Repair" in str(row.subject) else "#fdae61"
                folium.CircleMarker(
                    location=[row.geometry.y, row.geometry.x],
                    radius=4,
                    color=pin_color,
                    fill=True,
                    fill_opacity=0.8,
                    tooltip=f"{row.subject} ({str(row.created_date_et)[:10]})",
                ).add_to(m_hood)

            if not core_tracts.empty:
                folium.GeoJson(
                    core_tracts.dissolve(),
                    style_function=lambda x: {
                        "fillColor": "#1d4ed8",
                        "color": "#1d4ed8",
                        "weight": 3,
                        "fillOpacity": 0.08,
                    },
                    interactive=False,
                ).add_to(m_hood)

            m_hood.to_streamlit(height=420)

        with col_a:
            render_hood_panel(hood_a)
        with col_b:
            render_hood_panel(hood_b)

        st.info(
            "**Terrace Village vs. Beechview:** Both neighborhoods have around the same number of"
            "of staircases (44 vs. 41), yet higher-income Beechview ($70,218 median income) logs "
            "more than triple the 311 requests per stair (5.32 vs. 1.48) compared to Terrace Village "
            "($30,436). In addition, 90.8% of Terrace Village's tickets are for blocked steps and "
            "47.7% of its flights lack a priority score. "
        )



# TAB 6: FINDINGS
with tab_findings:
    col1, col2 = st.columns([2, 1])

    with col1:
        st.subheader("Project Findings")
        st.markdown(
       "Broadly, staircase infrastructure is represented most in lower-income neighborhoods. " \
       "Low-income census tracts contain 487 flights of steps, which is more than double the 215 " \
       "flights found across the city in higher-income tracts. Lower-income stairs average significantly " \
       "higher in terms of priority score (6.09 vs. 4.13), which reflects how staircases are more " \
       "important connectors in lower-income neighborhoods than they are in higher-income ones. " \
       "49.3% of all flights across the city have no priority score at all, meaning only just " \
       "over half of the staircases were fully cataloged. It’s worth noting that when only considering " \
       "lower-income tracts, that percentage drops to 42.9%, meaning that Pittsburgh placed " \
       "some amount of emphasis on getting data in in-need neighborhoods the most."

    )
        st.markdown(
        "When considering 311 data, on first look, lower- and higher-income tracts log near-identical " \
        "rates of complaints per staircase (5.00 vs. 5.07). When you break each ticket down by type "
        "(i.e., repair vs. blockage), there is a notable difference: 62% of 311 requests in lower-income" \
        " neighborhoods are for blocked steps, vs. 50.9% in middle- and higher-income neighborhoods. " \
        "This could be representative of staircase maintenance looking different between neighborhoods."/dataclean

        st.markdown(
        "There are certainly some exceptions to the above, such as when comparing **Terrace Village** ($30,436 median income; 44 "
        "stairs; 65 tickets; 90.8% blocked) with **Beechview** ($70,218 median income; 41 stairs; "
        "218 tickets; 62.4% blocked). despite having similar numbers of stairs, Terrace Village has far "
        "fewer 311 tickets, and a much higher percentage of them are for blocked steps."
       
        )

    )
        st.markdown(
        "In the end, it turns out that, while the lack of data is an issue, it’s more how that data is " \
        "separated that causes conflict. Linking 311 requests directly to the stairs they pertain to " \
        "rather than just by coordinates could lead to more timely repairs, as well as make it more clear " \
        "which stairs specifically are in need of repair/clearing the most. Oftentimes, staircases are very " \
        "close to each other, so having some sort of placard that residents could scan to fill out a 311 " \
        "request regarding that staircase could be beneficial to avoid confusion. Publishing the data on the " \
        "DOMI dashboard so residents could see the issues pertaining to their staircase could also be helpful "
        "and allow residents to properly plan for disruptions to their daily life when it comes to getting around the city."
    )

        with col2:
            st.image("images/ottawa.jpg", caption="Ottawa Street steps, which are closed.", use_container_width=True)
            pass