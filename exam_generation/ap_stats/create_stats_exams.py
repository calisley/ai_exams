import pandas as pd
import random
import re
from tqdm import tqdm
import hashlib
import os
import nltk
from nltk.stem import WordNetLemmatizer

# Download wordnet if not already downloaded
nltk.download("wordnet")

tqdm.pandas()

# ----- Exam Parameters -----
TOTAL_QUESTIONS_PER_EXAM = 10
# We now prioritize adding hard questions, then medium, then easy.

# ----- File Paths -----
questions_path = "./data/ap_stats/questions_validated.csv"

concepts_sets_path = "./data/ap_stats/stats_course_concepts.csv"

output_md_dir = "./data/ap_stats/generated_exams_md"
output_csv_dir = "./data/ap_stats/generated_exams_csv"

# ----- Read CSV Data -----
questions_df = pd.read_csv(questions_path)
concepts_df = pd.read_csv(concepts_sets_path)

# ----- Initialize the Lemmatizer -----
lemmatizer = WordNetLemmatizer()

def normalize_concept(concept):
    """Lowercase, strip, remove extra punctuation, split into words, and lemmatize."""
    concept = concept.strip().lower()
    concept = re.sub(r"[\[\]']", "", concept)
    words = concept.split()
    lemmatized_words = [lemmatizer.lemmatize(word) for word in words]
    return " ".join(lemmatized_words)

def get_normalized_concepts(concepts_str):
    """
    Convert a comma-separated string of concepts into a normalized set.
    Returns an empty set if concepts_str is missing.
    """
    if pd.isna(concepts_str):
        return set()
    concepts = [normalize_concept(c) for c in concepts_str.split(",")]
    return set(c for c in concepts if c)

# Preprocess Questions and Course Concepts -----
# Create a new column with normalized key concepts for each question.
questions_df["normalized_key_concepts"] = questions_df["key_concepts"].apply(get_normalized_concepts)

# For courses, normalize the concepts_set column.
concepts_df["normalized_concepts_set"] = concepts_df["concepts_set"].apply(get_normalized_concepts)

# Select Questions with Concept Diversity -----
def select_questions_with_diversity(candidates, desired_count, selected_concepts):
    """
    From the candidate questions (DataFrame), select up to desired_count questions.
    First, try to pick questions that add new concepts relative to selected_concepts.
    If there aren’t enough, fill remaining slots from those that overlap.
    Returns a list of question dicts and the updated selected_concepts set.
    """
    concept_based = []
    overlap_based = []
    
    # Map difficulty to numeric values so we can sort and prioritize harder questions.
    diff_order = {"easy": 1, "medium": 2, "hard": 3}
    candidates = candidates.copy()
    candidates["diff_value"] = candidates["difficulty"].str.lower().map(diff_order)
    candidates = candidates.sort_values(by="diff_value", ascending=False)
    
    for _, row in candidates.iterrows():
        row_concepts = row["normalized_key_concepts"]
        row_dict = row.to_dict()
        if row_concepts - selected_concepts:
            concept_based.append(row_dict)
            selected_concepts.update(row_concepts)
        else:
            overlap_based.append(row_dict)
    
    selected = concept_based[:desired_count]
    remaining_slots = desired_count - len(selected)
    if remaining_slots > 0:
        selected.extend(overlap_based[:remaining_slots])
    return selected, selected_concepts

# ----- Generate Exams for Each Course -----
course_exams = {}

# Iterate over each course in the concepts_sets CSV.
for _, course_row in tqdm(concepts_df.iterrows(), total=len(concepts_df), desc="Generating exams"):
    course_id = course_row["ID"]
    course_concepts = course_row["normalized_concepts_set"]
    
    # Subset questions that cover at least one concept from the course's concepts set.
    subset_questions = questions_df[questions_df["normalized_key_concepts"].apply(lambda x: len(x & course_concepts) > 0)]
    
    # If the candidate pool has fewer than TOTAL_QUESTIONS_PER_EXAM unique questions, error out.
    if len(subset_questions) < TOTAL_QUESTIONS_PER_EXAM:
        print(f"Error: Course {course_id} cannot generate an exam because there are only {len(subset_questions)} unique questions available.")
        continue

    final_exam_questions = []
    overall_selected_concepts = set()
    
    # Prioritize by difficulty: first hard, then medium, then easy.
    difficulties_priority = ["hard", "medium", "easy"]
    for diff in difficulties_priority:
        remaining_slots = TOTAL_QUESTIONS_PER_EXAM - len(final_exam_questions)
        if remaining_slots == 0:
            break
        candidates = subset_questions[subset_questions["difficulty"].str.lower() == diff]
        # Remove questions already selected.
        candidates = candidates[~candidates["question_id"].isin([q["question_id"] for q in final_exam_questions])]
        if candidates.empty:
            continue
        selected_questions, overall_selected_concepts = select_questions_with_diversity(candidates, remaining_slots, overall_selected_concepts)
        final_exam_questions.extend(selected_questions)
    
    # If fewer than TOTAL_QUESTIONS_PER_EXAM have been selected, allow conceptual repeats
    # by randomly selecting from the entire candidate pool (which we know has at least 10 unique questions).
    if len(final_exam_questions) < TOTAL_QUESTIONS_PER_EXAM:
        remaining_slots = TOTAL_QUESTIONS_PER_EXAM - len(final_exam_questions)
        # Use random.choices to allow repeats.
        additional = random.choices(subset_questions.to_dict('records'), k=remaining_slots)
        final_exam_questions.extend(additional)
    
    # Verify we now have exactly 10 questions.
    if len(final_exam_questions) < TOTAL_QUESTIONS_PER_EXAM:
        print(f"Error: Course {course_id} still did not reach {TOTAL_QUESTIONS_PER_EXAM} questions after allowing repeats.")
        continue
    
    # Convert the selected questions to a DataFrame and store in course_exams.
    exam_df = pd.DataFrame(final_exam_questions[:TOTAL_QUESTIONS_PER_EXAM])
    course_exams[course_id] = exam_df

# Save Exams as Markdown and a Combined CSV 
os.makedirs(output_md_dir, exist_ok=True)
os.makedirs(output_csv_dir, exist_ok=True)

combined_exam_df = pd.DataFrame()

for course_id, exam_df in course_exams.items():
    md_file_path = os.path.join(output_md_dir, f"{course_id.replace(' ', '_')}_exam.md")
    with open(md_file_path, "w", encoding="utf-8") as f:
        f.write(f"# Exam for Course: {course_id}\n\n")
        for i, row in exam_df.iterrows():
            f.write(f"## Question {i+1} (ID: {row['question_id']}, Difficulty: {row['difficulty']})\n")
            f.write(f"**{row['question_text']}**\n\n")
            f.write(f"**Options:** {row['options']}\n\n")
            # f.write(f"**Answer:** {row['correct_answer']}\n\n")
            if "formatted_question" in row and pd.notna(row["formatted_question"]):
                f.write(f"**Formatted Question:** {row['formatted_question']}\n\n")
            f.write("---\n\n")
    
    if not exam_df.empty:
        exam_df['exam_for'] = course_id
        combined_exam_df = pd.concat([combined_exam_df, exam_df], ignore_index=True)

combined_csv_path = os.path.join(output_csv_dir, "stats_exams.csv")
combined_exam_df.to_csv(combined_csv_path, index=False, encoding="utf-8")

print("Stats Exams generated and saved!")
