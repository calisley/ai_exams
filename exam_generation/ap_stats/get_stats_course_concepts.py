import pandas as pd
import ast
import os
import asyncio
from dotenv import load_dotenv
from nltk.stem import WordNetLemmatizer
import nltk
import openai

# Load environment variables
load_dotenv()

# Initialize Azure OpenAI async client
client = openai.AsyncAzureOpenAI(
    azure_endpoint=os.getenv("AZURE_ENDPOINT_0"),
    api_key=os.getenv("AZURE_API_KEY_0"),
    api_version="2024-12-01-preview",
)

# File paths (DATA NOT INCLUDED)
syllabi_path = "./data/ap_stats/stats_syllabi.csv"
exams_path = "./data/ap_stats/stats_exams.csv"
course_descriptions_path = "./data/ap_stats/stats_course_descs.csv"

validated_questions_path = "./data/ap_stats/questions_validated.csv"

output_csv_path = "./data/ap_stats/stats_course_concepts.csv"

# Read CSV data
df_syllabi = pd.read_csv(syllabi_path)
df_validated = pd.read_csv(validated_questions_path)
df_exams = pd.read_csv(exams_path)
df_desc = pd.read_csv(course_descriptions_path)

# For this script, the validated questions are only used to supply an example set of key concepts.
# Filter out any rows with missing figures.
df_validated = df_validated[df_validated["missing_figure"] != True].copy()

# Download resources for lemmatization
nltk.download('wordnet')
nltk.download('omw-1.4')
lemmatizer = WordNetLemmatizer()

# Aggregate Example Key Concepts from Validated Questions ---
example_key_concepts = set()
for concepts in df_validated['key_concepts'].dropna():
    try:
        concept_list = ast.literal_eval(concepts)
    except Exception as e:
        print(f"Error parsing concepts: {e}")
        continue
    for concept in concept_list:
        normalized = lemmatizer.lemmatize(concept.strip().lower())
        example_key_concepts.add(normalized)


example_concepts_str = ", ".join(sorted(example_key_concepts))

# Extract a course identifier from the syllabus row ---
def get_course_id(row):
    return row["ID"]

# Get course description from external CSV (df_desc) ---
def get_course_description(course_id):
    # Assumes that df_desc uses the same course identifier column ("ID")
    row = df_desc[df_desc['base_id'] == course_id]
    if not row.empty:
        # Adjust the column name if needed (e.g., "course_description" or "description")
        if 'course_description' in row.columns:
            return row.iloc[0]['course_description']
        elif 'description' in row.columns:
            return row.iloc[0]['description']
    return ""

# Get exam content from external CSV (df_exams) ---
def get_exam_content(course_id):
    # Assumes that df_exams has a column "course_id" matching df_syllabi "ID"
    rows = df_exams[df_exams['ID'] == course_id]
    if not rows.empty:
        # Concatenate exam content if there are multiple rows (adjust column name if necessary)
        return "\n\n".join(rows['markdown_content'].dropna().tolist())
    return ""

# For each syllabus row, prompt the LLM to extract core concepts ---
async def prompt_syllabus_concepts(row: pd.Series) -> str:
    # Get syllabus content from df_syllabi
    syllabus_text = row.get("markdown_content", "")
    # Get the course identifier
    course_id = get_course_id(row)
    # Look up course description and exam content from external CSVs
    course_description = get_course_description(course_id)
    exam_content = get_exam_content(course_id)
    # Merge the different content sources
    content_parts = []
    if course_description:
        content_parts.append(f"Course Description:\n{course_description}")
    if syllabus_text and not pd.isna(syllabus_text):
        content_parts.append(f"Syllabus Content:\n{syllabus_text}")
    if exam_content:
        content_parts.append(f"Prior Exam:\n{exam_content}")
        
    combined_content = "\n\n".join(content_parts)
    
    prompt = f"""
    Below is combined information for a course:

    {combined_content}

    As an example, here are some key concepts extracted from validated exam questions:
    {example_concepts_str}

    Extract and return only a comma-separated list of the core concepts covered in the course information.
    Ensure that if any concept from the example set is applicable, it is included in the result.
    Do not include any additional commentary.
    """

    try:
        response = await asyncio.wait_for(
            client.chat.completions.create(
                model="o3-mini",
                messages=[{"role": "user", "content": prompt}],
            ),
            timeout=120
        )
        return response.model_dump()['choices'][0]['message']['content'].strip()
    
    except asyncio.TimeoutError:
        print("Timeout when prompting syllabus concepts.")
        return "TimeoutError"
    
    except Exception as e:
        print(f"Error when prompting syllabus concepts: {e}")
        return "Error"

# Process all rows in df_syllabi asynchronously and store results in a new column ---
async def process_syllabi(batch_size: int = 50):
    df_syllabi["concepts_set"] = ""
    tasks = []
    for idx, row in df_syllabi.iterrows():
        tasks.append((idx, asyncio.create_task(prompt_syllabus_concepts(row))))
    
    for idx, task in tasks:
        result = await task
        df_syllabi.at[idx, "concepts_set"] = result
        print(f"Processed row {idx}: {result}")
    
    # Save updated DataFrame with the newly added concepts_set column
    df_syllabi.drop("markdown_content",axis=1).to_csv(output_csv_path, index=False, encoding="utf-8")
    print(f"Updated stats_syllabi with course concepts saved to {output_csv_path}")

async def main():
    await process_syllabi()

if __name__ == "__main__":
    asyncio.run(main())
