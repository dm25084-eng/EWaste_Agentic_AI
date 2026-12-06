
import json
import time
from datetime import datetime
from pathlib import Path

import pandas as pd

from llm.llm_manager import LLMManager


# --------------------------------------------------
# 1. PROJECT PATHS AND SETTINGS
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parent.parent

OUTPUT_ROOT = PROJECT_ROOT / "data" / "model_outputs"

RESULT_FOLDER = OUTPUT_ROOT / "agentic_orchestration"
RESULT_FOLDER.mkdir(parents=True, exist_ok=True)

PROVIDERS = ["gemini", "groq", "ollama"]

MAX_RETRIES = 3

# Limit the amount of data sent to each LLM.
MAX_ROWS_PER_SHEET = 5
MAX_COLUMNS_PER_SHEET = 10
MAX_SHEETS_PER_WORKBOOK = 4


# --------------------------------------------------
# 2. FIND LATEST OUTPUT FILE
# --------------------------------------------------

def find_latest_file(folder, patterns):
    """
    Finds the latest matching file inside a folder.
    """

    folder_path = OUTPUT_ROOT / folder

    if not folder_path.exists():
        return None

    matching_files = []

    for pattern in patterns:
        matching_files.extend(folder_path.rglob(pattern))

    matching_files = [
        file for file in matching_files
        if file.is_file() and not file.name.startswith("~$")
    ]

    if not matching_files:
        return None

    return max(matching_files, key=lambda file: file.stat().st_mtime)


# --------------------------------------------------
# 3. LOAD AGENT OUTPUTS
# --------------------------------------------------

def load_json_file(file_path):
    with open(file_path, "r", encoding="utf-8") as file:
        return json.load(file)


def load_csv_file(file_path):
    df = pd.read_csv(file_path)
    return df


def load_excel_file(file_path):
    """
    Reads all worksheets from an Excel workbook.
    """

    sheets = pd.read_excel(
        file_path,
        sheet_name=None
    )

    return sheets


def load_agent_output(folder, patterns):
    """
    Loads the latest available output file for an agent.
    """

    file_path = find_latest_file(folder, patterns)

    if file_path is None:
        print(f"  NOT AVAILABLE: {folder}")
        return {
            "status": "NOT AVAILABLE",
            "data": None
        }

    try:
        suffix = file_path.suffix.lower()

        if suffix == ".json":
            data = load_json_file(file_path)

        elif suffix == ".csv":
            data = load_csv_file(file_path)

        elif suffix in [".xlsx", ".xls"]:
            data = load_excel_file(file_path)

        else:
            print(f"  UNSUPPORTED FILE: {file_path.name}")
            return {
                "status": "UNSUPPORTED",
                "data": None
            }

        print(f"  AVAILABLE: {folder} -> {file_path.name}")

        return {
            "status": "AVAILABLE",
            "file": str(file_path.relative_to(PROJECT_ROOT)),
            "data": data
        }

    except Exception as error:
        print(f"  ERROR loading {folder}: {error}")

        return {
            "status": "ERROR",
            "error": str(error),
            "data": None
        }


# --------------------------------------------------
# 4. LOAD ALL FIVE AGENT OUTPUTS
# --------------------------------------------------

def load_all_agent_outputs():

    print("\n" + "=" * 65)
    print("LOADING AGENT OUTPUTS")
    print("=" * 65)

    agent_outputs = {}

    agent_config = {
        "inventory_monitoring": (
            "inventory_monitoring",
            ["*.xlsx", "*.csv", "*.json"]
        ),

        "collection_planning": (
            "collection_planning",
            ["*.xlsx", "*.csv", "*.json"]
        ),

        "recycler_allocation": (
            "recycler_allocation",
            ["*.xlsx", "*.csv", "*.json"]
        ),

        "transport_planning": (
            "transport_planning",
            ["*.xlsx", "*.csv", "*.json"]
        ),

        "compliance_approval": (
            "compliance_approval",
            ["*.xlsx", "*.csv", "*.json"]
        )
    }

    for agent_name, (folder, patterns) in agent_config.items():

        agent_outputs[agent_name] = load_agent_output(
            folder,
            patterns
        )

    return agent_outputs


# --------------------------------------------------
# 5. COMPACT DATA FOR LLM INPUT
# --------------------------------------------------

def compact_dataframe(df):
    """
    Keeps a limited number of rows and columns.
    """

    if df is None or df.empty:
        return {
            "row_count": 0,
            "columns": [],
            "records": []
        }

    compact_df = df.iloc[
        :MAX_ROWS_PER_SHEET,
        :MAX_COLUMNS_PER_SHEET
    ]

    compact_df = compact_df.astype(object).where(
        pd.notna(compact_df),
        None
    )

    return {
        "total_rows": int(len(df)),
        "columns_included": list(compact_df.columns),
        "records": compact_df.to_dict(orient="records")
    }


def compact_agent_data(agent_data):
    """
    Converts agent output into a smaller JSON-compatible structure.
    """

    if agent_data["status"] != "AVAILABLE":
        return {
            "status": agent_data["status"],
            "error": agent_data.get("error")
        }

    data = agent_data["data"]

    if isinstance(data, pd.DataFrame):
        return compact_dataframe(data)

    if isinstance(data, dict):

        # Excel workbook containing multiple worksheets.
        if data and all(
            isinstance(value, pd.DataFrame)
            for value in data.values()
        ):

            compact_sheets = {}

            for index, (sheet_name, df) in enumerate(data.items()):

                if index >= MAX_SHEETS_PER_WORKBOOK:
                    break

                compact_sheets[sheet_name] = compact_dataframe(df)

            return {
                "workbook_sheets_included": list(compact_sheets.keys()),
                "sheets": compact_sheets,
                "total_sheets": len(data)
            }

        return data

    if isinstance(data, list):
        return data[:10]

    return str(data)


def compact_operational_data(agent_outputs):

    compact_data = {}

    for agent_name, agent_data in agent_outputs.items():

        compact_data[agent_name] = {
            "source_file": agent_data.get("file"),
            "data": compact_agent_data(agent_data)
        }

    return compact_data


# --------------------------------------------------
# 6. SYSTEM PROMPT
# --------------------------------------------------

SYSTEM_PROMPT = """
You are an AI operations analyst supporting an e-waste
reverse logistics and recycling network in Tamil Nadu, India.

You are analysing outputs from five Python-based agents:

1. Inventory Monitoring Agent
2. Collection Planning Agent
3. Recycler Allocation Agent
4. Transport Planning Agent
5. Compliance Approval Agent

IMPORTANT RULES:

1. Analyse only the information provided in the input.
2. Do not invent operational figures, capacities, distances or costs.
3. Clearly distinguish simulated data from verified public data.
4. Treat simulated recycler capacity and transport information
   as illustrative, not as real operational information.
5. Identify inventory capacity breaches and collection priorities.
6. Evaluate recycler allocation and transport proposals.
7. Pay particular attention to compliance restrictions.
8. If recycler authorisation is unverified, dispatch must remain blocked.
9. Do not approve dispatch or override compliance decisions.
10. Human manager approval is mandatory.

Provide the analysis using the following structure:

A. Overall Operational Assessment

B. Inventory Monitoring Findings

C. Collection Planning Assessment

D. Recycler Allocation Assessment

E. Transport Planning Assessment

F. Compliance and Approval Findings

G. Operational Risks

H. Recommended Managerial Actions

I. Final Decision

The final decision must clearly state whether dispatch is authorised
or blocked based on the supplied compliance information.

Do not treat an AI recommendation as an approved operational action.
"""


# --------------------------------------------------
# 7. USER PROMPT
# --------------------------------------------------

def build_user_prompt(compact_data):

    json_data = json.dumps(
        compact_data,
        indent=2,
        ensure_ascii=False,
        default=str
    )

    prompt = f"""
Analyse the following operational outputs from the
E-Waste Agentic AI reverse logistics system.

The information is drawn from five Python agents.

Some operational records are simulated for academic modelling.
Do not present simulated information as actual field data.

AGENT OUTPUTS:

{json_data}

Prepare a structured operational assessment using the
sections specified in your system instructions.

Check numerical consistency wherever the supplied data
allows you to do so.

If a figure cannot be verified from the supplied information,
state that limitation instead of estimating it.
"""

    return prompt


# --------------------------------------------------
# 8. RUN LLM WITH RETRY
# --------------------------------------------------

def run_llm_analysis(manager, provider, system_prompt, user_prompt):

    print("\n" + "-" * 55)
    print(f"Running provider: {provider.upper()}")
    print("-" * 55)

    attempts = 0

    while attempts < MAX_RETRIES:

        attempts += 1

        try:

            start_time = time.time()

            result = manager.generate(
                provider=provider,
                system_prompt=system_prompt,
                user_prompt=user_prompt
            )

            execution_time = round(
                time.time() - start_time,
                2
            )

            # Preserve the response returned by LLMManager.
            if isinstance(result, dict):
                result = result.copy()
                result["attempts"] = attempts

                if "execution_time" not in result:
                    result["execution_time"] = execution_time

                if result.get("success"):
                    print(f"SUCCESS: {provider.upper()}")
                    print(f"Execution time: {execution_time} seconds")
                    print(f"Attempts: {attempts}")
                    return result

                error_message = str(result.get("error", ""))

            else:
                result = {
                    "provider": provider,
                    "success": True,
                    "response": str(result),
                    "execution_time": execution_time,
                    "attempts": attempts
                }

                print(f"SUCCESS: {provider.upper()}")
                print(f"Execution time: {execution_time} seconds")

                return result

            # Retry only temporary provider errors.
            temporary_errors = [
                "503",
                "429",
                "UNAVAILABLE",
                "RESOURCE_EXHAUSTED",
                "overloaded",
                "temporarily unavailable"
            ]

            is_temporary = any(
                error.lower() in error_message.lower()
                for error in temporary_errors
            )

            if is_temporary and attempts < MAX_RETRIES:

                wait_time = 5 * attempts

                print(
                    f"Temporary error. Retrying in "
                    f"{wait_time} seconds..."
                )

                time.sleep(wait_time)
                continue

            result["attempts"] = attempts

            print(f"FAILED: {provider.upper()}")
            print(f"Error: {error_message}")

            return result

        except Exception as error:

            error_message = str(error)

            temporary_errors = [
                "503",
                "429",
                "UNAVAILABLE",
                "RESOURCE_EXHAUSTED",
                "overloaded",
                "temporarily unavailable"
            ]

            is_temporary = any(
                item.lower() in error_message.lower()
                for item in temporary_errors
            )

            if is_temporary and attempts < MAX_RETRIES:

                wait_time = 5 * attempts

                print(
                    f"Temporary error: {error_message}"
                )

                print(
                    f"Retrying in {wait_time} seconds..."
                )

                time.sleep(wait_time)
                continue

            print(f"FAILED: {provider.upper()}")
            print(f"Error: {error_message}")

            return {
                "provider": provider,
                "success": False,
                "response": None,
                "error": error_message,
                "attempts": attempts
            }

    return {
        "provider": provider,
        "success": False,
        "error": "Maximum retry attempts reached",
        "attempts": attempts
    }


# --------------------------------------------------
# 9. SAVE ORCHESTRATION RESULTS
# --------------------------------------------------

def save_results(results):

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    output_file = (
        RESULT_FOLDER /
        f"Agentic_Analysis_{timestamp}.json"
    )

    with open(
        output_file,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            results,
            file,
            indent=4,
            ensure_ascii=False,
            default=str
        )

    print("\n" + "=" * 65)
    print("RESULTS SAVED")
    print("=" * 65)

    print(output_file)

    return output_file


# --------------------------------------------------
# 10. MAIN ORCHESTRATION
# --------------------------------------------------

def main():

    print("\n")
    print("=" * 65)
    print("E-WASTE AGENTIC AI ORCHESTRATION")
    print("=" * 65)

    print("Project:", PROJECT_ROOT)

    # Step 1: Load agent outputs.
    agent_outputs = load_all_agent_outputs()

    # Step 2: Check agent availability.
    available_agents = [
        name
        for name, output in agent_outputs.items()
        if output["status"] == "AVAILABLE"
    ]

    unavailable_agents = [
        name
        for name, output in agent_outputs.items()
        if output["status"] != "AVAILABLE"
    ]

    print("\n" + "=" * 65)
    print("AGENT AVAILABILITY")
    print("=" * 65)

    print(
        f"Available agents: "
        f"{len(available_agents)}/5"
    )

    for name in available_agents:
        print(f"  AVAILABLE: {name}")

    for name in unavailable_agents:
        print(f"  NOT AVAILABLE: {name}")

    if not available_agents:
        print("\nNo agent outputs are available. Stopping.")
        return

    # Step 3: Compact the input.
    compact_data = compact_operational_data(agent_outputs)

    # Step 4: Build the prompt.
    user_prompt = build_user_prompt(compact_data)

    print("\n" + "=" * 65)
    print("LLM INPUT")
    print("=" * 65)

    print(f"Prompt characters: {len(user_prompt):,}")
    print(
        "Input is compacted to reduce token usage "
        "and provider request limits."
    )

    # Step 5: Initialise the LLM manager.
    manager = LLMManager()

    # Step 6: Run each provider.
    llm_results = {}

    for provider in PROVIDERS:

        result = run_llm_analysis(
            manager=manager,
            provider=provider,
            system_prompt=SYSTEM_PROMPT,
            user_prompt=user_prompt
        )

        llm_results[provider] = result

    # Step 7: Prepare final output.
    final_results = {

        "project": (
            "Multi-LLM Agentic AI for E-Waste "
            "Reverse Logistics and Recycling "
            "Network Management in India"
        ),

        "execution_timestamp": datetime.now().isoformat(),

        "agent_availability": {
            "available": available_agents,
            "unavailable": unavailable_agents,
            "total_agents": 5
        },

        "input_details": {
            "prompt_characters": len(user_prompt),
            "max_rows_per_sheet": MAX_ROWS_PER_SHEET,
            "max_columns_per_sheet": MAX_COLUMNS_PER_SHEET,
            "max_sheets_per_workbook": MAX_SHEETS_PER_WORKBOOK
        },

        "llm_results": llm_results,

        "important_notice": (
            "LLM outputs are advisory. Simulated operational "
            "data must not be treated as verified field data. "
            "No dispatch is authorised by this orchestration. "
            "Human approval and compliance verification are required."
        )
    }

    # Step 8: Save results.
    output_file = save_results(final_results)

    # Step 9: Display provider summary.
    print("\n" + "=" * 65)
    print("MULTI-LLM EXECUTION SUMMARY")
    print("=" * 65)

    for provider, result in llm_results.items():

        status = (
            "SUCCESS"
            if result.get("success")
            else "FAILED"
        )

        execution_time = result.get(
            "execution_time",
            "N/A"
        )

        print(
            f"{provider.upper():10} | "
            f"{status:8} | "
            f"Time: {execution_time}"
        )

    print("\nOrchestration completed.")
    print(f"Output file: {output_file}")


# --------------------------------------------------
# 11. EXECUTION
# --------------------------------------------------

if __name__ == "__main__":
    main()
