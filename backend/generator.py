from openai import OpenAI
import os
import re
import docx
import requests
from bs4 import BeautifulSoup
import pdfplumber
import whisper
from pptx import Presentation
from docx import Document
from pydub import AudioSegment
from pytube import YouTube
from youtube_transcript_api import YouTubeTranscriptApi
from urllib.parse import urlparse, parse_qs
import tempfile

# ========== CONSTANTS ==========
OUTPUT_DOCX = os.path.join(os.path.dirname(__file__), "mcqs.docx")

# Load Whisper model globally
whisper_model = whisper.load_model("base")

# ---------- Range Parser ----------
def parse_range(range_str, is_time=False):
    """
    Converts a range string (e.g. '1-10' or '0:30-1:20') into a tuple of (start, end).
    For pages → returns zero-based indices.
    For time → returns seconds.
    """
    if not range_str:
        return None
    try:
        if is_time:
            def to_sec(t):
                parts = list(map(int, t.split(":")))
                return parts[0]*60 + parts[1] if len(parts) == 2 else int(parts[0])
            start_s, end_s = range_str.split("-")
            return (to_sec(start_s.strip()), to_sec(end_s.strip()))
        else:
            start_p, end_p = range_str.split("-")
            return (max(0, int(start_p.strip())-1), int(end_p.strip()))
    except:
        return None

# ---------- Text Extractors ----------
def extract_text_from_pdf(file_path, page_range=None):
    text = ""
    with pdfplumber.open(file_path) as pdf:
        start, end = page_range if page_range else (0, len(pdf.pages))
        for i in range(start, min(end, len(pdf.pages))):
            text += pdf.pages[i].extract_text() or ""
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
    return " ".join([p.get_text(" ", strip=True) for p in soup.find_all("p")])

def extract_text_from_video(file_path, time_range=None):
    if not time_range:
        return whisper_model.transcribe(file_path)["text"]
    start_sec, end_sec = time_range
    audio = AudioSegment.from_file(file_path)
    trimmed = audio[start_sec*1000:end_sec*1000]
    with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tmp:
        trimmed.export(tmp.name, format="mp3")
        result = whisper_model.transcribe(tmp.name)
    return result["text"]

def extract_text_from_youtube_url(url, time_range=None):
    """
    Extracts text from a YouTube video.
    First tries to fetch captions using youtube-transcript-api.
    Falls back to Whisper transcription if captions are unavailable.
    """
    def get_video_id(youtube_url):
        parsed = urlparse(youtube_url)
        if parsed.hostname == "youtu.be":
            return parsed.path[1:]
        if parsed.hostname in ("www.youtube.com", "youtube.com"):
            if parsed.path == "/watch":
                return parse_qs(parsed.query)["v"][0]
            if parsed.path.startswith("/embed/"):
                return parsed.path.split("/")[2]
            if parsed.path.startswith("/v/"):
                return parsed.path.split("/")[2]
        return None

    video_id = get_video_id(url)

    # Try fetching captions
    try:
        transcript = YouTubeTranscriptApi.get_transcript(video_id, languages=["en"])
        text = " ".join([entry["text"] for entry in transcript])
        return text
    except Exception as e:
        print("⚠ No captions found, falling back to Whisper:", e)

        # Whisper fallback
        yt = YouTube(url)
        audio_stream = yt.streams.filter(only_audio=True).first()
        with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as tmp:
            audio_stream.download(filename=tmp.name)
            transcribed_text = extract_text_from_video(tmp.name, time_range)
        os.remove(tmp.name)
        return transcribed_text


def extract_text_from_pptx(file_path, page_range=None):
    prs = Presentation(file_path)
    text_runs = []
    slides = prs.slides
    start, end = page_range if page_range else (0, len(slides))
    for i in range(start, min(end, len(slides))):
        for shape in slides[i].shapes:
            if hasattr(shape, "text"):
                text_runs.append(shape.text)
    return " ".join(text_runs)

def extract_text(input_path_or_url):
    path = input_path_or_url.strip()
    if path.startswith("http"):
        return extract_text_from_url(path)
    lower = path.lower()
    if lower.endswith(".pdf"):
        return extract_text_from_pdf(path)
    if lower.endswith(".docx"):
        return extract_text_from_docx(path)
    if lower.endswith(".txt"):
        return extract_text_from_txt(path)
    if lower.endswith((".ppt", ".pptx")):
        return extract_text_from_pptx(path)
    if lower.endswith((".mp4", ".wav", ".m4a", ".mp3")):
        return extract_text_from_video(path)
    raise ValueError("Unsupported file type or URL")

# ---------- OpenRouter API Setup ----------
client = OpenAI(
    api_key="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",
    base_url="https://openrouter.ai/api/v1"
)

# ---------- MCQ Saving to DOCX ----------
def save_mcqs_to_docx(mcq_text, output_docx=OUTPUT_DOCX):
    pattern = re.compile(
        r"Q:\s*(.*?)\nA\.\s*(.*?)\nB\.\s*(.*?)\nC\.\s*(.*?)\nD\.\s*(.*?)\nAnswer:\s*([A-D])",
        re.DOTALL | re.IGNORECASE,
    )
    matches = pattern.findall(mcq_text)

    doc = Document()
    doc.add_heading("Generated MCQs", level=1)
    doc.add_paragraph()

    if matches:
        for idx, (q, a, b, c, d, ans) in enumerate(matches, start=1):
            doc.add_paragraph(f"Q{idx}: {q.strip()}", style="List Number")
            doc.add_paragraph(f"A. {a.strip()}")
            doc.add_paragraph(f"B. {b.strip()}")
            doc.add_paragraph(f"C. {c.strip()}")
            doc.add_paragraph(f"D. {d.strip()}")
            p = doc.add_paragraph()
            run = p.add_run(f"Answer: {ans.strip().upper()}")
            run.bold = True
            doc.add_paragraph()
        print(f"✅ Saved {len(matches)} MCQs to {output_docx}")
    else:
        doc.add_paragraph("MCQs (raw format):")
        doc.add_paragraph(mcq_text)
        print("⚠ No structured MCQs found. Saved raw output instead.")

    doc.save(output_docx)

# ---------- MCQ Generator ----------
def generate_mcqs(input_path_or_url, n_questions=5, user_range=None):
    lower = input_path_or_url.lower()
    text = ""

    if "youtube.com" in lower or "youtu.be" in lower:
        time_range = parse_range(user_range, is_time=True)
        text = extract_text_from_youtube_url(input_path_or_url, time_range)
    elif lower.endswith(".pdf"):
        page_range = parse_range(user_range, is_time=False)
        text = extract_text_from_pdf(input_path_or_url, page_range)
    elif lower.endswith( (".ppt", ".pptx") ):
        page_range = parse_range(user_range, is_time=False)
        text = extract_text_from_pptx(input_path_or_url, page_range)
    elif lower.endswith( (".mp4", ".wav", ".m4a", ".mp3") ):
        time_range = parse_range(user_range, is_time=True)
        text = extract_text_from_video(input_path_or_url, time_range)
    else:
        text = extract_text(input_path_or_url)

    prompt = f"""
    Generate exactly {n_questions} MCQs from the following text.
    STRICTLY use this format for each question:

    Q: <question>
    A. <option>
    B. <option>
    C. <option>
    D. <option>
    Answer: <A/B/C/D>

    Do NOT include explanations or any other text. Only output questions in this exact format.

    Text:
    {text}
    """

    response = client.chat.completions.create(
        model="openai/gpt-4o-mini",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.3,
    )

    mcq_text = response.choices[0].message.content
    print("DEBUG: First 500 chars of MCQ output --->", mcq_text[:500])
    save_mcqs_to_docx(mcq_text)
    return mcq_text
