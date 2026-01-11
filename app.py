import streamlit as st
import pandas as pd
import pandas as pd
from datetime import date
import db

# --- Page Configuration ---
st.set_page_config(
    page_title="PM Command Center",
    page_icon="✔️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# --- Initialize DB ---
db.init_db()

# --- CSS Styling (Minimalist Dark Mode Adjustments if needed) ---
st.markdown("""
<style>
    .stApp {
        # background-color: #0E1117; 
    }
    .stCheckbox {
        margin-top: 5px;
    }
</style>
""", unsafe_allow_html=True)

# --- Sidebar: Filters & Info ---
with st.sidebar:
    st.title("PM Command Center")
    st.caption("Manage your tasks efficiently.")
    
    st.header("Filters")
    priority_filter = st.multiselect(
        "Priority",
        ["High", "Medium", "Low"],
        default=["High", "Medium", "Low"]
    )
    
    category_filter = st.multiselect(
        "Category",
        ["Work", "Personal", "Research"],
        default=["Work", "Personal", "Research"]
    )
    


    st.markdown("---")
    st.info("💡 **Pro Tip:** Use the table directly to mark tasks as 'Done'.")

# --- Main Area ---

st.title("🚀 Active Tasks")

# 1. Task Input Section
with st.expander("➕ Add New Task", expanded=True):
    with st.form("new_task_form", clear_on_submit=True):
        col1, col2, col3, col4 = st.columns([3, 1, 1, 1])
        
        with col1:
            task_input = st.text_input("Task Description", placeholder="e.g., Analyze JPM Report")
        with col2:
            priority_input = st.selectbox("Priority", ["High", "Medium", "Low"])
        with col3:
            category_input = st.selectbox("Category", ["Work", "Personal", "Research"])
        with col4:
            deadline_input = st.date_input("Deadline", date.today())
            
        submitted = st.form_submit_button("Add Task")
        
        if submitted:
            if task_input:
                db.add_task(task_input, priority_input, category_input, deadline_input)
                st.toast(f"Task '{task_input}' added!", icon="✅")
                st.rerun()
            else:
                st.warning("Please enter a task description.")

# 2. Data View & Handling
df = db.get_tasks()

def save_changes(original_df, edited_df):
    """Refactored to use db.sync_changes for GSheets."""
    if not edited_df.equals(original_df):
        try:
             # Delegate to db layer
             return db.sync_changes(original_df, edited_df)
        except Exception as e:
            st.error(f"Error saving changes: {e}")
    return False

if not df.empty:
    # Ensure deadline is datetime for st.data_editor
    if "deadline" in df.columns:
        df["deadline"] = pd.to_datetime(df["deadline"]).dt.date

    # --- Filtering Logic ---
    # Filter by Priority
    if priority_filter:
        df = df[df["priority"].isin(priority_filter)]
    
    # Filter by Category
    if category_filter:
        df = df[df["category"].isin(category_filter)]
        
    # Sort: High priority first, then deadline
    priority_order = {"High": 0, "Medium": 1, "Low": 2}
    df["priority_val"] = df["priority"].map(priority_order)
    df = df.sort_values(by=["priority_val", "deadline"]) # Removed is_done sort as we split tables
    df = df.drop(columns=["priority_val"])

    # --- Split Data ---
    active_df = df[df["is_done"] == 0]
    done_df = df[df["is_done"] == 1]

    # --- Shared Column Config ---
    column_configuration = {
        "id": None, # Hide ID
        "is_done": st.column_config.CheckboxColumn(
            "Done?",
            help="Check to mark as completed",
            default=False,
        ),
        "task": st.column_config.TextColumn("Task", width="medium"),
        "priority": st.column_config.SelectboxColumn(
            "Priority",
            options=["High", "Medium", "Low"],
            width="small",
            required=True,
        ),
        "category": st.column_config.SelectboxColumn(
            "Category",
            options=["Work", "Personal", "Research"],
            width="small",
            required=True,
        ),
        "deadline": st.column_config.DateColumn(
            "Deadline",
            format="YYYY-MM-DD",
            width="small"
        ),
        "created_at": None,
    }

    # --- Active Tasks Table ---
    edited_active_df = st.data_editor(
        active_df,
        column_config=column_configuration,
        disabled=["id", "created_at"],
        hide_index=True,
        use_container_width=True,
        num_rows="dynamic",
        key="active_data_editor"
    )
    
    # --- Completed Tasks Table ---
    if not done_df.empty:
        st.subheader("✅ Completed Tasks")
        edited_done_df = st.data_editor(
            done_df,
            column_config=column_configuration,
            disabled=["id", "created_at"],
            hide_index=True,
            use_container_width=True,
            num_rows="dynamic",
            key="done_data_editor"
        )
    else:
        edited_done_df = done_df # No changes if empty

    # --- Sync Changes ---
    active_changed = save_changes(active_df, edited_active_df)
    done_changed = False
    if not done_df.empty:
        done_changed = save_changes(done_df, edited_done_df)
    
    if active_changed or done_changed:
        st.rerun()

else:
    st.info("No tasks found. Add one above! 👆")
