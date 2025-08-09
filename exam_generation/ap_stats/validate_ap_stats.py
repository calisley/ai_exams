import pandas as pd
import openai
import os
import asyncio
import json
from dotenv import load_dotenv
from tqdm import tqdm

# Load environment variables
load_dotenv()

# Initialize Azure OpenAI async client
client = openai.AsyncAzureOpenAI(
    azure_endpoint=os.getenv("AZURE_ENDPOINT_0"),
    api_key=os.getenv("AZURE_API_KEY_0"),
    api_version="2024-12-01-preview",
)

questions_csv_path = "./data/ap_stats/questions.csv"
output_csv_path = "./data/ap_stats/questions_validated.csv"

API_TIMEOUT = 300

# Function to assess difficulty separately
async def assess_difficulty(row: pd.Series) -> str:

    """
    Assess the difficulty level of a given exam question.

    Args:
        row (pd.Series): A pandas Series containing at least the fields "question_text" and "options".

    Returns:
        str: The difficulty level as determined by the model ("trivial", "easy", "medium", "hard"), 
             or an error string if assessment fails.
    """

    question = row["question_text"]
    options = row["options"]
    prompt = f"""
    You are an experienced exam author. Analyze the following exam-style question and its answer options,
    and provide a single word indicating the difficulty level for typical students (choose one of: trivial, easy, medium, or hard). 
    Return the result in JSON format like: {{"difficulty": "easy"}}.

    Question:
    {question}

    Options:
    {options}
    """ 

    try:
        response = await asyncio.wait_for(
            client.chat.completions.create(
                model="o3-mini",
                messages=[{"role": "user", "content": prompt}],
            ),
            timeout=API_TIMEOUT
        )
        result_text = response.model_dump()['choices'][0]['message']['content'].strip()
        result = json.loads(result_text)
        return result.get("difficulty", "")
    
    except asyncio.TimeoutError:
        print("Timeout in difficulty assessment.")
        return "TimeoutError"
    
    except Exception as e:
        print(f"Error in difficulty assessment: {e}")
        return "Error"

# Function to assess key concepts separately
async def assess_key_concepts(row: pd.Series) -> list:
    """
    Assess the key concepts covered by a given exam question.

    Args:
        row (pd.Series): A pandas Series containing at least the fields "question_text" and "options".
    
    Returns:
        list: A list of key concepts covered by the question, or an empty list if assessment fails.
    """

    question = row["question_text"]
    options = row["options"]

    prompt = f"""
    You are an experienced exam author. Analyze the following exam-style question and its answer options, 
    and list the key concepts covered by the question in an array (for example: ["p-values", "hypothesis testing"]). 
    Return the result in JSON format like: {{"key_concepts": ["concept1", "concept2"]}}.

    Question:
    {question}

    Options:
    {options}
    """

    try:
        response = await asyncio.wait_for(
            client.chat.completions.create(
                model="o3-mini",
                messages=[{"role": "user", "content": prompt}],
            ),
            timeout=API_TIMEOUT
        )
        result_text = response.model_dump()['choices'][0]['message']['content'].strip()
        result = json.loads(result_text)
        return result.get("key_concepts", [])
    
    except asyncio.TimeoutError:
        print("Timeout in key concepts assessment.")
        return []
    
    except Exception as e:
        print(f"Error in key concepts assessment: {e}")
        return []

# Function to assess the correct answer. We allow for multiple attempts.
async def assess_correct_answer(row: pd.Series, attempt_label: str) -> str:
    """
    Assess the correct answer to a given exam question.

    Args:
        row (pd.Series): A pandas Series containing at least the fields "question_text" and "options".
        attempt_label (str): A string indicating the attempt number (e.g., "correct_answer_1" or "correct_answer_2").
    
    Returns:
        str: The text of the correct answer, or "NO ANSWER" if none of the answers are correct.
    """
    question = row["question_text"]
    options = row["options"]
    prompt = f"""
    You are an experienced exam author. For the following exam-style question and its answer options, identify the correct answer. You should return the text of the correct answer, not the letter associated with that answer. This is {attempt_label}. Return the result in JSON format like: {{"{attempt_label}": "[Answer]"}}.
    IMPORTANT: Do not return A, B, C, D, etc... you should only return the text of the correct option, not the number that indicates that option.

    Further, if none of the answers are correct, return "NO ANSWER" instead. 

    Question:
    {question}

    Options:
    {options}
    """

    try:
        response = await asyncio.wait_for(
            client.chat.completions.create(
                model="o3-mini",
                reasoning_effort="high",
                messages=[{"role": "user", "content": prompt}],
            ),
            timeout=API_TIMEOUT
        )
        result_text = response.model_dump()['choices'][0]['message']['content'].strip()
        result = json.loads(result_text)
        return result.get(attempt_label, "")
    
    except asyncio.TimeoutError:
        print(f"Timeout in correct answer assessment for {attempt_label}.")
        return "TimeoutError"
    
    except Exception as e:
        print(f"Error in correct answer assessment for {attempt_label}: {e}")
        return "Error"

# Function to convert the question text into LaTeX formatting.
async def convert_to_latex(question: str) -> dict:
    """
    Convert the question text into LaTeX formatting.

    Args:
        question (str): The question text to convert.
    
    Returns:
        dict: A dictionary containing the "uses_latex" key and the "formatted_question" key.
    """
    prompt = f"""
    You are an expert text formatter. 
    Convert the following exam question text so that any mathematical expressions that would benefit in clarity 
    from LaTex representation are wrapped in <span class="katex"> ... </span>. Set uses_latex to true. 
    Return the result in JSON format with keys "uses_latex" and "formatted_question". Do not include any additional text.

    IMPORTANT! Do not otherwise alter the text content at all. The provided "Question:" is not part of the question. 
    Question:

    {question}
    """

    try:
        response = await asyncio.wait_for(
            client.chat.completions.create(
                model="o3-mini",
                messages=[{"role": "user", "content": prompt}],
            ),
            timeout=API_TIMEOUT
        )
        result_text = response.model_dump()['choices'][0]['message']['content'].strip()
        result = json.loads(result_text)
        return result
    
    except asyncio.TimeoutError:
        print("Timeout in LaTeX conversion.")
        return {"uses_latex": False, "formatted_question": question}
    
    except Exception as e:
        print(f"Error in LaTeX conversion: {e}")
        return {"uses_latex": False, "formatted_question": question}
# New function: convert the answer options into LaTeX formatting.
async def convert_options_to_latex(options: str) -> dict:
    """
    Convert the answer options into LaTeX formatting.

    Args:
        options (str): The answer options to convert.
    
    Returns:
        dict: A dictionary containing the "uses_latex" key and the "formatted_options" key.
    """
    prompt = f"""
    You are an expert text formatter.
    Convert the following exam answer options so that any mathematical expressions that would benefit 
    from LaTeX representation are wrapped in <span class="katex"> ... </span>. Additionally, remove any 
    answer letter markers such as (A), (B), (C), etc. Do not alter the rest of the text content.
    Return the result in JSON format with keys "formatted_options" and "uses_latex" 
    (which should be true if any conversion was applied). Do not include any additional text.

    Options:
    {options}
    """ 

    try:
        response = await asyncio.wait_for(
            client.chat.completions.create(
                model="o3-mini",
                messages=[{"role": "user", "content": prompt}],
            ),
            timeout=API_TIMEOUT
        )
        result_text = response.model_dump()['choices'][0]['message']['content'].strip()
        result = json.loads(result_text)
        return result
    
    except asyncio.TimeoutError:
        print("Timeout in options LaTeX conversion.")
        return {"uses_latex": False, "formatted_options": options}
    
    except Exception as e:
        print(f"Error in options LaTeX conversion: {e}")
        return {"uses_latex": False, "formatted_options": options}

# Main processing function
async def process_filtered_questions(batch_size: int = 100):
    """
    Process the filtered questions in batches.

    Args:
        batch_size (int): The number of questions to process in each batch.
    """
    # Read questions CSV into a DataFrame
    df_questions = pd.read_csv(questions_csv_path)

    # Remove questions with missing figures.
    df_filtered = df_questions[df_questions["missing_figure"] != True].copy()
    
    # Create new columns for the additional details.
    df_filtered["difficulty"] = ""
    df_filtered["key_concepts"] = None
    df_filtered["correct_answer_1"] = ""
    df_filtered["correct_answer_2"] = ""
    df_filtered["uses_latex"] = False
    df_filtered["question_text_latex"] = ""
    df_filtered["options_latex"] = ""
    
    total_rows = len(df_filtered)
    progress_bar = tqdm(total=total_rows, desc="Processing filtered questions", leave=True)
    
    total_batches = (total_rows + batch_size - 1) // batch_size
    
    async def task_wrapper(row, row_index):
        details = {}
        # Retrieve difficulty
        details["difficulty"] = await assess_difficulty(row)
        # Retrieve key concepts
        details["key_concepts"] = await assess_key_concepts(row)
        # Retrieve correct answers from two separate prompts
        details["correct_answer_1"] = await assess_correct_answer(row, "correct_answer_1")
        details["correct_answer_2"] = await assess_correct_answer(row, "correct_answer_2")
        # Convert the question text to LaTeX formatted version
        latex_result = await convert_to_latex(row["question_text"])
        details["uses_latex"] = latex_result.get("uses_latex", False)
        details["question_text_latex"] = latex_result.get("formatted_question", row["question_text"])
        # Convert the answer options to LaTeX formatted version and remove answer letters.
        options_result = await convert_options_to_latex(row["options"])
        details["options_latex"] = options_result.get("formatted_options", row["options"])
        return row_index, details

    for batch_idx in range(total_batches):
        start_idx = batch_idx * batch_size
        end_idx = min(start_idx + batch_size, total_rows)
        batch_rows = df_filtered.iloc[start_idx:end_idx]
        
        tasks = [asyncio.create_task(task_wrapper(row, idx))
                 for idx, row in batch_rows.iterrows()]

        for finished_task in asyncio.as_completed(tasks):
            row_index, details = await finished_task
            df_filtered.at[row_index, "difficulty"] = details.get("difficulty", "")
            df_filtered.at[row_index, "key_concepts"] = details.get("key_concepts", [])
            df_filtered.at[row_index, "correct_answer_1"] = details.get("correct_answer_1", "")
            df_filtered.at[row_index, "correct_answer_2"] = details.get("correct_answer_2", "")
            df_filtered.at[row_index, "uses_latex"] = details.get("uses_latex", False)
            # Update question text if LaTeX formatting was applied.
            if details.get("uses_latex", False):
                df_filtered.at[row_index, "question_text"] = details.get("question_text_latex", "")
            # Update answer options with LaTeX formatted text.
            df_filtered.at[row_index, "options"] = details.get("options_latex", "")
            progress_bar.update(1)
    
    progress_bar.close()
    df_filtered.to_csv(output_csv_path, index=False, encoding="utf-8")
    print(f"Processing complete. Results saved to {output_csv_path}.")

async def main():
    await process_filtered_questions()

if __name__ == "__main__":
    asyncio.run(main())