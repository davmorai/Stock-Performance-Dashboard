"""Keeps the user's name in the browser's localStorage, so every browser has its own name.

Uses a Streamlit custom component (v2) with a few lines of JavaScript, no extra package.
The component renders nothing visible; it only reads and writes localStorage.
"""

import streamlit as st

STORAGE_KEY = "stock-performance-dashboard.name"

_JS = f"""
export default function (component) {{
    const {{ data, setStateValue }} = component;
    try {{
        if (data && typeof data.save === "string") {{
            window.localStorage.setItem("{STORAGE_KEY}", data.save);
        }}
        setStateValue("value", window.localStorage.getItem("{STORAGE_KEY}") ?? "");
    }} catch (error) {{
        // localStorage blocked (e.g. strict privacy settings): behave like "nothing saved"
        setStateValue("value", "");
    }}
}}
"""

_name_store = st.components.v2.component("browser_name_store", js=_JS)


def browser_name(save: str | None = None) -> str | None:
    """Name stored in this browser.

    Returns None until the browser has answered (first run of a session),
    and "" if no name was saved yet. Pass `save` to store a new name.
    """
    result = _name_store(key="browser_name", data={"save": save}, on_value_change=lambda: None)
    return result.get("value")
