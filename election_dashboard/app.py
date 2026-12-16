import streamlit as st
import pandas as pd
import plotly.express as px
from api_client import ElectionClient

st.set_page_config(page_title="Live Election Result Dashboard", layout="wide")

if "client" not in st.session_state:
    st.session_state.client = ElectionClient()
if "last_alert" not in st.session_state:
    st.session_state.last_alert = None

client = st.session_state.client

# --- SIDEBAR: Team Connection & Live Batch Controls ---
st.sidebar.title("🗳️ Election Control Panel")

if not client.state["userId"]:
    st.sidebar.subheader("1. Connect to Simulator")
    if st.sidebar.button("Register New Team", type="primary", use_container_width=True):
        client.register()
        st.rerun()

    st.sidebar.markdown("---")
    join_id = st.sidebar.text_input("Or Enter Team User ID to Join:")
    if st.sidebar.button("Join Existing Team", use_container_width=True) and join_id:
        client.join(join_id.strip())
        st.rerun()
else:
    const = client.state.get("constituency") or {}
    const_name = const.get("name", "Assigned Constituency")
    st.sidebar.success(f"**Constituency:** {const_name}\n\n**Team ID:** `{client.state['userId']}`")

    # Extract booth list
    booths = const.get("booths", [])
    booth_ids = [b["id"] if isinstance(b, dict) else b for b in booths] or list(range(1, 11))

    st.sidebar.subheader("2. Count Next Batch Live")
    selected_booth = st.sidebar.selectbox(
        "Select Polling Booth",
        booth_ids,
        format_func=lambda b: f"Booth {b} ({client.state['booth_status'].get(str(b), 'Ready')})"
    )

    # Flowchart Step: Press 'Fetch next batch' for a booth
    if st.sidebar.button("Fetch Next Batch", type="primary", use_container_width=True):
        count, status, msg = client.fetch_next_batch(selected_booth)
        st.session_state.last_alert = (status, msg)
        st.rerun()

    # Persistent feedback banner from last fetch
    if st.session_state.last_alert:
        status, msg = st.session_state.last_alert
        if status == "COUNTING":
            st.sidebar.success(msg)
        elif status == "DONE":
            st.sidebar.info(msg)
        else:
            st.sidebar.warning(msg)

    # Booth Status Overview
    st.sidebar.markdown("### Polling Booth Status")
    done_count = sum(1 for s in client.state["booth_status"].values() if s == "DONE")
    st.sidebar.caption(f"Booths Completed: {done_count} / {len(booth_ids)}")
    for b in booth_ids:
        b_stat = client.state["booth_status"].get(str(b), "UNSTARTED")
        icon = "✅" if b_stat == "DONE" else ("⏳" if b_stat == "WAITING" else ("🔄" if b_stat == "COUNTING" else "⚪"))
        st.sidebar.text(f"{icon} Booth {b}: {b_stat}")

# --- MAIN DASHBOARD ---
const = client.state.get("constituency") or {}
const_name = const.get("name", "Constituency")
st.title(f"📊 {const_name} — Live Election Results")
st.caption("⚠️ Provisional Results: Showing all votes collected so far (not final). Click **Fetch Next Batch** in the sidebar to count live.")

votes = client.state["votes"]

if not votes:
    st.info("No votes counted yet. Connect in the sidebar and click **Fetch Next Batch** to start counting.")
    st.stop()

df = pd.DataFrame(votes)
if "candidate" not in df.columns:
    df["candidate"] = df.iloc[:, 0].astype(str)
if "party" not in df.columns:
    df["party"] = df["candidate"]
# --- REQUIREMENT 6: Overall Constituency State, Winner & Margin ---
st.subheader("🏆 Overall Constituency Standings")
overall = df.groupby(["party", "candidate"], as_index=False).size().rename(columns={"size": "Votes"})
overall = overall.sort_values("Votes", ascending=False).reset_index(drop=True)
overall["Vote Share (%)"] = (overall["Votes"] / len(df) * 100).round(2)

leader = overall.iloc[0]
runner_up = overall.iloc[1] if len(overall) > 1 else None
margin = int(leader["Votes"] - runner_up["Votes"]) if runner_up is not None else int(leader["Votes"])

k1, k2, k3, k4 = st.columns(4)
k1.metric("Leading Party", leader["party"], f"{leader['candidate']}")
k2.metric("Lead Margin", f"{margin:,} votes", f"{leader['Vote Share (%)']}% share")
k3.metric("Total Votes Counted", f"{len(df):,}")
k4.metric("Batches Counted", f"{client.state.get('batches_fetched', 0)}")

col_chart, col_table = st.columns([2, 1])
with col_chart:
    fig_overall = px.bar(
        overall, x="party", y="Votes", color="party", text="Votes",
        hover_data=["candidate", "Vote Share (%)"],
        title="Overall Vote Tally by Party"
    )
    fig_overall.update_layout(showlegend=False)
    st.plotly_chart(fig_overall, use_container_width=True)

with col_table:
    st.markdown("**Overall Leaderboard**")
    st.dataframe(overall[["party", "candidate", "Votes", "Vote Share (%)"]], hide_index=True, use_container_width=True)

st.divider()

# --- REQUIREMENTS 2, 3, 4 & 5: Party & Booth Breakdowns ---
tab_party, tab_booth, tab_matrix = st.tabs([
    "🏛️ Party Performance & Top Booths (Req 4 & 5)",
    "🏫 Booth Results & Top Parties (Req 2 & 3)",
    "🗺️ Booth-vs-Party Heatmap"
])

with tab_party:
    st.subheader("Party Performance Across Booths")
    selected_party = st.selectbox("Select Party", overall["party"].tolist())
    top_n_booths = st.slider("Show Top N Booths", min_value=1, max_value=max(2, df["boothId"].nunique()), value=min(5, max(2, df["boothId"].nunique())))

    party_df = df[df["party"] == selected_party]
    party_booths = party_df["boothId"].value_counts().reset_index()
    party_booths.columns = ["Booth ID", "Votes Won"]
    party_booths["Booth ID"] = party_booths["Booth ID"].astype(str)

    c1, c2 = st.columns([1, 2])
    with c1:
        st.markdown(f"**Top {top_n_booths} Booths for {selected_party}**")
        st.dataframe(party_booths.head(top_n_booths), hide_index=True, use_container_width=True)
    with c2:
        fig_party = px.bar(
            party_booths, x="Booth ID", y="Votes Won", text="Votes Won",
            title=f"{selected_party} — Votes Won per Booth"
        )
        st.plotly_chart(fig_party, use_container_width=True)

with tab_booth:
    st.subheader("Polling Booth Breakdown")
    counted_booths = sorted(df["boothId"].unique())
    inspect_booth = st.selectbox("Select Booth", counted_booths)
    top_n_parties = st.slider("Show Top N Parties", min_value=1, max_value=max(2, df["party"].nunique()), value=min(3, max(2, df["party"].nunique())))

    booth_df = df[df["boothId"] == inspect_booth]
    booth_parties = booth_df["party"].value_counts().reset_index()
    booth_parties.columns = ["Party", "Votes"]
    booth_parties["Share (%)"] = (booth_parties["Votes"] / len(booth_df) * 100).round(1)

    c1, c2 = st.columns([1, 2])
    with c1:
        st.markdown(f"**Top {top_n_parties} Parties in Booth {inspect_booth}**")
        st.dataframe(booth_parties.head(top_n_parties), hide_index=True, use_container_width=True)
    with c2:
        fig_booth = px.pie(
            booth_parties, names="Party", values="Votes", hole=0.4,
            title=f"Booth {inspect_booth} — Vote Distribution"
        )
        st.plotly_chart(fig_booth, use_container_width=True)

with tab_matrix:
    st.subheader("All Booths vs. All Parties")
    pivot = pd.crosstab(df["boothId"], df["party"])
    fig_heat = px.imshow(
        pivot, text_auto=True, aspect="auto",
        labels=dict(x="Party", y="Booth ID", color="Votes"),
        title="Vote Density Across All Counted Booths"
    )
    st.plotly_chart(fig_heat, use_container_width=True)
