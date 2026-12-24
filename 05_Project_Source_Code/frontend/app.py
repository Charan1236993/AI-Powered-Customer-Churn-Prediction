"""Main Streamlit application entry point for Customer Churn Prediction & Retention."""

from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

SOURCE_ROOT = Path(__file__).resolve().parent.parent
if str(SOURCE_ROOT) not in sys.path:
    sys.path.insert(0, str(SOURCE_ROOT))

from frontend.api_client import ChurnApiClient
from frontend.session import (
    ROLE_MANAGER,
    get_current_role,
    get_current_user,
    get_nav_items,
    get_token,
    is_authenticated,
    perform_logout,
)
from frontend.views import (
    render_analytics_view,
    render_audit_records,
    render_batch_prediction,
    render_customer_upload,
    render_login_screen,
    render_manager_dashboard,
    render_model_performance,
    render_prediction_history,
    render_prediction_results_view,
    render_single_prediction,
    render_user_administration,
)


def _apply_styling() -> None:
    st.markdown(
        """
        <style>
        .block-container { padding-top: 1.5rem; padding-bottom: 2rem; }
        div[data-testid="stMetric"] {
            background-color: rgba(128, 128, 128, 0.08);
            border: 1px solid rgba(128, 128, 128, 0.18);
            border-radius: 8px;
            padding: 0.75rem 0.9rem;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def main() -> None:
    st.set_page_config(
        page_title="Customer Churn Prediction & Retention",
        page_icon="📊",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    _apply_styling()

    client = ChurnApiClient()

    if not is_authenticated(st.session_state):
        render_login_screen(client)
        return

    user = get_current_user(st.session_state)
    role = get_current_role(st.session_state) or ""
    token = get_token(st.session_state) or ""
    nav_items = get_nav_items(role)

    with st.sidebar:
        st.markdown("### Churn Prediction System")
        st.write(f"**{user.get('full_name', 'User')}**")
        st.caption(f"Role: {user.get('role_display', role)}")
        st.divider()

        current_selection = st.session_state.get("nav_selection")
        default_idx = nav_items.index(current_selection) if current_selection in nav_items else 0
        selected_page = st.radio(
            "Navigation",
            options=list(nav_items),
            index=default_idx,
            label_visibility="collapsed",
        )
        st.session_state["nav_selection"] = selected_page

        st.divider()
        if st.button("Logout", use_container_width=True):
            perform_logout(st.session_state, client)
            st.rerun()

        st.caption(
            "Decision-support tool only. Final customer retention decisions "
            "remain with authorized personnel."
        )

    # Dispatch screen rendering (backend enforces actual authorization).
    if selected_page == "Dashboard" and role == ROLE_MANAGER:
        render_manager_dashboard(client, token)
    elif selected_page == "Analytics" and role == ROLE_MANAGER:
        render_analytics_view(client, token)
    elif selected_page == "Model Performance" and role == ROLE_MANAGER:
        render_model_performance(client, token)
    elif selected_page == "Customer Upload":
        render_customer_upload(client, token)
    elif selected_page == "Single Prediction":
        render_single_prediction(client, token)
    elif selected_page == "Batch Prediction":
        render_batch_prediction(client, token)
    elif selected_page == "Prediction Results":
        render_prediction_results_view()
    elif selected_page in ("Prediction History", "Own Prediction History"):
        render_prediction_history(client, token, role)
    elif selected_page == "User Administration" and role == ROLE_MANAGER:
        render_user_administration(client, token)
    elif selected_page == "Audit Records" and role == ROLE_MANAGER:
        render_audit_records(client, token)
    else:
        st.error("You do not have permission to access this screen.")


if __name__ == "__main__":
    main()
