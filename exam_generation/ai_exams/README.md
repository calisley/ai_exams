# AI Exams Generation Process

This README describes the process we used to generate the AI exams. The code is intended to be descriptive as we cannot provide our syllabus or exam data. **Note:** Syllabi, exam, and course description files are not provided.

---

## Overview of the Workflow

The AI exam generation pipeline consists of the following main steps:

1. **Generate Candidate Questions** (`generate_ai_questions.py`)
2. **Validate and Annotate Questions** (`validate_questions.py`)
3. **Assemble Final Exams** (`create_ai_exams.py`)

Each step is described in detail below.

---

## 1. Generate Candidate Questions

**Script:** `generate_ai_questions.py`

- **Purpose:** Generates a large pool of candidate multiple-choice questions for each course, based on course descriptions, syllabi, and example exams.
- **Inputs:**
  - `./data/ai_exams/ai_exams.csv` (existing exam content)
  - `./data/ai_exams/ai_syllabi.csv` (syllabus content)
  - `./data/ai_exams/ai_course_descs.csv` (course descriptions)
- **Outputs:**
  - `./data/ai_exams/self_refine_questions.csv` (raw generated questions with metadata)
- **Key Features:**
  - Merges course data and context.
  - Iteratively generates and self-refines questions, filtering for quality and uniqueness.
  - Stores question text, options, answer, explanation, relevant courses, difficulty, key concepts, and question type.

**How to Run:**

To generate candidate questions, run:

```bash
python generate_ai_questions.py
```

This will create or update `self_refine_questions.csv` in the `./data/ai_exams/` directory.

---

## 2. Validate and Annotate Questions

**Script:** `validate_questions.py`

- **Purpose:** Filters, annotates, and validates the generated questions to ensure appropriateness, correctness, and coverage of key concepts.
- **Inputs:**
  - `./data/ai_exams/self_refine_questions.csv` (raw generated questions)
  - `./data/ai_exams/ai_exams.csv` (existing exam content)
  - `./data/ai_exams/ai_syllabi.csv` (syllabus content)
  - `./data/ai_exams/ai_course_descs.csv` (course descriptions)
- **Outputs:**
  - `./data/ai_exams/ai_question_bank.csv` (filtered and annotated questions)
- **Key Features:**
  - Checks for appropriateness, correctness, and alignment with course content.
  - Annotates each question with flags (e.g., "Remove" or "Keep"), estimated difficulty, and key concepts.
  - Removes questions that are inappropriate, too easy, too hard, or duplicates.

**How to Run:**

To generate candidate questions, run:

```bash
python validate_questions.py
```

This will create or update `ai_question_bank.csv` in the `./data/ai_exams/` directory.

---

## 3. Generate Final Exams

**Script:** `create_ai_exams.py`

- **Purpose:** Selects a diverse, high-quality set of questions for each course to create a final exam, ensuring concept coverage and appropriate difficulty balance.
- **Inputs:**
  - `./data/ai_exams/ai_question_bank.csv` (filtered and annotated questions)
- **Outputs:**
  - `./data/ai_exams/md/{COURSE_NAME}_exam.md` (Markdown file for each course's exam)
  - `./data/ai_exams/ai_exams.csv` (combined CSV of all final exam questions)
- **Key Features:**
  - Filters out flagged or mismatched questions.
  - Ensures each exam covers a broad set of key concepts.
  - Prioritizes harder questions, but fills with medium/easy as needed.
  - Outputs both Markdown and CSV formats for downstream use.

**How to Run:**

To generate the final exams, run:

```bash
python create_ai_exams.py
```





