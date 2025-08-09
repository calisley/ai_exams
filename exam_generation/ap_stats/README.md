# AP Statistics Exam Generation Process

This README describes the process for generating reproducible AP Statistics exams using the provided scripts. **Note:** The actual data files (questions, syllabi, etc.) are not included in this package; this documentation is for visual and procedural reference only. You must also provide your own Azure OpenAI API key. 

---

## Overview of the Workflow

The exam generation process consists of the following main steps:

1. **Prepare the Questions Data**
2. **Validate and Annotate Questions**
3. **Extract Course Concepts**
4. **Generate Exams for Each Course**

Each step is described in detail below.

---

## 1. Required Data Files

To run this process, you need the following CSV files in the `data/ap_stats/` directory:

- **questions.csv**  
  - *Used by*: `validate_ap_stats.py`  
  - *Description*: Contains all candidate multiple-choice questions for AP Statistics.  
  - *Columns*:  
    - `question_id`: Unique identifier for each question  
    - `question_text`: The text of the question  
    - `options`: The answer choices (as a string or list)  
    - `missing_figure`: Boolean indicating if the question is missing a required figure  

- **stats_syllabi.csv**  
  - *Used by*: `get_stats_course_concepts.py`  
  - *Description*: Contains the syllabus content for each statistics course.  
  - *Columns*:  
    - `ID`: Unique course identifier  
    - `markdown_content`: The full syllabus text in markdown format  

- **stats_exams.csv**  
  - *Used by*: `get_stats_course_concepts.py`  
  - *Description*: Contains instructor-provided exam or homework content for each course.  
  - *Note*: This file is used as a reference for extracting course concepts, but it is not produced by the exam generation scripts in this package.  
  - *Columns*:  
    - `ID`: Unique course identifier  
    - `markdown_content`: The full exam or homework text in markdown format  

- **stats_course_descs.csv**  
  - *Used by*: `get_stats_course_concepts.py`  
  - *Description*: Contains course descriptions for each course.  
  - *Columns*:  
    - `base_id` or `ID`: Unique course identifier  
    - `course_description` or `description`: Text description of the course

**Note:** The actual data files are not included in this package. You must supply your own data in the above formats.

---

## 2. Validate and Annotate Questions

- Run the script `validate_ap_stats.py` to process and validate the questions.
- This script performs the following:
  - **Extracts key course concepts** for each question.
  - **Assesses the difficulty** level (e.g., easy, medium, hard).
  - **Identifies the correct answer** for each question.
- The output is a validated questions file (e.g., `questions_validated.csv`) with additional columns for key concepts, difficulty, and answer.

---

## 3. Extract Course Concepts

- Use the script `get_course_concepts.py` to extract the set of key concepts covered by each course.
- This script:
  - Uses the universe of all key concepts found in the validated questions (from `validate_ap_stats.py`).
  - Scans the available course materials (syllabi, exams, course descriptions) to identify which concepts are present in each course.
  - Produces a mapping of course IDs to their respective sets of covered concepts.

---

## 4. Generate Exams for Each Course

- With both the validated questions and the course concepts available, run `create_stats_exams.py`.
- This script:
  - For each course, selects a set of questions that best matches the course's covered concepts.
  - Prioritizes question selection by difficulty (hard, then medium, then easy) and concept diversity.
  - Ensures each generated exam contains a fixed number of questions (e.g., 10).
  - Outputs the exams in both Markdown and CSV formats for each course.

---
