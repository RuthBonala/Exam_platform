from flask import Flask, render_template, request, send_file
import os
from generator import generate_mcqs   # import your function

app = Flask(__name__)

UPLOAD_FOLDER = "uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

@app.route("/", methods=["GET", "POST"])
def index():
    mcqs_text = ""
    generated = False

    if request.method == "POST":
        if "document" in request.files:   # ✅ match HTML input name
            uploaded_file = request.files["document"]
            if uploaded_file.filename != "":
                file_path = os.path.join(UPLOAD_FOLDER, uploaded_file.filename)
                uploaded_file.save(file_path)

                # number of questions
                num_qs = int(request.form.get("n_questions", 5))

                # call generator (returns a string)
                mcqs_text = generate_mcqs(file_path, num_qs)

                generated = True

    return render_template("index.html", mcqs=mcqs_text, generated=generated)


@app.route("/download")
def download():
    return send_file("mcqs.csv", as_attachment=True)

def upload():
    if "document" not in request.files:
        return "No file part"
    
    file = request.files["document"]
    if file.filename == "":
        return "No selected file"
    
    if file:
        file_path = os.path.join("uploads", file.filename)
        file.save(file_path)

        # ✅ Get number of questions from form (default 5)
        num_qs = int(request.form.get("n_questions", 5))

        # ✅ Call generator with file + number of questions
        mcqs_text = generate_mcqs(file_path, num_qs)

        # Parse MCQs and save them
        questions = parse_and_save_mcqs(mcqs_text)

        return render_template("result.html", questions=questions)

if __name__ == "__main__":
    app.run(debug=True)
