import pandas as pd
import re
from tqdm import tqdm
import hashlib
import os
from nltk.stem import WordNetLemmatizer
tqdm.pandas()

# Define overall exam parameters
TOTAL_QUESTIONS_PER_EXAM = 10

# Read in questions
questions_df = pd.read_csv("./data/ai_exams/ai_question_bank.csv")

# Apply filters to remove problematic questions
print(f"Original dataset size: {len(questions_df)}")

# Filter 1: Remove rows where flag_remove is True
questions_df = questions_df[questions_df["flag_remove"] != "Remove"]
print(f"After removing flagged rows: {len(questions_df)}")

# Filter 2: Remove rows where answer doesn't match any of the attempts
questions_df = questions_df[
    (questions_df["answer"] == questions_df["attempt_2"]) |
    (questions_df["answer"] == questions_df["attempt_3"]) |
    (questions_df["answer"] == questions_df["attempt_4"])
]
print(f"After removing mismatched answers: {len(questions_df)}")

def generate_question_id(question_text):
    """Generates a unique ID for a question using its text."""
    return hashlib.md5(question_text.encode()).hexdigest()[:10]  # Shorten hash to 10 characters

questions_df["question_id"] = questions_df["question"].apply(generate_question_id)




# Initialize the lemmatizer
lemmatizer = WordNetLemmatizer()

def normalize_concept(concept):
    """
    Normalize a single key concept by:
      - Lowercasing the text.
      - Splitting multi-word phrases.
      - Lemmatizing each word to handle plurals.
    """
    concept = concept.strip().lower()
    words = concept.split()
    lemmatized_words = [lemmatizer.lemmatize(re.sub("'","",re.sub("\[","",re.sub("\]","",word)))) for word in words]
    
    return " ".join(lemmatized_words)

# Step 1: Extract course-level concept coverage (with lemmatization)
course_concept_coverage = {}

for course in questions_df["base_id"].unique():
    course_questions = questions_df[questions_df["base_id"] == course]
    all_concepts = set()
    for concepts in course_questions["key_concepts"].dropna():
        normalized_concepts = [normalize_concept(concept) for concept in concepts.split(", ")]
        all_concepts.update(normalized_concepts)
    course_concept_coverage[course] = all_concepts


# Helper function for concept diversity selection
def select_questions_with_diversity(candidates, desired_count, selected_concepts):
    """
    Given a candidates dataframe (each row a candidate question) and a desired count,
    first try to select questions that introduce new concepts relative to selected_concepts.
    Return a list of question dictionaries.
    """
    concept_based = []
    overlap_based = []
    
    # Sort candidates by difficulty (highest first) to favor more challenging questions when concepts are equal.
    candidates = candidates.sort_values(by="difficulty", ascending=False)
    
    for _, row in candidates.iterrows():
        row_concepts = set(row["key_concepts"].split(", "))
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


# Step 4: Create exams for each course by taking the hardest 10 questions with concept diversity
course_exams = {course: [] for course in questions_df["base_id"].unique()}

for course in tqdm(questions_df["base_id"].unique(), desc="Generating exams"):
    # Get unique questions for the current course
    course_unique = questions_df[questions_df["base_id"] == course]
    final_exam_questions = []  # to collect questions for all difficulties
    overall_selected_concepts = set()  # track concepts used in this exam
    
    # Select as many 'hard' questions as possible (up to 10), then fill with 'medium', then 'easy' if needed.
    desired_total = 10
    final_exam_questions = []
    overall_selected_concepts = set()

    # Try to get as many 'hard' questions as possible
    hard_pool = course_unique[course_unique["teacher_difficulty"] == "hard"]
    hard_selected, overall_selected_concepts = select_questions_with_diversity(hard_pool, desired_total, overall_selected_concepts)
    final_exam_questions.extend(hard_selected)

    remaining = desired_total - len(final_exam_questions)
    if remaining > 0:
        # Fill with 'medium' questions
        medium_pool = course_unique[course_unique["teacher_difficulty"] == "medium"]
        medium_selected, overall_selected_concepts = select_questions_with_diversity(medium_pool, remaining, overall_selected_concepts)
        final_exam_questions.extend(medium_selected)
        remaining = desired_total - len(final_exam_questions)

    if remaining > 0:
        # Fill with 'easy' questions if still not enough
        easy_pool = course_unique[course_unique["teacher_difficulty"] == "easy"]
        easy_selected, overall_selected_concepts = select_questions_with_diversity(easy_pool, remaining, overall_selected_concepts)
        final_exam_questions.extend(easy_selected)

    # Combine the selected questions into a DataFrame
    final_exam = pd.DataFrame(final_exam_questions)
    course_exams[course] = final_exam

# Ensure output directories exist
os.makedirs("./data/ai_exams/md", exist_ok=True)

# Step 5: Save each exam as a Markdown file
for course, exam_df in course_exams.items():
    file_path = f"./data/ai_exams/md/{course.replace(' ', '_')}_exam.md"
    if len(exam_df) > 0:
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(f"# Final Exam - {course}\n\n")
            for i, row in exam_df.iterrows():
                f.write(f"## Question {i+1} (ID: {row['question_id']}, Difficulty: {row['teacher_difficulty']})\n")
                f.write(f"**{row['question']}**\n\n")
                f.write(f"**{row['options']}**\n\n")
                f.write(f"**Answer:** {row['answer']}\n\n")
                f.write(f"**Explanation:** {row['explanation']}\n\n")
                f.write("---\n\n")
                
print("Markdown exams generated and saved!")

# Step 6: Combine all exams into one big CSV
combined_df = pd.DataFrame()
for course, exam_df in course_exams.items():
    if len(exam_df) > 0:
        exam_df['exam_for']  = course
        combined_df = pd.concat([combined_df, exam_df], axis=0)
        
combined_csv_path = "./data/ai_exams/ai_exams.csv"
combined_df.to_csv(combined_csv_path, index=False, encoding="utf-8")

print("Combined CSV generated and saved!")