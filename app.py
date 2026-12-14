from pathlib import Path
import sys

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from reconx.engine import reconcile, REQUIRED_COLUMNS
from reconx.storage import save_run, get_recent_runs

DB_PATH = ROOT / "data" / "reconx.db"

st.set_page_config(page_title="ReconX | Trade Reconciliation", page_icon="🔎", layout="wide")
st.title("ReconX — Intelligent Trade Reconciliation")
st.caption("A demonstration reconciliation workflow using synthetic or user-provided CSV files.")

with st.sidebar:
    st.header("Matching configuration")
    quantity_tolerance = st.number_input("Quantity tolerance", min_value=0.0, value=0.0, step=0.01)
    price_tolerance = st.number_input("Price tolerance", min_value=0.0, value=0.01, step=0.01)
    st.divider()
    st.markdown("**Required CSV columns**")
    st.code(", ".join(REQUIRED_COLUMNS), language="text")
    st.caption("Trade ID is the primary matching key. Duplicate IDs are flagged, not guessed.")

left, right = st.columns(2)
with left:
    internal_file = st.file_uploader("Upload internal trades CSV", type=["csv"], key="internal")
with right:
    counterparty_file = st.file_uploader("Upload counterparty trades CSV", type=["csv"], key="counterparty")

if internal_file and counterparty_file:
    try:
        internal_df = pd.read_csv(internal_file)
        cp_df = pd.read_csv(counterparty_file)
        st.subheader("Input preview")
        p1, p2 = st.columns(2)
        with p1:
            st.markdown("**Internal trades**")
            st.dataframe(internal_df.head(8), use_container_width=True)
        with p2:
            st.markdown("**Counterparty trades**")
            st.dataframe(cp_df.head(8), use_container_width=True)

        if st.button("Run reconciliation", type="primary", use_container_width=True):
            result = reconcile(
                internal_df, cp_df,
                quantity_tolerance=quantity_tolerance,
                price_tolerance=price_tolerance,
            )
            run_id = save_run(DB_PATH, result, quantity_tolerance, price_tolerance)

            matched = int(result.summary.loc[result.summary.status.eq("MATCHED"), "count"].sum())
            exceptions = int(result.summary.loc[~result.summary.status.eq("MATCHED"), "count"].sum())
            total = len(result.details)
            match_rate = (matched / total * 100) if total else 0

            st.success(f"Reconciliation completed. Run ID: {run_id}")
            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Internal rows", result.internal_count)
            m2.metric("Counterparty rows", result.counterparty_count)
            m3.metric("Matched", matched)
            m4.metric("Exceptions", exceptions)
            st.metric("Match rate", f"{match_rate:.1f}%")

            st.subheader("Status summary")
            st.dataframe(result.summary, use_container_width=True, hide_index=True)
            if not result.summary.empty:
                st.bar_chart(result.summary.set_index("status")["count"])

            st.subheader("Reconciliation details")
            status_filter = st.multiselect(
                "Filter statuses",
                options=sorted(result.details.status.unique()),
                default=sorted(result.details.status.unique()),
            )
            filtered = result.details[result.details.status.isin(status_filter)]
            st.dataframe(filtered, use_container_width=True, hide_index=True)

            st.download_button(
                "Download full reconciliation CSV",
                data=result.details.to_csv(index=False).encode("utf-8"),
                file_name=f"reconx_run_{run_id}.csv",
                mime="text/csv",
            )
            st.download_button(
                "Download summary CSV",
                data=result.summary.to_csv(index=False).encode("utf-8"),
                file_name=f"reconx_summary_{run_id}.csv",
                mime="text/csv",
            )
    except Exception as exc:
        st.error(f"Could not process the uploaded files: {exc}")

else:
    st.info("Upload both CSV files to begin. You can use the sample files in data/sample/.")

st.divider()
st.subheader("Recent run history")
history = get_recent_runs(DB_PATH)
if history.empty:
    st.caption("No runs have been saved yet.")
else:
    st.dataframe(history, use_container_width=True, hide_index=True)
