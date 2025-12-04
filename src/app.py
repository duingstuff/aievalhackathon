
import os
import streamlit as st
import json
import pandas as pd
from datetime import datetime
from typing import List, Dict, Any, Optional

# --- Configuration & Styling ---
def configure_page():
    st.set_page_config(
        page_title="AI Response Evaluator",
        page_icon="🤖",
        layout="wide"
    )

    st.markdown("""
    <style>
        .stApp { background-color: #f8f9fa; }
        .big-font { font-size: 24px !important; font-weight: bold; color: #2c3e50; }
        .answer-box {
            background-color: #ffffff;
            border-radius: 10px;
            padding: 15px;
            margin-bottom: 10px;
            border: 1px solid #e0e0e0;
            box-shadow: 0 1px 3px rgba(0,0,0,0.1);
            color: #000000;
        }
        .answer-box-selectable {
            cursor: pointer;
        }
        .selected { background-color: #e8f5e9; border: 2px solid #4caf50; }
        .unselected { background-color: #ffffff; border: 1px solid #e0e0e0; }
        .question-text { color: #000000; font-size: 16px; }
        .option-text { color: #000000; }
        .option-label { color: #000000; font-weight: bold; }

        /* Utility classes */
        .success-box {
            background-color: #e8f5e9;
            padding: 15px;
            border-radius: 5px;
            border-left: 5px solid #4caf50;
        }
        .summary-box {
            background-color: #f5f5f5;
            padding: 15px;
            border-radius: 5px;
            margin-top: 15px;
        }
        .header-text { color: #2e7d32; margin-top: 0; }
        .black-text { color: #000000; }
    </style>
    """, unsafe_allow_html=True)

# --- Data Handling ---
def load_data(file_path: str) -> List[Dict[str, Any]]:
    """Loads data from a JSONL file."""
    if not os.path.exists(file_path):
        st.error(f"File not found: {file_path}")
        return []

    data = []
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            for line_number, line in enumerate(f, 1):
                line = line.strip()
                if not line:
                    continue
                try:
                    data.append(json.loads(line))
                except json.JSONDecodeError:
                    st.warning(f"Skipping invalid JSON at line {line_number} in {file_path}")
    except Exception as e:
        st.error(f"Error reading file: {e}")
        return []

    return data

def save_evaluation(results: List[Dict[str, Any]], output_file: str):
    """Saves evaluation results to CSV and JSONL."""
    try:
        os.makedirs(os.path.dirname(output_file), exist_ok=True)

        # Save to CSV
        df = pd.DataFrame(results)
        df.to_csv(output_file, index=False)

        # Save to JSONL
        jsonl_file = output_file.rsplit('.', 1)[0] + '.jsonl'
        with open(jsonl_file, 'w', encoding='utf-8') as f:
            for result in results:
                f.write(json.dumps(result) + '\n')

    except Exception as e:
        st.error(f"Failed to save results: {e}")

# --- UI Components ---
def render_sidebar():
    st.sidebar.markdown("""
    <div style="background-color: #1976d2; padding: 10px; border-radius: 5px; margin-bottom: 20px;">
        <h2 style="color: white; margin: 0;">Configuration</h2>
    </div>
    """, unsafe_allow_html=True)

    with st.sidebar:
        data_file = st.text_input("Evaluation dataset path", "eval_dataset.jsonl")
        output_path = st.text_input("Output directory", "evaluation_results")
        evaluator_name = st.text_input("Evaluator Name", "Evaluator")

        # Store configuration in session state
        st.session_state.include_alternative = st.checkbox("Include alternative responses", True)

        if st.button("Load Data", key="load_data"):
            data = load_data(data_file)
            if data:
                st.session_state.data = data
                st.session_state.current_index = 0
                st.session_state.results = []
                st.session_state.timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                st.session_state.output_file = os.path.join(output_path, f"{evaluator_name}_{st.session_state.timestamp}.csv")
                st.session_state.selected_option = None
                st.success(f"Loaded {len(data)} items.")
            else:
                st.error("No data loaded.")

def render_question(current_item: Dict[str, Any], current_index: int, total_items: int):
    # Progress
    st.progress((current_index + 1) / total_items)
    st.markdown(f"<p style='text-align: center; color: #546e7a;'>Question {current_index + 1} of {total_items}</p>", unsafe_allow_html=True)

    # Question
    st.markdown(f'<p class="big-font">Question:</p>', unsafe_allow_html=True)
    st.markdown(f'<div class="answer-box question-text">{current_item.get("input", "")}</div>', unsafe_allow_html=True)

def get_options(current_item: Dict[str, Any], data: List[Dict[str, Any]], current_index: int, include_alternative: bool):
    options = [{"label": "A", "response": current_item.get("output", "")}]

    if include_alternative and len(data) > 1:
        # Simple logic for alternative: next item's output.
        # In production, this should likely be smarter or pre-computed.
        alt_index = (current_index + 1) % len(data)
        alt_response = data[alt_index].get("output", "")
        options.append({"label": "B", "response": alt_response})

    return options

def render_options(options: List[Dict[str, str]]):
    st.markdown(f'<p class="big-font">Select the best answer:</p>', unsafe_allow_html=True)

    cols = st.columns(len(options))

    for i, option in enumerate(options):
        with cols[i]:
            key = f"option_{option['label']}_{st.session_state.current_index}"
            is_selected = st.session_state.selected_option == option["label"]
            selected_class = "selected" if is_selected else "unselected"

            if st.button(
                f"Option {option['label']}",
                key=key,
                use_container_width=True
            ):
                st.session_state.selected_option = option["label"]
                st.rerun()

            st.markdown(
                f'<div class="answer-box answer-box-selectable {selected_class}"><span class="option-label">Option {option["label"]}:</span><br><span class="option-text">{option["response"]}</span></div>',
                unsafe_allow_html=True
            )

def save_current_result(current_item: Dict[str, Any], options: List[Dict[str, str]], comments: str):
    selected_option_data = next((opt for opt in options if opt["label"] == st.session_state.selected_option), None)

    # "is_correct" logic is naive here (matches ground truth).
    # Adjust if "ground_truth" is not the only correct answer.
    ground_truth = current_item.get("output", "")
    is_correct = False
    if selected_option_data:
        is_correct = (selected_option_data["response"] == ground_truth)

    result = {
        "question_index": st.session_state.current_index,
        "question": current_item.get("input", ""),
        "ground_truth": ground_truth,
        "selected_option": st.session_state.selected_option,
        "selected_response": selected_option_data["response"] if selected_option_data else "",
        "is_correct": is_correct,
        "comments": comments,
        "timestamp": datetime.now().isoformat()
    }

    # Update or append result
    # We will just append for now to keep log history.
    st.session_state.results.append(result)
    save_evaluation(st.session_state.results, st.session_state.output_file)
    return True

# --- Main Application ---
def main():
    configure_page()
    render_sidebar()

    # Header
    st.markdown("""
    <h1 style="color: #1976d2; text-align: center; margin-bottom: 30px;">Human-in-the-Loop: AI Response Evaluator</h1>
    """, unsafe_allow_html=True)

    if 'data' not in st.session_state or not st.session_state.data:
        st.info("👈 Please configure the evaluation settings and load data from the sidebar.")
        return

    # Helper variables
    data = st.session_state.data
    current_index = st.session_state.current_index
    current_item = data[current_index]

    render_question(current_item, current_index, len(data))

    # Options
    # Use include_alternative from session_state
    include_alternative = st.session_state.get('include_alternative', True)

    options = get_options(current_item, data, current_index, include_alternative=include_alternative)
    render_options(options)

    # Comments
    comments = st.text_area("Additional comments (optional)")

    # Navigation
    col1, col2, col3 = st.columns([1, 1, 1])

    with col1:
        if st.button("Previous", disabled=current_index == 0):
            st.session_state.selected_option = None
            st.session_state.current_index -= 1
            st.rerun()

    with col2:
        if st.button("Save & Finish"):
            if st.session_state.selected_option is None:
                st.error("Please select an option before saving")
            else:
                save_current_result(current_item, options, comments)

                # Success Message
                st.markdown(f"""
                <div class="success-box">
                    <h3 class="header-text">Evaluation Saved!</h3>
                    <p class="black-text">Results saved to: {st.session_state.output_file}</p>
                </div>
                """, unsafe_allow_html=True)

                # Summary
                correct_count = sum(1 for r in st.session_state.results if r["is_correct"])
                total_evaluated = len(st.session_state.results)

                st.markdown(f"""
                <div class="summary-box">
                    <h3 class="black-text" style="margin-top:0;">Evaluation Summary</h3>
                    <p class="black-text">Total questions evaluated: {total_evaluated}</p>
                    <p class="black-text">Correct selections: {correct_count} ({correct_count/total_evaluated*100:.1f}%)</p>
                </div>
                """, unsafe_allow_html=True)

    with col3:
        if st.button("Next", disabled=current_index == len(data) - 1):
            if st.session_state.selected_option is None:
                st.error("Please select an option before proceeding")
            else:
                save_current_result(current_item, options, comments)
                st.session_state.selected_option = None
                st.session_state.current_index += 1
                st.rerun()

if __name__ == "__main__":
    main()
