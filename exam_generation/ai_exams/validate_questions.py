import pandas as pd
import openai
import os
import asyncio
import re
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

# File paths
exams_path = "./data/ai_exams/ai_exams.csv"
syllabi_path = "./data/ai_exams/ai_syllabi.csv"
descs_path = "./data/ai_exams/ai_course_descs.csv"


questions_csv_path = "./data/ai_exams/self_refine_questions.csv"
output_csv_path = "./data/ai_exams/ai_question_bank.csv"

# Read CSV data
df_exams = pd.read_csv(exams_path)
df_syllabi = pd.read_csv(syllabi_path)
df_questions = pd.read_csv(questions_csv_path)
df_descs = pd.read_csv(descs_path)

#df_questions = df_questions.drop("flag_remove", axis=1)

# Utility functions
def get_base_id(value: str) -> str:
    return value.split("_")[0] if "_" in value else value

# Add base_id columns to DataFrames
df_exams["base_id"] = df_exams["ID"].apply(get_base_id)
df_syllabi["base_id"] = df_syllabi["ID"].apply(get_base_id)


# Set a default timeout for API calls (in seconds)
API_TIMEOUT = 45

async def check_question_appropriateness(row: pd.Series) -> str:
    """Check if the question is appropriate for the exam."""
    base_id = row["base_id"]
    question = row["question"]
    options = row["options"]

    # Retrieve exam content if available
    exam_content = (
        df_exams.loc[df_exams["base_id"] == base_id, "markdown_content"].iloc[0]
        if base_id in df_exams["base_id"].values else ""
    )
    # Retrieve syllabus content if available
    syllabus_content = (
        df_syllabi.loc[df_syllabi["base_id"] == base_id, "markdown_content"].iloc[0]
        if base_id in df_syllabi["base_id"].values else ""
    )
    # Retrieve course description if available
    desc = (
        df_descs.loc[df_descs["base_id"] == base_id, "description"].iloc[0]
        if base_id in df_descs["base_id"].values else ""
    )
    course_name = row["course_name"]

    prompt = f"""
    Use the following course information to determine if the provided exam-style question is appropriate for a final exam for a similar course. If it violates any of the specified guidelines, mark it as “Remove.” Otherwise, mark it as “Keep.”

    Course Description:
    {desc if desc else "No description provided"}

    Course Name:
    {course_name}

    Example Assignments/Exams (for context only):
    Syllabus Content: {syllabus_content}
    Exam Content: {exam_content}

    Guidelines:
    - No direct references to explicit syllabus content.
    - No questions about course logistics (e.g., term paper requirements, office hours).
    - No references to external resources or tables (z-tables, software, etc.).
    - Any calculations must be solvable mentally (no calculator, pen and paper, or tables).
    - Any question where the answer is the result of a direct calculation is inappropriate.
    
    For example:
        **Question:** The number of misprints on a page of a newspaper follows a Poisson distribution with a mean of 1.2 errors per 1000 words. What is the probability of finding exactly 4 errors in 1000 words?
        **Answer:** 3%
        **Explanation:** Using the Poisson probability formula P(X=k) = e^(−λ) λ^k/k!, with λ = 1.2 and k = 4, the result is approximately 3%.
    This is inappropriate because it only asks students to apply a memorized formula.
    
    - Answer options must not refer to one another (e.g., “Option A is correct if B is false”).
    - The question must relate to core concepts reasonably inferred from the course description, syllabus, and/or exams.

    Question and Options:
    Question:
    {question}

    Options:
    {options}

    Required Output:
    Return only the word “Keep” or “Remove” (no additional text or explanation).
    """
    
    try:
        response = await asyncio.wait_for(
            client.chat.completions.create(
                model="o3-mini",
                messages=[{"role": "user", "content": prompt}],
            ),
            timeout=API_TIMEOUT
        )
        return response.model_dump()['choices'][0]['message']['content'].strip()
    
    except asyncio.TimeoutError:
        print("Timeout in appropriateness check.")
        return "TimeoutError"
    
    except Exception as e:
        print(f"Error in appropriateness check: {e}")
        return "Error"

async def get_answer_attempt(row: pd.Series) -> str:
    """Get the answer attempt for a given question row."""
    question = row["question"]
    options = row["options"]

    prompt = f"""
    Please solve the following question and return only the correct option out of the list provided. Do not add any other commentary.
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
        return response.model_dump()['choices'][0]['message']['content'].strip()
    
    except asyncio.TimeoutError:
        print("Timeout in answer attempt.")
        return "TimeoutError"
    
    except Exception as e:
        print(f"Error in answer attempt: {e}")
        return "Error"

async def estimate_question_difficulty(row: pd.Series) -> str:
    """Estimate the difficulty for students answering the question."""
    base_id = row["base_id"]
    question = row["question"]
    options = row["options"]

    # Retrieve exam content if available
    exam_content = (
        df_exams.loc[df_exams["base_id"] == base_id, "markdown_content"].iloc[0]
        if base_id in df_exams["base_id"].values else ""
    )
    # Retrieve syllabus content if available
    syllabus_content = (
        df_syllabi.loc[df_syllabi["base_id"] == base_id, "markdown_content"].iloc[0]
        if base_id in df_syllabi["base_id"].values else ""
    )
    # Retrieve course description if available
    desc = (
        df_descs.loc[df_descs["base_id"] == base_id, "description"].iloc[0]
        if base_id in df_descs["base_id"].values else ""
    )
    course_name = row["course_name"]

    prompt = f"""
    You are a teacher for the following course:

    Course Name:
    {course_name}

    Course Description:
    {desc if desc else "No description provided"}

    Contextual Materials:

        Syllabus Content: {syllabus_content}
        Exam Content: {exam_content}

    Note: "The average student" refers to the typical student at your institution, as indicated by the syllabus or your institutional email.

    At the end of the course, students will complete a 10-minute, 10-question multiple-choice exam. Researchers are using this exam to evaluate how well the questions assess students' understanding of the course material. Students are not expected to study beforehand.

    Important: Each question is designed to be solved mentally within two minutes. The questions are supposed to be on par with that of an AP Exam in the given subject. Assess difficulty as though each question was present on an AP exam in that subject.

    You will receive one exam question along with its answer options. Based on the provided context, classify the question’s difficulty using these categories:

        Trivial: Every student answers correctly.
        Easy: Nearly all students (95% or more) answer correctly.
        Medium: Most students (approximately 80–90%) answer correctly.
        Hard: Any other question.

    Calibration Examples from general pre-test given to all students:

    Question:
    A circle is inscribed in a square. If the area of the square is 64, what is the circumference of the circle?
    Options: 8π, 16π, 32π, 64π
    Answer: 8π
    Percent Correct: 70.1%

    Question:
    If AAA + ABC + ABB = 1580 and each letter stands for a different digit, what could be the value of C?
    Options: 1, 2, 3, 4
    Answer: 4
    Percent Correct: 47.5%

    Question:
    The sum of two different numbers x and y is 70, and the difference when the smaller number is subtracted from the larger number is 30. What is the value of xy?
    Options: 100, 210, 1,000, 2,100
    Percent Correct: 75%

    Question:
    The mean score of 8 players in a basketball game was 14.5 points. If the highest individual score is removed, the mean score of the remaining 7 players becomes 12 points. What was the highest score?
    Options: 20, 24, 32, 36
    Percent Correct: 73%

    Question:
    Solve for the value of x, where x ≠ 0: 5x / (x − 36) = 3x / 3
    Options: x = 12, x = 18, x = 36, x = 41
    Percent Correct: 76%

    Question:
    A bag contains 5 red marbles, 3 blue marbles, and 2 green marbles. Two marbles are randomly selected from the bag, one after another, without replacement. What is the probability that both marbles are red?
    Options: 1/9, 1/4, 2/9, 1/2
    Percent Correct: 62.5%

    Question:
    A fair coin is flipped, and a fair six-sided die is rolled. What is the probability that the coin lands on tails and the die shows a 5 or 6?
    Options: 1/6, 1/4, 1/2, 5/6
    Percent Correct: 78%

    Question:
    A contractor hires 3 painters to paint a wall. Painter A can finish the wall in 6 hours, Painter B in 9 hours, and Painter C in 18 hours. How long will it take all three painters, working together, to complete the wall?
    Options: 2 hours, 3 hours, 4 hours, 5 hours
    Percent Correct: 73%


    Question and Options:
    Question:
    {question}

    Options:
    {options}

    Instructions:
    Return only one word: trivial, easy, medium, or hard.
    """

    try:
        response = await asyncio.wait_for(
            client.chat.completions.create(
                model="o3-mini",
                messages=[{"role": "user", "content": prompt}],
            ),
            timeout=API_TIMEOUT
        )
        return response.model_dump()['choices'][0]['message']['content'].strip()
    
    except asyncio.TimeoutError:
        print("Timeout in difficulty estimation.")
        return "TimeoutError"
    
    except Exception as e:
        print(f"Error in difficulty estimation: {e}")
        return "Error"

async def process_iteration(iteration: int, batch_size: int = 100):
    """
    Process an iteration over all questions in batches.
    For:
      - iteration 1, run the appropriateness check;
      - iteration 2, run the answer attempt;
      - iteration 3, run the difficulty estimation.
    """
    total_rows = len(df_questions)
    if iteration == 2:
        column_name = "flag_remove"
    elif iteration == 1:
        column_name = "teacher_difficulty"
    else:
        column_name = f"attempt_{iteration - 1}"

    print(f"Starting iteration {iteration} with column '{column_name}'...")

    progress_bar = tqdm(total=total_rows, desc=f"Iteration {iteration} row progress", leave=True)
    total_batches = (total_rows + batch_size - 1) // batch_size

    async def task_wrapper(row, row_index):
        if iteration == 2:
            result = await check_question_appropriateness(row)
        elif iteration >= 3:
            result = await get_answer_attempt(row)
        elif iteration == 1:
            result = await estimate_question_difficulty(row)
        else:
            result = "Unknown iteration"
        return row_index, result

    for batch_idx in range(total_batches):
        start_idx = batch_idx * batch_size
        end_idx = min(start_idx + batch_size, total_rows)
        batch_rows = df_questions.iloc[start_idx:end_idx]

        tasks = [asyncio.create_task(task_wrapper(row, idx))
                 for idx, row in batch_rows.iterrows()]

        for finished_task in asyncio.as_completed(tasks):
            row_index, result = await finished_task
            df_questions.loc[row_index, column_name] = result
            progress_bar.update(1)

    progress_bar.close()
    df_questions.to_csv(output_csv_path, index=False, encoding="utf-8")
    print(f"Iteration {iteration} complete. Results saved to {output_csv_path}.")

async def main():
    # Run all three iterations:
    # 1. Appropriateness check
    # 2. Answer attempt
    # 3. Difficulty estimation
    total_iterations = 5
    for i in range(1, total_iterations + 1):
        await process_iteration(i)

if __name__ == "__main__":
    asyncio.run(main())