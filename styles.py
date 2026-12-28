import streamlit as st


def apply_custom_css():
    st.markdown(
        """
    <style>

    .date-text {
        color: #666;
        font-size: 1.2rem;
        text-transform: uppercase;
        letter-spacing: 0.1em;
        margin-bottom: -10px;
    }

    .greeting-container {
        display: flex;
        align-items: baseline;
        gap: 10px;
        margin-bottom: 0;
        white-space: nowrap;
    }
    .greeting-text {
        color: white;
        font-size: 2.4rem;
        font-weight: 700;
        margin: 0;
    }
    .name-text {
        color: #4CAF50;
        font-size: 2.4rem;
        font-weight: 700;
        margin: 0;
        display: inline-block;
        max-width: min(12em, 35vw);   /* long names end with "…" instead of wrapping */
        overflow: hidden;
        text-overflow: ellipsis;
        vertical-align: bottom;
    }

    /* Edit button directly after the name */
    .st-key-edit_name button {
        color: #666;
        font-size: 1.2rem;
    }
    .st-key-edit_name button:hover {
        color: #4CAF50;
    }

    /* Invisible helper that reads/writes the name in the browser */
    .st-key-browser_name {
        display: none;
    }

    div[data-testid="stTextInput"] label {
        display: none;
    }

    </style>
    """,
        unsafe_allow_html=True,
    )
