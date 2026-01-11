import streamlit as st
from streamlit_gsheets import GSheetsConnection
import pandas as pd
from datetime import datetime

# Column definitions to ensure schema consistency
COLUMNS = ["id", "task", "priority", "category", "deadline", "is_done", "created_at"]

def get_connection():
    """Returns the GSheets connection object."""
    return st.connection("gsheets", type=GSheetsConnection)

def init_db():
    """Initializes the Sheet if empty."""
    try:
        conn = get_connection()
        # Try to read. If fails or empty, we might need to create structure.
        # read() usually returns a dataframe. 
        # If the sheet is empty, it might error or return empty DF.
        df = conn.read()
        if df.empty or not set(COLUMNS).issubset(df.columns):
            # Initialize with empty dataframe + headers
            init_df = pd.DataFrame(columns=COLUMNS)
            conn.update(data=init_df)
    except Exception:
        # If reading fails (e.g. file doesn't exist yet, or auth error), 
        # we can't do much automatically without credentials.
        # But we can try to reset if it's just empty.
        pass

def get_tasks():
    """Fetches all tasks from Google Sheets."""
    conn = get_connection()
    # ttl=0 to ensure we always get fresh data
    df = conn.read(ttl=0)
    
    # Ensure correct types
    if not df.empty:
        # Convert deadline to datetime/date if it's string
        if "deadline" in df.columns:
            df["deadline"] = pd.to_datetime(df["deadline"]).dt.date
        
        # Ensure ID is int if possible, or string. 
        # GSheets behavior: might coerce to float if they look like numbers.
        if "id" in df.columns:
             df["id"] = pd.to_numeric(df["id"], errors='coerce').fillna(0).astype(int)
             
        # Normalize boolean
        if "is_done" in df.columns:
             df["is_done"] = df["is_done"].astype(bool)

    return df

def add_task(task, priority, category, deadline):
    """Adds a new task."""
    conn = get_connection()
    df = conn.read(ttl=0)
    
    # Generate new ID
    if df.empty or "id" not in df.columns:
        new_id = 1
        # Re-create structure if missing
        df = pd.DataFrame(columns=COLUMNS)
    else:
        # cleaning ids
        pids = pd.to_numeric(df["id"], errors='coerce').fillna(0)
        new_id = int(pids.max()) + 1
        
    new_task = pd.DataFrame([{
        "id": new_id,
        "task": task,
        "priority": priority,
        "category": category,
        "deadline": deadline, # Date object
        "is_done": False,
        "created_at": datetime.now().isoformat()
    }])
    
    # Append
    updated_df = pd.concat([df, new_task], ignore_index=True)
    
    # Write back
    conn.update(data=updated_df)

def sync_changes(original_view_df, edited_view_df):
    """
    Syncs changes from a filtered view back to the main Sheet.
    original_view_df: The subset of data *before* user edits (e.g. active tasks).
    edited_view_df: The subset of data *after* user edits.
    """
    conn = get_connection()
    master_df = conn.read(ttl=0)
    
    if master_df.empty:
        return False

    # Ensure types for matching
    if "deadline" in master_df.columns:
         master_df["deadline"] = pd.to_datetime(master_df["deadline"]).dt.date
    if "id" in master_df.columns:
         master_df["id"] = pd.to_numeric(master_df["id"], errors='coerce').fillna(0).astype(int)
    
    # 1. Identify Deleted IDs
    # IDs present in original_view but missing in edited_view
    original_ids = set(original_view_df["id"])
    current_ids = set(edited_view_df["id"].dropna())
    deleted_ids = original_ids - current_ids
    
    # Remove deleted rows from Master DF
    if deleted_ids:
        master_df = master_df[~master_df["id"].isin(deleted_ids)]
        
    # 2. Apply Updates
    # For rows remaining in edited_view, update them in Master DF
    # We iterate edited_view_df and update corresponding row in master_df
    # Note: This is O(N*M) or O(N) depending on implementation. 
    # Since GSheets are small (hundreds of rows), iteration is fine.
    
    # To optimize: set index to ID
    master_df.set_index("id", inplace=True, drop=False)
    
    cols_to_update = ["task", "priority", "category", "deadline", "is_done"]
    
    changes_detected = False
    
    for _, row in edited_view_df.iterrows():
        # Check if row exists in master (it should, unless passed a new row which we don't handle here yet)
        if pd.notna(row['id']):
            row_id = int(row['id'])
            if row_id in master_df.index:
                # Update cols
                for col in cols_to_update:
                    if col in row and col in master_df.columns:
                        # Compare to avoid useless writes? 
                        # GSheets updates entire sheet usually, so fine to just assign.
                        master_df.at[row_id, col] = row[col]
                        changes_detected = True

    # Reset index
    master_df.reset_index(drop=True, inplace=True)
    
    # Write back
    # Only write if we detected deletions or assumed updates (st.data_editor already told us something changed)
    conn.update(data=master_df)
    return True
