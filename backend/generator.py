from openai import OpenAI
import os
import re
import csv

import docx
import requests
from bs4 import BeautifulSoup
import pdfplumber
import whisper

# Load Whisper model globally
whisper_model = whisper.load_model("base")

# ---------- Text Extractors ----------

def extract_text_from_pdf(file_path):
    text = ""
    with pdfplumber.open(file_path) as pdf:
        for page in pdf.pages:
            text += page.extract_text() or ""
    return text

def extract_text_from_docx(file_path):
    doc = docx.Document(file_path)
    return " ".join([para.text for para in doc.paragraphs])

def extract_text_from_txt(file_path):
    with open(file_path, "r", encoding="utf-8") as f:
        return f.read()

def extract_text_from_url(url):
    response = requests.get(url)
    soup = BeautifulSoup(response.text, "html.parser")
    return " ".join([p.get_text() for p in soup.find_all("p")])

def extract_text_from_video(file_path):
    result = whisper_model.transcribe(file_path)
    return result["text"]

def extract_text(input_path_or_url):
    if input_path_or_url.startswith("http"):
        return extract_text_from_url(input_path_or_url)
    elif input_path_or_url.endswith(".pdf"):
        return extract_text_from_pdf(input_path_or_url)
    elif input_path_or_url.endswith(".docx"):
        return extract_text_from_docx(input_path_or_url)
    elif input_path_or_url.endswith(".txt"):
        return extract_text_from_txt(input_path_or_url)
    elif input_path_or_url.lower().endswith((".mp4", ".wav", ".m4a", ".mp3")):
        return extract_text_from_video(input_path_or_url)
    else:
        raise ValueError("Unsupported file type or URL")

# ---------- OpenRouter API Setup ----------
client = OpenAI(
    api_key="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",
    base_url="https://openrouter.ai/api/v1"
)
def parse_and_save_mcqs(mcq_text, output_csv="mcqs.csv"):
    """Parses MCQs from model output and saves them into CSV."""
    pattern = re.compile(
        r"Q:\s*(.*?)\nA\.\s*(.*?)\nB\.\s*(.*?)\nC\.\s*(.*?)\nD\.\s*(.*?)\nAnswer:\s*([A-D])",
        re.DOTALL,
    )
    matches = pattern.findall(mcq_text)

    with open(output_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["Question", "Option A", "Option B", "Option C", "Option D", "Answer"])
        for q, a, b, c, d, ans in matches:
            writer.writerow([q.strip(), a.strip(), b.strip(), c.strip(), d.strip(), ans.strip()])

    print(f"✅ Saved {len(matches)} MCQs to {output_csv}")

# ---------- MCQ Generator ----------
def generate_mcqs(input_path_or_url, n_questions=5):
    text = extract_text(input_path_or_url)

    prompt = f"""
    Generate exactly {n_questions} multiple-choice questions from the following text.
    Each question must have 4 options (A, B, C, D) and only one correct answer.
    Clearly mark the correct answer with 'Answer: <option>'.
    Do not generate more or fewer than {n_questions} questions.

    Text:
    {text}
    """

    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.7,
    )

    mcq_text = response.choices[0].message.content

    # ✅ Debug logs
    print("DEBUG: Extracted text from file --->", text[:500])
    print("DEBUG: Raw LLM response --->", mcq_text)

    # ✅ Call parse + save here
    parse_and_save_mcqs(mcq_text)

    return mcq_text