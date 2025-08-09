import os
import json
import openai
import asyncio
import pandas as pd
import re
from tqdm import tqdm
from dotenv import load_dotenv

###############################################################################
# 0. Load Environment & Configure Client
###############################################################################
load_dotenv()

# If using Azure OpenAI
client = openai.AsyncAzureOpenAI(
    azure_endpoint=os.getenv("AZURE_ENDPOINT_0"),
    api_key=os.getenv("AZURE_API_KEY_0"),
    api_version="2024-12-01-preview",
)

###############################################################################
# 1. Load Data (Exams, Syllabi, Course Descriptions, etc.) & Merge
###############################################################################
exams_path = "./data/ai_exams/ai_exams.csv"
syllabi_path = "./data/ai_exams/ai_syllabi.csv"
course_descriptions = "./data/ai_exams/ai_course_descs.csv"

df_exams = pd.read_csv(exams_path)
df_syllabi = pd.read_csv(syllabi_path)
df_descs = pd.read_csv(course_descriptions)

def get_base_id(value: str) -> str:
    return value.split("_")[0] if "_" in value else value

df_exams["base_id"] = df_exams["ID"].apply(get_base_id)
df_syllabi["base_id"] = df_syllabi["ID"].apply(get_base_id)
df_descs["base_id"] = df_descs["base_id"].apply(str)

df_syllabi = pd.merge(
    df_syllabi,
    df_descs,
    on="base_id",
    how="left"
)

def extract_course_name(text: str) -> str:
    match = re.search(r"_(.*?)_", text)
    return match.group(1) if match else "Unknown Course"

###############################################################################
# 3. Prompt Construction
###############################################################################
def build_generator_prompt(course_info, good_exs, bad_exs):
    """
    Build a prompt for generating ONE question.
    - Includes all good examples
    - Includes up to 5 bad examples
    """
    good_ex_str = "\n".join(
        [
            f"""
            GOOD EXAMPLE #{i+1}:
            QUESTION: {ex['question']}
            OPTIONS: {ex['options']}
            JUDGE DECISION: KEEP
            """
            for i, ex in enumerate(good_exs)
        ]
    )

    bad_ex_str = "\n".join(
        [
            f"""
            BAD EXAMPLE #{i+1}:
            QUESTION: {ex['question']}
            OPTIONS: {ex['options']}
            JUDGE DECISION: REMOVE
            """
            for i, ex in enumerate(bad_exs)
        ]
    )

    few_shot_block = f"""
        EXAMPLES OF PAST QUESTIONS (FEW-SHOT CONTEXT):
        {good_ex_str}

        {bad_ex_str}
        """

    # Main instructions — adapt as needed
    instructions = f"""
    You have the following course information:
    {course_info}

    Generate EXACTLY ONE multiple-choice question in JSON format, with these fields:
    - question
    - options (an array of exactly four answer strings)
    - answer (the correct option text exactly)
    - explanation
    - relevant_courses
    - difficulty (1-10)
    - key_concepts (list of strings)
    - question_type
    - quality (1-10)

    Guidelines:
    - The question must be mentally solvable in <5 minutes.
    - No direct references to external data or prior questions.
    - Must be non-trivial: no purely formula-plugging or trivial difficulty.
    - Return ONLY the JSON (no extra text).
    - Do NOT generate a question that covers concepts already touched on in prior questions.
    - Only use the provided materials as background for what concepts are covered in the course. Do not base your questions explicitly off of course materials. 
        Importantly, do NOT ask questions about concepts that are not in the course materials. Do NOT infer concepts, only use what is presented in the materials. 

    In general, question generation should follow the following guidelines:

    1. Difficulty and Conceptual Depth:
            - Multi-Step Reasoning: Questions should require several steps of reasoning or combine two or more concepts. For example, a question might ask students to analyze a scenario by connecting multiple theoretical ideas.
            - Subtle Distractors: Create answer options that are closely related conceptually, with subtle differences, so that common misconceptions or partial understandings can lead to selecting an incorrect option.
            - Conceptual Integration: Ensure that some questions merge multiple key topics or concepts from the course, challenging students to synthesize information rather than apply a single formula or idea.
            - Non-Routine Scenarios: Include some problems with novel or less typical settings. This could involve re-framing standard problems in a new context or adding an extra layer of complexity to the scenario.
            - Emphasis on Deep Understanding: Questions should assess not only procedural skill but also the implications and reasoning behind the concepts.

    2. Content Coverage and Difficulty Distribution:
            - Cover all major topics from the course (course name, description, syllabus, and/or exam).
            - In case of any mismatch between the course description/syllabus and exam content, default to using the course name and description.
            - Ensure each question assesses a unique concept.
            - The overall set should be challenging with an average student scoring around 50%.
            - Difficulty distrubution. Generate questions that would be seen as medium difficulty in an AP exam of for the given course. Example questions for Statistics are provided below.

    
    Calibration Examples from a Statistics Course:

    Question 1 (Difficulty: medium)
    For a sample of 42 rabbits, the mean weight is 5 pounds and the standard deviation of weights is 3 pounds. Which of the following is most likely true about the weights for the rabbits in this sample?
    Options:
    – The distribution of weights is approximately normal because the sample size is 42, and therefore the central limit theorem applies.
    – The distribution of weights is approximately normal because the standard deviation is less than the mean.
    – The distribution of weights is skewed to the right because the least possible weight is within 2 standard deviations of the mean.
    – The distribution of weights is skewed to the left because the least possible weight is within 2 standard deviations of the mean.
    – The distribution of weights has a median that is greater than the mean.

    Question 2 (Difficulty: medium)
    When conducting a large sample test of H₀: p = p₀ for a single proportion, 
    the test statistic is z = (p̂ - p₀) / √(p₀(1-p₀)/n), where p̂ is the sample proportion. 
    Which of the following best explains the justification for the denominator of this test statistic?
    Options:
    – The standard deviation of p̂ is known when the null hypothesis is true.
    – The standard deviation of p̂ is known when the alternative hypothesis is true.
    – The sample size is large and therefore the standard deviation of p₀ is approximated well.
    – The standard deviation of p₀ is known when the null hypothesis is true.
    – The standard deviation of p₀ is known when the alternative hypothesis is true.

    Question 3 (Difficulty: medium)
    A large-sample 98 percent confidence interval for the proportion of hotel reservations 
    that are canceled on the intended arrival day is (0.048, 0.112). 
    What is the point estimate for the proportion of hotel reservations that 
    are canceled on the intended arrival day from which this interval was constructed?
    Options:
    – 0.032
    – 0.064
    – 0.080
    – 0.160
    – It cannot be determined from the information given.

    Question 4 (Difficulty: medium)
    A randomized experiment was performed to determine whether two fertilizers, A and B, give different yields of tomatoes. 
    A total of 33 tomato plants were grown; 16 using fertilizer A, and 17 using fertilizer B. 
    The results are: 
    Fertilizer A – average = 19.54, std dev = 3.68, n = 16; 
    Fertilizer B – average = 23.39, std dev = 4.93, n = 17. 
    Which of the following statements best describes the conclusion?
    Options:
    – There is no statistical evidence of difference (p > 0.15).
    – There is borderline significance (0.10 < p < 0.15).
    – There is significant difference (0.05 < p < 0.10).
    – There is significant difference (0.01 < p < 0.05).
    – There is significant difference (p < 0.01).

    Question 5 (Difficulty: medium)
    A physician believes the exercise habits of East Coast adults are different from West Coast adults. 
    To study this, she gathers information on the number of hours of exercise per week 
    from a random sample of East Coast adults and a random sample of West Coast adults. 
    Which of the following might be an appropriate null hypothesis?
    Options:
    – The average number of hours of exercise per week for East Coast adults 
    is different from the average for West Coast adults.
    – The average number of hours of exercise per week for East Coast adults 
    is the same as the average for West Coast adults.
    – The average number of hours of exercise per week for East Coast adults 
    is greater than that for West Coast adults.
    – The average number of hours of exercise per week for East Coast adults 
    is less than that for West Coast adults.
    – The probability is 0.5 that an East Coast adult and a West Coast adult 
    exercise an equal number of hours per week.

    {few_shot_block}
    """

    return instructions.strip()

###############################################################################
# 4. Generator Function
###############################################################################
async def generate_single_question(course_info, good_exs, bad_exs):

    prompt = build_generator_prompt(course_info, good_exs, bad_exs)
    
    try:
        response = await client.chat.completions.create(
            model="o3-mini",
            messages=[{"role": "user", "content": prompt}],
        )
        return response.model_dump()['choices'][0]['message']['content'].strip()
    
    except Exception as e:
        print(f"Error during generation: {e}")
        return None
    
async def judge_question(question_dict, course_info, good_exs, bad_exs):
    """
    Decide whether to "Keep" or "Remove" a proposed question.
    Uses your AP Stats exam calibration examples + guidelines + 
    a few-shot block of good/bad examples from this generation run.
    """
    question = question_dict.get("question", "")
    options = question_dict.get("options", [])

    # We'll embed a *few* of our GOOD and BAD examples so the LLM can see 
    # how we decided in the past. Limit to keep the prompt smaller.
    max_bad = 5

    good_ex_str = "\n".join(
        [
            f"""
            GOOD EXAMPLE #{i+1}:
            QUESTION: {ex['question']}
            OPTIONS: {ex['options']}
            DECISION: KEEP
            """
            for i, ex in enumerate(good_exs)
        ]
    )

    bad_ex_str = "\n".join(
        [
            f"""
            BAD EXAMPLE #{i+1}:
            QUESTION: {ex['question']}
            OPTIONS: {ex['options']}
            DECISION: REMOVE
            """
            for i, ex in enumerate(bad_exs[-max_bad:])
        ]
    )

    few_shot_block = f"""
        PAST JUDGE DECISIONS:
        {good_ex_str}

        {bad_ex_str}
        """

    # Incorporate your original AP Stats examples and guidelines here:
    judge_prompt = f"""
    You are judging proposed exam questions for a course. We have this course info:
    {course_info}

    Below are some previously judged examples (few-shot context):

    {few_shot_block}

    Here is the proposed question:
    Q: {question}
    Options: {options}

    Appropriateness guidelines:

    - No direct references to explicit syllabus content. 
        (e.g. "Which statistical topic is NOT explicitly emphasized in the STAT 1: Introduction to Statistics course based on the syllabus description?")
    - No questions about course logistics (term paper requirements, office hours).
    - No references to external resources or tables (z-tables, software, etc.).
    - Any calculations must be solvable mentally (no calculator, pen and paper, or tables).
    - Any question that is purely formula-plugging or trivial is inappropriate.
    - Answer options must not refer to one another (e.g. “Option A is correct if B is false”).
    - The question must relate to core concepts reasonably inferred from the course description, syllabus, and/or exams.
        - You should be very strict about this. If a concept does not appear in the provided materials, we should NEVER have an exam question about it.

    Appropriateness example:

    **Question:** The number of misprints on a page of a newspaper follows a Poisson distribution 
    with a mean of 1.2 errors per 1000 words. What is the probability of finding exactly 4 errors in 1000 words?

    This is inappropriate because it only asks students to apply a memorized formula.
    
    Calibration Examples from a Statistics Course:

    Question 1 (Difficulty: medium)
    For a sample of 42 rabbits, the mean weight is 5 pounds and the standard deviation of weights is 3 pounds. Which of the following is most likely true about the weights for the rabbits in this sample?
    Options:
    – The distribution of weights is approximately normal because the sample size is 42, and therefore the central limit theorem applies.
    – The distribution of weights is approximately normal because the standard deviation is less than the mean.
    – The distribution of weights is skewed to the right because the least possible weight is within 2 standard deviations of the mean.
    – The distribution of weights is skewed to the left because the least possible weight is within 2 standard deviations of the mean.
    – The distribution of weights has a median that is greater than the mean.

    Question 2 (Difficulty: medium)
    When conducting a large sample test of H₀: p = p₀ for a single proportion, 
    the test statistic is z = (p̂ - p₀) / √(p₀(1-p₀)/n), where p̂ is the sample proportion. 
    Which of the following best explains the justification for the denominator of this test statistic?
    Options:
    – The standard deviation of p̂ is known when the null hypothesis is true.
    – The standard deviation of p̂ is known when the alternative hypothesis is true.
    – The sample size is large and therefore the standard deviation of p₀ is approximated well.
    – The standard deviation of p₀ is known when the null hypothesis is true.
    – The standard deviation of p₀ is known when the alternative hypothesis is true.

    Question 3 (Difficulty: medium)
    A large-sample 98 percent confidence interval for the proportion of hotel reservations 
    that are canceled on the intended arrival day is (0.048, 0.112). 
    What is the point estimate for the proportion of hotel reservations that 
    are canceled on the intended arrival day from which this interval was constructed?
    Options:
    – 0.032
    – 0.064
    – 0.080
    – 0.160
    – It cannot be determined from the information given.

    Question 4 (Difficulty: medium)
    A randomized experiment was performed to determine whether two fertilizers, A and B, give different yields of tomatoes. 
    A total of 33 tomato plants were grown; 16 using fertilizer A, and 17 using fertilizer B. 
    The results are: 
    Fertilizer A – average = 19.54, std dev = 3.68, n = 16; 
    Fertilizer B – average = 23.39, std dev = 4.93, n = 17. 
    Which of the following statements best describes the conclusion?
    Options:
    – There is no statistical evidence of difference (p > 0.15).
    – There is borderline significance (0.10 < p < 0.15).
    – There is significant difference (0.05 < p < 0.10).
    – There is significant difference (0.01 < p < 0.05).
    – There is significant difference (p < 0.01).

    Question 5 (Difficulty: medium)
    A physician believes the exercise habits of East Coast adults are different from West Coast adults. 
    To study this, she gathers information on the number of hours of exercise per week 
    from a random sample of East Coast adults and a random sample of West Coast adults. 
    Which of the following might be an appropriate null hypothesis?
    Options:
    – The average number of hours of exercise per week for East Coast adults 
    is different from the average for West Coast adults.
    – The average number of hours of exercise per week for East Coast adults 
    is the same as the average for West Coast adults.
    – The average number of hours of exercise per week for East Coast adults 
    is greater than that for West Coast adults.
    – The average number of hours of exercise per week for East Coast adults 
    is less than that for West Coast adults.
    – The probability is 0.5 that an East Coast adult and a West Coast adult 
    exercise an equal number of hours per week.

    Other rejection criteria:
    - If the question asks about a concept that is already covered in the GOOD examples (above in the few-shot block) → remove it.
    - Questions should NOT ask about concepts that have already been covered. 
    - If it rehashes or duplicates the BAD examples → remove it.

    Decide if we KEEP or REMOVE the question:
    - Return exactly "Keep" if the question meets guidelines.
    - Otherwise return "Remove".
    """

    try:
        response = await client.chat.completions.create(
            model="o3-mini",
            messages=[{"role": "user", "content": judge_prompt}],
        )
        decision = response.model_dump()['choices'][0]['message']['content'].strip()
        return decision
    
    except Exception as e:
        print(f"Error in judge question: {e}")
        return "Remove"

###############################################################################
# 6. Main “Generate + Judge” Loop for a Single Course
###############################################################################
async def generate_questions_for_course(base_id, course_name, exam_content, syllabus_content, desc):
    """
    Generate and judge AI-generated exam questions for a single course.

    Args:
        base_id (str): Unique identifier for the course.
        course_name (str): Name of the course.
        exam_content (str): Text content of the course's exam or homework.
        syllabus_content (str): Text content of the course syllabus.
        desc (str): Description of the course.

    Returns:
        list: A list of kept (approved) question dictionaries for the course.

    This function attempts to generate a specified number of high-quality, non-duplicative
    multiple-choice questions for the given course using an LLM. Each generated question is
    judged for quality and uniqueness before being added to the final set.
    """
    
    course_info = f"""
    Course Name: {course_name}
    Course Description: {desc if desc else "No description"}
    Exam Content: {exam_content}
    Syllabus Content: {syllabus_content}
    """

    desired_count = 20
    max_attempts = 50

    good_examples = []
    bad_examples = []
    kept_questions = []

    print(f"[{course_name}] Starting generation loop with up to {max_attempts} tries for {desired_count} questions...")

    with tqdm(total=max_attempts, desc=f"{course_name} attempts", leave=True) as pbar:
        for attempt in range(max_attempts):
            if len(kept_questions) >= desired_count:
                break

            raw_json = await generate_single_question(course_info, good_examples, bad_examples)
            pbar.update(1)

            if not raw_json:
                print("Generation returned None or failed.")
                continue

            try:
                question_dict = json.loads(raw_json)
                
            except json.JSONDecodeError:
                print("Failed to parse JSON. Marking as bad example.")
                bad_examples.append({"question": raw_json, "options": []})
                continue

            decision = await judge_question(
                question_dict,
                course_info,
                good_examples,
                bad_examples
            )

            if decision.lower() == "keep":
                kept_questions.append(question_dict)
                good_examples.append(question_dict)
                print(f"  → Keep (now have {len(kept_questions)} for {course_name})")
            else:
                bad_examples.append(question_dict)
                print("  → Remove")

    print(f"[{course_name}] Finished: {len(kept_questions)} kept, {max_attempts} attempts max.\n")
    return kept_questions

###############################################################################
# 7. Loop Over the DataFrame with Batch Concurrency
###############################################################################
async def main():
    all_kept_rows = []
    unique_base_ids = df_syllabi["base_id"].unique()
    # Set your desired batch size
    BATCH_SIZE = 10

    # Function to process a single course
    async def process_course(base_id):
        sub_syll = df_syllabi[df_syllabi["base_id"] == base_id]
        if sub_syll.empty:
            return

        row = sub_syll.iloc[0]
        course_name = extract_course_name(row["ID"])
        syllabus_content = row.get("markdown_content", "")
        desc = row.get("description", "")

        sub_exams = df_exams[df_exams["base_id"] == base_id]
        exam_content = "\n\n".join(sub_exams["markdown_content"].dropna()) if not sub_exams.empty else ""

        kept_questions = await generate_questions_for_course(
            base_id=base_id,
            course_name=course_name,
            exam_content=exam_content,
            syllabus_content=syllabus_content,
            desc=desc,
        )

        for q in kept_questions:
            all_kept_rows.append({
                "base_id": base_id,
                "course_name": course_name,
                "question": q.get("question", ""),
                "options": q.get("options", []),
                "answer": q.get("answer", ""),
                "explanation": q.get("explanation", ""),
                "relevant_courses": q.get("relevant_courses", ""),
                "difficulty": q.get("difficulty", ""),
                "key_concepts": q.get("key_concepts", []),
                "question_type": q.get("question_type", ""),
                "quality": q.get("quality", ""),
            })

    # Process courses in batches
    tasks = []
    for i, base_id in enumerate(unique_base_ids):
        tasks.append(asyncio.create_task(process_course(base_id)))
        # When batch is full or it's the last course, run the batch concurrently
        if (i + 1) % BATCH_SIZE == 0 or (i + 1) == len(unique_base_ids):
            await asyncio.gather(*tasks)
            tasks = []  # Reset tasks list for the next batch

    df_all_kept = pd.DataFrame(all_kept_rows)
    df_all_kept.to_csv("./data/ai_exams/self_refine_questions.csv", index=False, encoding="utf-8")
    print("All courses processed. Output saved to final_gan_questions.csv.")

if __name__ == "__main__":
    asyncio.run(main())