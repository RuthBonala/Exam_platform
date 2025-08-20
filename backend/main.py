from generator import generate_mcqs
from formatter import save_as_csv
import os

print("Current working directory:", os.getcwd())

if __name__ == "__main__":
    # 🔹 Change this to your input file or URL
    input_source = "data/docs/sample.pdf"  # can also be "https://example.com" or "video.mp4"

    # 🔹 Number of MCQs
    n_questions = 5

    # Generate MCQs
    mcq_text = generate_mcqs(input_source, n_questions)

    if not mcq_text:
        print("❌ No MCQs were generated!")
    else:
        # Save to CSV
        save_as_csv(mcq_text, "data/output/mcqs.csv")
        print("✅ MCQs generated and saved to data/output/mcqs.csv")
