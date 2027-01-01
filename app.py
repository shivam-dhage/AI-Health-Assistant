from flask import Flask, render_template, request, redirect, url_for
import sqlite3
from datetime import date, datetime
import re
import math
from collections import Counter

app = Flask(__name__)
DB_NAME = "health_assistant.db"

# Educational FAQs only. This chatbot does not diagnose or prescribe treatment.
FAQS = [
    ("How much water should I drink?",
     "Water needs vary by age, activity, weather and health. Drink regularly and follow your clinician's advice if you have a fluid restriction."),
    ("How can I maintain a healthy diet?",
     "Choose a varied diet with vegetables, fruits, whole grains and suitable protein sources. Limit excess salt, added sugar and highly processed foods."),
    ("Why is sleep important?",
     "Good sleep supports energy, concentration and general wellbeing. Keep a regular sleep schedule and reduce bright screens before bedtime."),
    ("How can I stay physically active?",
     "Try regular movement such as walking, cycling or activities you enjoy. Start gradually and choose activity suitable for your abilities."),
    ("What should I do in a medical emergency?",
     "Seek urgent professional help immediately. In India, call 112 for emergency assistance where available. Do not rely on this chatbot in an emergency."),
    ("How do I remember my medicines?",
     "Use a written schedule or reminder app, and follow the dose and timing prescribed by your healthcare professional. Do not change a dose based on chatbot advice."),
    ("How can I prevent infections?",
     "Wash hands regularly, keep vaccinations up to date as advised, and follow reliable public-health guidance."),
    ("What is blood pressure?",
     "Blood pressure is the force of blood against artery walls. A healthcare professional can help interpret readings in your personal context.")
]

faq_questions = [item[0] for item in FAQS]

def tokenize(text):
    return re.findall(r'\b\w+\b', text.lower())

def calculate_tfidf(documents):
    tokenized_docs = [tokenize(doc) for doc in documents]

    total_docs = len(documents)
    document_frequency = Counter()

    for words in tokenized_docs:
        document_frequency.update(set(words))

    vectors = []

    for words in tokenized_docs:
        word_count = Counter(words)
        vector = {}

        for word, count in word_count.items():
            tf = count / len(words)
            idf = math.log(
                (total_docs + 1) /
                (document_frequency[word] + 1)
            ) + 1

            vector[word] = tf * idf

        vectors.append(vector)

    return vectors

faq_matrix = calculate_tfidf(faq_questions)


def cosine_similarity_python(vector1, vector2):
    common_words = set(vector1) & set(vector2)

    dot_product = sum(
        vector1[word] * vector2[word]
        for word in common_words
    )

    magnitude1 = math.sqrt(sum(x*x for x in vector1.values()))
    magnitude2 = math.sqrt(sum(x*x for x in vector2.values()))

    if magnitude1 == 0 or magnitude2 == 0:
        return 0

    return dot_product / (magnitude1 * magnitude2)
def get_db():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn


def answer_question(question):
    question = (question or "").strip()

    if not question:
        return "कृपया तुमचा प्रश्न लिहा."

    query_vector = calculate_tfidf([question])[0]

    scores = [
        cosine_similarity_python(query_vector, faq_vector)
        for faq_vector in faq_matrix
    ]

    best_index = scores.index(max(scores))

    if scores[best_index] < 0.12:
        return (
            "माफ करा, मला या प्रश्नासाठी योग्य सामान्य माहिती "
            "सापडली नाही. कृपया आरोग्यतज्ज्ञांचा सल्ला घ्या. "
            "मी निदान किंवा औषधांचे prescription देऊ शकत नाही."
        )

    return FAQS[best_index][1]

@app.route("/")
def home():
    conn = get_db()
    reminders = conn.execute(
        "SELECT * FROM reminders ORDER BY reminder_date, reminder_time"
    ).fetchall()
    conn.close()
    today = date.today().isoformat()
    return render_template("index.html", reminders=reminders, today=today,
                           chat_answer=None, question="")

@app.route("/chat", methods=["POST"])
def chat():
    question = request.form.get("question", "")
    answer = answer_question(question)
    conn = get_db()
    reminders = conn.execute(
        "SELECT * FROM reminders ORDER BY reminder_date, reminder_time"
    ).fetchall()
    conn.close()
    return render_template("index.html", reminders=reminders,
                           today=date.today().isoformat(),
                           chat_answer=answer, question=question)

@app.route("/add_reminder", methods=["POST"])
def add_reminder():
    medicine = request.form.get("medicine", "").strip()
    dosage = request.form.get("dosage", "").strip()
    reminder_date = request.form.get("reminder_date", "")
    reminder_time = request.form.get("reminder_time", "")
    if medicine and reminder_date and reminder_time:
        conn = get_db()
        conn.execute(
            "INSERT INTO reminders (medicine, dosage, reminder_date, reminder_time, status) VALUES (?, ?, ?, ?, ?)",
            (medicine, dosage, reminder_date, reminder_time, "Pending")
        )
        conn.commit()
        conn.close()
    return redirect(url_for("home"))

@app.route("/toggle/<int:reminder_id>", methods=["POST"])
def toggle_reminder(reminder_id):
    conn = get_db()
    row = conn.execute("SELECT status FROM reminders WHERE id = ?", (reminder_id,)).fetchone()
    if row:
        new_status = "Taken" if row["status"] == "Pending" else "Pending"
        conn.execute("UPDATE reminders SET status = ? WHERE id = ?", (new_status, reminder_id))
        conn.commit()
    conn.close()
    return redirect(url_for("home"))

@app.route("/delete/<int:reminder_id>", methods=["POST"])
def delete_reminder(reminder_id):
    conn = get_db()
    conn.execute("DELETE FROM reminders WHERE id = ?", (reminder_id,))
    conn.commit()
    conn.close()
    return redirect(url_for("home"))

def initialize_database():
    conn = get_db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS reminders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            medicine TEXT NOT NULL,
            dosage TEXT,
            reminder_date TEXT NOT NULL,
            reminder_time TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Pending'
        )
    """)
    conn.commit()
    conn.close()

if __name__ == "__main__":
    initialize_database()
    app.run(debug=True)
