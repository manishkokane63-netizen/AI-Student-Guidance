
import os
import re
import sqlite3
from pathlib import Path
from functools import wraps

from flask import (
    Flask, render_template, request, redirect,
    url_for, session, jsonify, flash
)
from werkzeug.security import generate_password_hash, check_password_hash

# =====================================================
# APPLICATION CONFIGURATION
# =====================================================

app = Flask(__name__)
app.secret_key = os.environ.get(
    "SECRET_KEY",
    "student-guidance-demo-secret-change-before-deployment"
)

DATABASE = Path(__file__).resolve().parent / "students.db"


# =====================================================
# DATABASE
# =====================================================

def get_connection():
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    return connection


def create_database():
    with get_connection() as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS students (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL,
                category TEXT,
                percentage REAL,
                graduation TEXT,
                mathematics TEXT,
                application_status TEXT DEFAULT 'Pending'
            )
        """)

        columns = {
            row["name"]
            for row in connection.execute(
                "PRAGMA table_info(students)"
            ).fetchall()
        }

        migrations = {
            "category": "TEXT",
            "percentage": "REAL",
            "graduation": "TEXT",
            "mathematics": "TEXT",
            "application_status": "TEXT DEFAULT 'Pending'"
        }

        for column, definition in migrations.items():
            if column not in columns:
                connection.execute(
                    f"ALTER TABLE students ADD COLUMN {column} {definition}"
                )


# =====================================================
# LOGIN PROTECTION
# =====================================================

def student_required(function):
    @wraps(function)
    def wrapper(*args, **kwargs):
        if "student_id" not in session:
            flash("Please login first.", "warning")
            return redirect(url_for("login"))
        return function(*args, **kwargs)
    return wrapper


def admin_required(function):
    @wraps(function)
    def wrapper(*args, **kwargs):
        if not session.get("admin_logged_in"):
            return redirect(url_for("admin_login"))
        return function(*args, **kwargs)
    return wrapper


# =====================================================
# HOME PAGE
# =====================================================

@app.route("/")
def home():
    return render_template("index.html")


# =====================================================
# STUDENT REGISTRATION
# =====================================================

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        category = request.form.get("category", "").strip()
        percentage_text = request.form.get("percentage", "").strip()
        graduation = request.form.get("graduation", "").strip()
        mathematics = request.form.get("mathematics", "").strip()

        if not name or not email or not password:
            flash("Please fill all required fields.", "danger")
            return redirect(url_for("register"))

        if len(password) < 6:
            flash("Password must contain at least 6 characters.", "danger")
            return redirect(url_for("register"))

        percentage = None

        if percentage_text:
            try:
                percentage = float(percentage_text)
                if not 0 <= percentage <= 100:
                    raise ValueError
            except ValueError:
                flash("Enter a valid percentage.", "danger")
                return redirect(url_for("register"))

        try:
            with get_connection() as connection:
                connection.execute("""
                    INSERT INTO students
                    (name, email, password, category, percentage,
                     graduation, mathematics)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (
                    name,
                    email,
                    generate_password_hash(password),
                    category,
                    percentage,
                    graduation,
                    mathematics
                ))

            flash("Registration successful. Please login.", "success")
            return redirect(url_for("login"))

        except sqlite3.IntegrityError:
            flash("Email is already registered.", "danger")

    return render_template("register.html")


# =====================================================
# STUDENT LOGIN
# =====================================================

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        with get_connection() as connection:
            student = connection.execute(
                "SELECT * FROM students WHERE email = ?",
                (email,)
            ).fetchone()

        if student and check_password_hash(student["password"], password):
            session.clear()
            session["student_id"] = student["id"]
            session["student_name"] = student["name"]
            return redirect(url_for("dashboard"))

        flash("Invalid email or password.", "danger")

    return render_template("login.html")


# =====================================================
# STUDENT DASHBOARD
# =====================================================

@app.route("/dashboard")
@student_required
def dashboard():
    with get_connection() as connection:
        student = connection.execute(
            "SELECT * FROM students WHERE id = ?",
            (session["student_id"],)
        ).fetchone()

    if not student:
        session.clear()
        return redirect(url_for("login"))

    return render_template("dashboard.html", student=student)


# =====================================================
# COURSE RECOMMENDATION DATA
# 15 COURSES FOR EVERY INTEREST AREA
# =====================================================

COURSE_GROUPS = {
    "computer science": [
        "Master of Computer Applications (MCA)",
        "M.Sc. Computer Science",
        "M.Sc. Information Technology",
        "M.Sc. Software Engineering",
        "M.Sc. Computer Applications",
        "M.Sc. Computer Networks",
        "M.Sc. Human Computer Interaction",
        "PG Diploma in Computer Applications",
        "PG Diploma in Software Development",
        "PG Diploma in Web Development",
        "M.Sc. Cloud Computing",
        "M.Sc. Cyber Security",
        "M.Sc. Big Data Analytics",
        "M.Sc. Internet of Things",
        "M.Sc. Blockchain Technology"
    ],

    "data science": [
        "M.Sc. Data Science",
        "MCA with Data Science Specialization",
        "M.Sc. Business Analytics",
        "M.Sc. Big Data Analytics",
        "M.Sc. Statistics",
        "M.Sc. Applied Mathematics",
        "PG Diploma in Data Science",
        "PG Diploma in Data Analytics",
        "M.Sc. Artificial Intelligence",
        "M.Sc. Information Technology",
        "M.Sc. Computational Science",
        "M.Sc. Machine Learning",
        "M.Sc. Data Engineering",
        "PG Certificate in Business Intelligence",
        "PG Diploma in Statistical Computing"
    ],

    "artificial intelligence": [
        "M.Sc. Artificial Intelligence",
        "MCA with AI Specialization",
        "M.Sc. Machine Learning",
        "M.Sc. Deep Learning",
        "M.Sc. Data Science",
        "M.Sc. Robotics",
        "M.Sc. Computational Science",
        "PG Diploma in Artificial Intelligence",
        "PG Diploma in Machine Learning",
        "M.Sc. Natural Language Processing",
        "M.Sc. Computer Vision",
        "M.Sc. Intelligent Systems",
        "PG Certificate in AI Applications",
        "M.Sc. Cognitive Computing",
        "PG Diploma in Robotics"
    ],

    "cybersecurity": [
        "M.Sc. Cyber Security",
        "M.Sc. Information Security",
        "M.Sc. Computer Networks",
        "M.Sc. Information Technology",
        "MCA with Cyber Security Specialization",
        "PG Diploma in Cyber Security",
        "PG Diploma in Network Security",
        "M.Sc. Digital Forensics",
        "PG Certificate in Ethical Security",
        "M.Sc. Secure Software Systems",
        "PG Diploma in Information Security",
        "M.Sc. Network Administration",
        "PG Diploma in Digital Forensics",
        "M.Sc. IT Infrastructure",
        "PG Certificate in Security Management"
    ],

    "business": [
        "Master of Business Administration (MBA)",
        "M.Sc. Business Analytics",
        "M.Sc. Management Information Systems",
        "PG Diploma in Business Analytics",
        "M.Sc. Finance",
        "M.Sc. Digital Business",
        "M.Sc. Project Management",
        "PG Diploma in Management",
        "MBA in Business Analytics",
        "MBA in Information Technology",
        "PG Diploma in Human Resource Management",
        "PG Diploma in Marketing Management",
        "M.Sc. Operations Management",
        "PG Certificate in Entrepreneurship",
        "M.Sc. Financial Analytics"
    ],

    "web development": [
        "Master of Computer Applications (MCA)",
        "M.Sc. Computer Science",
        "M.Sc. Software Engineering",
        "M.Sc. Information Technology",
        "PG Diploma in Web Development",
        "PG Diploma in Full Stack Development",
        "M.Sc. Human Computer Interaction",
        "PG Certificate in Frontend Development",
        "PG Certificate in Backend Development",
        "PG Diploma in UI Development",
        "M.Sc. Application Development",
        "PG Diploma in Mobile App Development",
        "M.Sc. Internet Technologies",
        "PG Certificate in Web Technologies",
        "PG Diploma in Software Testing"
    ],

    "cloud computing": [
        "M.Sc. Cloud Computing",
        "M.Sc. Information Technology",
        "M.Sc. Computer Networks",
        "Master of Computer Applications (MCA)",
        "PG Diploma in Cloud Computing",
        "M.Sc. Software Engineering",
        "PG Certificate in Cloud Administration",
        "PG Diploma in DevOps",
        "M.Sc. Distributed Systems",
        "PG Diploma in Cloud Security",
        "M.Sc. IT Infrastructure",
        "PG Certificate in Virtualization",
        "M.Sc. Network Engineering",
        "PG Diploma in Cloud Architecture",
        "PG Certificate in Site Reliability Engineering"
    ],

    "research": [
        "M.Sc. Computer Science",
        "M.Sc. Information Technology",
        "M.Sc. Data Science",
        "M.Sc. Artificial Intelligence",
        "M.Sc. Mathematics",
        "M.Sc. Statistics",
        "M.Sc. Computational Science",
        "Research-oriented Postgraduate Computing Program",
        "PG Diploma in Research Methodology",
        "M.Sc. Cyber Security",
        "M.Sc. Software Engineering",
        "M.Sc. Robotics",
        "M.Sc. Human Computer Interaction",
        "PG Diploma in Academic Research",
        "Doctoral Pathway After Required Qualifications"
    ]
}


CAREER_GROUPS = {
    "computer science": [
        "Software Developer",
        "Web Developer",
        "Application Developer",
        "System Analyst",
        "Database Administrator",
        "Software Tester"
    ],
    "data science": [
        "Data Analyst",
        "Data Scientist",
        "Business Analyst",
        "Data Engineer",
        "Business Intelligence Analyst"
    ],
    "artificial intelligence": [
        "AI Developer",
        "Machine Learning Engineer",
        "AI Research Assistant",
        "Data Scientist",
        "Computer Vision Developer"
    ],
    "cybersecurity": [
        "Cybersecurity Analyst",
        "Security Analyst",
        "Network Administrator",
        "Information Security Associate",
        "Security Consultant"
    ],
    "business": [
        "Business Analyst",
        "Project Coordinator",
        "Management Analyst",
        "Business Consultant",
        "Operations Analyst"
    ],
    "web development": [
        "Frontend Developer",
        "Backend Developer",
        "Full Stack Developer",
        "UI Developer",
        "Web Application Developer"
    ],
    "cloud computing": [
        "Cloud Support Associate",
        "Cloud Engineer",
        "System Administrator",
        "DevOps Associate",
        "Cloud Security Associate"
    ],
    "research": [
        "Research Assistant",
        "Academic Researcher",
        "Data Research Analyst",
        "AI Research Assistant",
        "Lecturer after required qualifications"
    ]
}


SKILL_GROUPS = {
    "computer science": [
        "Python", "Java", "C and C++", "HTML and CSS",
        "JavaScript", "SQL", "Data Structures", "Problem Solving"
    ],
    "data science": [
        "Python", "SQL", "Statistics", "Excel",
        "Data Visualization", "Pandas", "Machine Learning", "Power BI"
    ],
    "artificial intelligence": [
        "Python", "Mathematics", "Statistics", "Machine Learning",
        "Deep Learning", "Data Analysis", "Neural Networks"
    ],
    "cybersecurity": [
        "Computer Networks", "Linux Fundamentals", "Network Security",
        "Python", "Database Security", "Risk Assessment"
    ],
    "business": [
        "Communication", "Excel", "Business Analysis",
        "Project Management", "Presentation", "Data Interpretation"
    ],
    "web development": [
        "HTML", "CSS", "JavaScript", "Python",
        "Flask", "SQL", "Responsive Design"
    ],
    "cloud computing": [
        "Cloud Fundamentals", "Linux", "Networking",
        "Python", "Database", "Virtualization"
    ],
    "research": [
        "Research Methodology", "Academic Writing", "Statistics",
        "Critical Thinking", "Data Analysis", "Presentation Skills"
    ]
}



INTEREST_ALIASES = {
    "computer science": "computer science",
    "artificial intelligence": "artificial intelligence",
    "data science": "data science",
    "cybersecurity": "cybersecurity",
    "cyber security": "cybersecurity",
    "web development": "web development",
    "app development": "web development",
    "software development": "computer science",
    "cloud computing": "cloud computing",
    "business": "business",
    "business management": "business",
    "research": "research",
    "research and development": "research",
    "machine learning": "artificial intelligence",
    "internet of things": "computer science",
    "internet of things (iot)": "computer science",
    "networking": "computer science",
    "computer networking": "computer science",
    "database management": "computer science",
    "digital marketing": "business",
    "ai": "artificial intelligence",
    "ml": "artificial intelligence"
}



def clean_percentage(value):
    try:
        number = float(value)
        if 0 <= number <= 100:
            return number
    except (TypeError, ValueError):
        pass
    return None


def generate_recommendation(form):
    graduation = form.get("graduation", "").strip()
    percentage = clean_percentage(form.get("percentage", ""))
    mathematics = form.get("mathematics", "").strip()
    raw_interest = form.get("interest", "").strip().lower()

    if percentage is None:
        return None, "Please enter a valid percentage between 0 and 100."

    if mathematics.lower() not in (
        "yes", "no", "not studied", "currently studying"
    ):
        return None, "Please select your mathematics background."

    if not raw_interest:
        return None, "Please select a valid interest field."

    interest = INTEREST_ALIASES.get(raw_interest, raw_interest)

    if interest not in COURSE_GROUPS:
        return None, "Please select a valid interest field."

    courses = COURSE_GROUPS[interest][:15]

    next_steps = []

    if percentage >= 75:
        next_steps.extend([
            "Explore suitable postgraduate programs.",
            "Build a strong academic and project portfolio.",
            "Look for relevant internships and research opportunities."
        ])
    elif percentage >= 50:
        next_steps.extend([
            "Check course eligibility requirements.",
            "Improve technical and programming skills.",
            "Build practical projects."
        ])
    else:
        next_steps.extend([
            "Check institution-specific eligibility requirements.",
            "Strengthen academic fundamentals.",
            "Explore suitable foundation or diploma options."
        ])

    if mathematics.lower() in ("no", "not studied"):
        next_steps.append(
            "Check mathematics requirements before applying."
        )

    next_steps.append(
        "Verify course recognition, fees and eligibility from official college websites."
    )

    question_fields = [
        ("Highest qualification", graduation),
        ("Graduation percentage", str(percentage)),
        ("Mathematics background", mathematics),
        ("Main interest", raw_interest),
        ("Programming interest", form.get("programming", "")),
        ("Software development interest", form.get("software", "")),
        ("Artificial Intelligence interest", form.get("ai_interest", "")),
        ("Data Science interest", form.get("data_interest", "")),
        ("Cybersecurity interest", form.get("cyber_interest", "")),
        ("Web development interest", form.get("web_interest", "")),
        ("Cloud computing interest", form.get("cloud_interest", "")),
        ("IT industry interest", form.get("it_industry", "")),
        ("Government job interest", form.get("government_job", "")),
        ("Preferred next step", form.get("next_step", "")),
        ("Long-term career goal", form.get("career_goal", ""))
    ]

    result = {
        "recommendations": courses,
        "courses": courses,
        "career_paths": CAREER_GROUPS[interest],
        "skills": SKILL_GROUPS[interest],
        "next_steps": next_steps,
        "questions": question_fields,
        "graduation": graduation,
        "percentage": percentage,
        "mathematics": mathematics,
        "interest": raw_interest
    }

    return result, None


# =====================================================
# RECOMMENDATION ROUTE
# =====================================================

@app.route("/recommendation", methods=["GET", "POST"])
@student_required
def recommendation():

    if request.method == "POST":
        result, error = generate_recommendation(request.form)

        if error:
            flash(error, "danger")
            return redirect(url_for("recommendation"))

        return render_template(
            "recommendation.html",
            recommendations=result["recommendations"],
            courses=result["courses"],
            career_paths=result["career_paths"],
            skills=result["skills"],
            next_steps=result["next_steps"],
            questions=result["questions"],
            graduation=result["graduation"],
            percentage=result["percentage"],
            mathematics=result["mathematics"],
            interest=result["interest"]
        )

    return render_template(
        "recommendation.html",
        recommendations=[],
        courses=[],
        career_paths=[],
        skills=[],
        next_steps=[],
        questions=[],
        graduation="",
        percentage="",
        mathematics="",
        interest=""
    )


# =====================================================
# ADMIN LOGIN
# =====================================================

@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        username = request.form.get("username", "")
        password = request.form.get("password", "")

        admin_username = os.environ.get("ADMIN_USERNAME")
        admin_password = os.environ.get("ADMIN_PASSWORD")

        if (
            admin_username
            and admin_password
            and username == admin_username
            and password == admin_password
        ):
            session.clear()
            session["admin_logged_in"] = True
            return redirect(url_for("admin_dashboard"))

        flash("Invalid admin credentials or admin settings are missing.", "danger")

    return render_template("admin_login.html")


# =====================================================
# ADMIN DASHBOARD
# =====================================================

@app.route("/admin")
@admin_required
def admin_dashboard():
    with get_connection() as connection:
        students = connection.execute("""
            SELECT id, name, email, category, percentage,
                   graduation, application_status
            FROM students
            ORDER BY id DESC
        """).fetchall()

        total_students = connection.execute(
            "SELECT COUNT(*) FROM students"
        ).fetchone()[0]

        pending_students = connection.execute(
            "SELECT COUNT(*) FROM students WHERE application_status = 'Pending'"
        ).fetchone()[0]

        approved_students = connection.execute(
            "SELECT COUNT(*) FROM students WHERE application_status = 'Approved'"
        ).fetchone()[0]

    return render_template(
        "admin.html",
        students=students,
        total_students=total_students,
        pending_students=pending_students,
        approved_students=approved_students
    )


@app.route("/admin/status/<int:student_id>", methods=["POST"])
@admin_required
def update_status(student_id):
    status = request.form.get("status", "")

    if status not in ("Pending", "Approved", "Rejected"):
        flash("Invalid application status.", "danger")
        return redirect(url_for("admin_dashboard"))

    with get_connection() as connection:
        connection.execute(
            "UPDATE students SET application_status = ? WHERE id = ?",
            (status, student_id)
        )

    flash("Application status updated.", "success")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/logout")
def admin_logout():
    session.clear()
    return redirect(url_for("admin_login"))


# =====================================================
# STUDENT LOGOUT
# =====================================================

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))


# =====================================================
# COLLEGE RECOMMENDATION
# =====================================================

@app.route("/college-recommendation")
@student_required
def college_recommendation():
    colleges = [
        {
            "name": "RTM Nagpur University",
            "location": "Nagpur, Maharashtra",
            "course": "Computer Applications and related programs"
        },
        {
            "name": "Savitribai Phule Pune University",
            "location": "Pune, Maharashtra",
            "course": "Computer Science and related programs"
        },
        {
            "name": "University of Mumbai",
            "location": "Mumbai, Maharashtra",
            "course": "Computer Applications and related programs"
        }
    ]

    return render_template(
        "college_recommendation.html",
        colleges=colleges
    )


# =====================================================
# EDUBOT CHATBOT
# =====================================================

def detect_language(message):
    if re.search(r"[\u0900-\u097F]", message):
        return "hi"

    hinglish_words = [
        "kya", "kaise", "hai", "hain", "ka", "ki", "ke",
        "mujhe", "batao", "chahiye", "karo", "hota",
        "kons", "kaunsa", "kitna", "kyun", "baad"
    ]

    for word in hinglish_words:
        if re.search(r"\b" + word + r"\b", message.lower()):
            return "hinglish"

    return "en"


def chatbot_answer(message):
    language = detect_language(message)

    corrections = {
        "docements": "documents",
        "docement": "document",
        "requeried": "required",
        "requred": "required",
        "eligiblity": "eligibility",
        "admisson": "admission",
        "scholership": "scholarship",
        "collage": "college",
        "carear": "career",
        "intership": "internship"
    }

    for wrong, correct in corrections.items():
        message = re.sub(
            r"\b" + re.escape(wrong) + r"\b",
            correct,
            message
        )

    message = re.sub(r"[^\w\s]", " ", message)
    message = re.sub(r"\s+", " ", message).strip()

    answers = [
        (
            ["career after mca", "after mca", "mca career",
             "mca jobs", "jobs after mca"],
            "After MCA, possible career options include Software Developer, Web Developer, Backend Developer, Database Administrator, System Analyst, QA Engineer and Application Developer. Build practical projects, improve programming skills and apply for relevant internships.",
            "MCA के बाद Software Developer, Web Developer, Backend Developer, Database Administrator, System Analyst और QA Engineer जैसे करियर विकल्प हो सकते हैं। प्रोजेक्ट बनाएं और प्रोग्रामिंग का अभ्यास करें।",
            "MCA ke baad Software Developer, Web Developer, Backend Developer, Database Administrator, System Analyst aur QA Engineer jaise career options ho sakte hain. Projects banayein aur programming practise karein."
        ),
        (
            ["documents", "document", "required documents", "which documents"],
            "Common admission documents may include Class 10 and 12 mark sheets, graduation mark sheets where applicable, transfer certificate, migration certificate, identity proof, photographs and applicable category certificates. Check the official college notice for the exact list.",
            "प्रवेश के लिए 10वीं और 12वीं की मार्कशीट, लागू होने पर ग्रेजुएशन मार्कशीट, ट्रांसफर सर्टिफिकेट, माइग्रेशन सर्टिफिकेट, पहचान पत्र, फोटो और लागू प्रमाणपत्र मांगे जा सकते हैं।",
            "Admission ke liye 10th, 12th marksheets, applicable graduation marksheets, transfer certificate, migration certificate, ID proof aur photos maange ja sakte hain. Exact list official notice mein check karein."
        ),
        (
            ["eligibility", "eligible", "qualification"],
            "Eligibility depends on the course and institution. Undergraduate programs generally require Class 12, while postgraduate programs generally require a relevant bachelor's degree. Some courses may require minimum marks, mathematics or an entrance examination.",
            "पात्रता कोर्स और कॉलेज पर निर्भर करती है। UG के लिए सामान्यतः 12वीं और PG के लिए संबंधित स्नातक डिग्री चाहिए। कुछ कोर्स में न्यूनतम अंक, गणित या प्रवेश परीक्षा जरूरी हो सकती है।",
            "Eligibility course aur college par depend karti hai. UG ke liye generally 12th aur PG ke liye relevant bachelor's degree chahiye. Kuch courses mein minimum marks, maths ya entrance exam required ho sakta hai."
        ),
        (
            ["admission", "how to apply", "application process"],
            "The admission process generally includes visiting the official website, registering, filling personal and academic details, selecting a course, uploading documents and paying the applicable fee. Follow the current official admission notification.",
            "प्रवेश प्रक्रिया में आधिकारिक वेबसाइट पर रजिस्ट्रेशन, व्यक्तिगत और शैक्षणिक जानकारी भरना, कोर्स चुनना, दस्तावेज अपलोड करना और लागू फीस जमा करना शामिल हो सकता है।",
            "Admission process mein official website par registration, details fill karna, course select karna, documents upload karna aur applicable fees pay karna shamil ho sakta hai."
        ),
        (
            ["fees", "fee structure", "tuition fee"],
            "Course fees vary by institution and program. They may include tuition, registration, examination and other charges. Check the latest official fee structure before applying.",
            "कोर्स की फीस कॉलेज और प्रोग्राम के अनुसार अलग होती है। इसमें ट्यूशन, रजिस्ट्रेशन और परीक्षा शुल्क शामिल हो सकते हैं।",
            "Course fees college aur program ke hisaab se alag hoti hain. Admission se pehle latest official fee structure check karein."
        ),
        (
            ["scholarship", "financial assistance"],
            "Scholarships provide financial support to eligible students. Eligibility may depend on family income, academic marks, category and scheme rules. Check official National and State Scholarship Portals.",
            "छात्रवृत्ति योग्य विद्यार्थियों को आर्थिक सहायता देती है। पात्रता आय, अंक, श्रेणी और योजना के नियमों पर निर्भर कर सकती है।",
            "Scholarship eligible students ko financial support deti hai. Eligibility income, marks, category aur scheme rules par depend kar sakti hai."
        ),
        (
            ["what is mca", "mca course", "master of computer applications", "mca"],
            "MCA stands for Master of Computer Applications. It is a postgraduate program focused on programming, software development, databases and computer applications. Eligibility and duration depend on university regulations.",
            "MCA का पूरा नाम Master of Computer Applications है। यह पोस्टग्रेजुएट कोर्स है जिसमें प्रोग्रामिंग, सॉफ्टवेयर डेवलपमेंट, डेटाबेस और कंप्यूटर एप्लिकेशन पढ़ाए जाते हैं।",
            "MCA ka full form Master of Computer Applications hai. Isme programming, software development, databases aur computer applications padhaye jaate hain."
        ),
        (
            ["programming", "programming language", "coding"],
            "Popular programming languages include Python, Java, C, C++ and JavaScript. Python is useful for automation, AI and data science. Java is used in application development, while JavaScript is important for web development.",
            "Python, Java, C, C++ और JavaScript लोकप्रिय प्रोग्रामिंग भाषाएं हैं। Python AI और डेटा साइंस में उपयोगी है, जबकि JavaScript वेब डेवलपमेंट में काम आती है।",
            "Python, Java, C, C++ aur JavaScript popular programming languages hain. Python AI aur data science mein useful hai, Java applications mein aur JavaScript web development mein kaam aati hai."
        ),
        (
            ["internship", "internships"],
            "Internships provide practical workplace experience and help students develop technical and communication skills. Search company career pages, college placement cells and recognized internship platforms.",
            "इंटर्नशिप विद्यार्थियों को कार्य अनुभव देती है और तकनीकी व कम्युनिकेशन कौशल विकसित करती है। कॉलेज प्लेसमेंट सेल और कंपनियों की आधिकारिक वेबसाइट देखें।",
            "Internship se practical experience aur skills develop hote hain. College placement cell aur company ki official website par opportunities dekhein."
        ),
        (
            ["resume", "cv"],
            "A professional resume should include contact details, career objective, education, technical skills, projects, internships and certifications. Keep it accurate and relevant to the role.",
            "अच्छे रिज्यूमे में संपर्क जानकारी, करियर उद्देश्य, शिक्षा, तकनीकी कौशल, प्रोजेक्ट, इंटर्नशिप और सर्टिफिकेट शामिल होने चाहिए।",
            "Resume mein contact details, career objective, education, technical skills, projects, internships aur certifications add karein."
        ),
        (
            ["frontend", "backend", "front end", "back end"],
            "Frontend is the user interface people see and interact with. HTML, CSS and JavaScript are common frontend technologies. Backend handles application logic, authentication, database operations and server processing. Python Flask is a backend framework.",
            "Frontend वेबसाइट का दिखाई देने वाला हिस्सा है, जिसमें HTML, CSS और JavaScript उपयोग होते हैं। Backend में लॉजिक, लॉगिन, डेटाबेस और सर्वर का काम होता है।",
            "Frontend application ka visible part hota hai jisme HTML, CSS aur JavaScript use hote hain. Backend mein logic, login, database aur server processing hoti hai. Flask Python backend framework hai."
        ),
        (
            ["database", "sqlite", "mysql"],
            "A database stores and organizes application information. SQLite is a lightweight database that stores data in a local file. MySQL and PostgreSQL are other commonly used database systems.",
            "डेटाबेस एप्लिकेशन की जानकारी को व्यवस्थित रूप से स्टोर करता है। SQLite एक हल्का डेटाबेस है जो लोकल फाइल में डेटा रखता है।",
            "Database application ka data store karta hai. SQLite local file mein data rakhta hai. MySQL aur PostgreSQL bhi commonly used databases hain."
        ),
        (
            ["machine learning"],
            "Machine Learning is a field of Artificial Intelligence where computer systems learn patterns from data to make predictions. Main types include supervised, unsupervised and reinforcement learning.",
            "Machine Learning, AI का एक क्षेत्र है जिसमें कंप्यूटर डेटा से पैटर्न सीखकर अनुमान लगाता है। इसके मुख्य प्रकार Supervised, Unsupervised और Reinforcement Learning हैं।",
            "Machine Learning AI ka field hai jahan computer data se patterns learn karke predictions karta hai. Iske types supervised, unsupervised aur reinforcement learning hain."
        ),
        (
            ["artificial intelligence", "what is ai", "ai in education"],
            "Artificial Intelligence develops systems that perform tasks normally requiring human-like intelligence. In education, AI can support personalized learning, student guidance and feedback.",
            "Artificial Intelligence ऐसे सिस्टम विकसित करती है जो सामान्यतः मानवीय बुद्धिमत्ता वाले कार्य करते हैं। शिक्षा में यह व्यक्तिगत सीखने और मार्गदर्शन में मदद कर सकती है।",
            "AI aise systems banata hai jo intelligent tasks perform karte hain. Education mein personalized learning, student guidance aur feedback mein help kar sakta hai."
        ),
        (
            ["cybersecurity", "cyber security"],
            "Cybersecurity protects computers, networks and information from unauthorized access and digital threats. Strong unique passwords, multi-factor authentication and software updates improve security.",
            "Cybersecurity कंप्यूटर, नेटवर्क और डेटा को डिजिटल खतरों से सुरक्षित रखती है। मजबूत पासवर्ड और सॉफ्टवेयर अपडेट महत्वपूर्ण हैं।",
            "Cybersecurity computers, networks aur data ko digital threats se protect karti hai. Strong passwords aur updates use karein."
        ),
        (
            ["cloud computing"],
            "Cloud computing provides services such as storage, servers, databases and software over the internet. Common service models are IaaS, PaaS and SaaS.",
            "Cloud Computing इंटरनेट के माध्यम से स्टोरेज, सर्वर और डेटाबेस जैसी सेवाएं देता है। इसके मॉडल IaaS, PaaS और SaaS हैं।",
            "Cloud Computing internet ke through storage, servers aur database services provide karta hai. IaaS, PaaS aur SaaS iske models hain."
        ),
        (
            ["placement", "campus placement"],
            "Campus placement allows companies to recruit students through educational institutions. Selection may include aptitude tests, technical interviews and HR rounds. Prepare core subjects, communication and projects.",
            "कैंपस प्लेसमेंट में कंपनियां कॉलेज के माध्यम से विद्यार्थियों का चयन करती हैं। इसमें aptitude, technical और HR rounds हो सकते हैं।",
            "Campus placement mein companies college ke through students select karti hain. Aptitude, technical aur HR rounds ke liye prepare karein."
        ),
        (
            ["interview", "interview preparation"],
            "Prepare for interviews by revising technical concepts, practising a short self-introduction and learning to explain your projects clearly. Research the organization and answer honestly.",
            "इंटरव्यू के लिए तकनीकी विषयों की तैयारी करें, अपना परिचय तैयार करें और प्रोजेक्ट समझाने का अभ्यास करें।",
            "Interview ke liye technical concepts revise karein, self-introduction prepare karein aur projects explain karne ki practice karein."
        ),
        (
            ["data science", "data scientist"],
            "Data Science combines statistics, programming and domain knowledge to extract insights from data. Students can begin with Python, SQL, statistics and data visualization.",
            "Data Science में Statistics और Programming की मदद से डेटा से उपयोगी जानकारी निकाली जाती है। Python, SQL और Statistics से शुरुआत करें।",
            "Data Science mein statistics aur programming se data ka analysis hota hai. Python, SQL aur statistics se learning start karein."
        ),
        (
            ["career", "career guidance", "career options"],
            "Career planning means identifying your interests, strengths and goals, then choosing suitable education and skills. Research job roles, build practical projects and seek guidance from teachers or career counsellors.",
            "करियर प्लानिंग में अपनी रुचि, क्षमता और लक्ष्य पहचानकर सही शिक्षा और कौशल चुनना शामिल है।",
            "Career planning mein apne interests, strengths aur goals identify karke suitable course aur skills choose karte hain."
        ),
        (
            ["mathematics", "maths"],
            "Mathematics requirements depend on the course and institution. Some programs require mathematics at Class 12 or graduation level. Check the official prospectus for exact rules.",
            "गणित की आवश्यकता कोर्स और कॉलेज पर निर्भर करती है। कुछ कोर्स में 12वीं या ग्रेजुएशन स्तर पर गणित जरूरी हो सकता है।",
            "Maths ki requirement course aur college par depend karti hai. Exact rules ke liye official prospectus check karein."
        )
    ]

    if message in ("hello", "hi", "hey", "good morning", "good evening"):
        return (
            "Hello! I am EduBot. Ask me about admission, eligibility, documents, fees, scholarships, MCA, careers and technology."
            if language == "en" else
            "नमस्ते! मैं EduBot हूँ। आप प्रवेश, पात्रता, दस्तावेज, फीस, छात्रवृत्ति, MCA और करियर के बारे में पूछ सकते हैं।"
            if language == "hi" else
            "Hello! Main EduBot hoon. Aap admission, eligibility, documents, fees, scholarship, MCA aur career ke baare mein pooch sakte hain."
        )

    if message in ("thanks", "thank you", "thankyou"):
        return (
            "You're welcome! Feel free to ask another academic question."
            if language == "en" else
            "आपका स्वागत है! पढ़ाई से जुड़ा कोई और सवाल पूछ सकते हैं।"
            if language == "hi" else
            "You're welcome! Aap study se related aur questions pooch sakte hain."
        )

    for keywords, english, hindi, hinglish in answers:
        for keyword in keywords:
            if re.search(
                r"(?<!\w)" + re.escape(keyword) + r"(?!\w)",
                message
            ):
                return {
                    "en": english,
                    "hi": hindi,
                    "hinglish": hinglish
                }[language]

    return (
        "I could not find an exact answer. Please ask about admission, eligibility, documents, fees, scholarships, MCA, careers, programming, internships, projects, AI or cybersecurity."
        if language == "en" else
        "मुझे आपके सवाल का सही उत्तर नहीं मिला। कृपया प्रवेश, पात्रता, दस्तावेज, फीस, छात्रवृत्ति, MCA, करियर या AI के बारे में पूछें।"
        if language == "hi" else
        "Mujhe exact answer nahi mila. Aap admission, eligibility, documents, fees, scholarship, MCA, career, programming, internship ya AI ke baare mein pooch sakte hain."
    )


@app.route("/chatbot")
@student_required
def chatbot():
    return render_template("chatbot.html")


@app.route("/chatbot/reply", methods=["POST"])
@student_required
def chatbot_reply():
    data = request.get_json(silent=True) or {}
    message = str(data.get("message", "")).strip()

    if not message:
        return jsonify({"reply": "Please enter your question."}), 400

    if len(message) > 500:
        return jsonify({
            "reply": "Please keep your question within 500 characters."
        }), 400

    return jsonify({"reply": chatbot_answer(message)})


# =====================================================
# ERROR HANDLING
# =====================================================

@app.errorhandler(404)
def page_not_found(error):
    return "Page not found. Please check the URL.", 404


@app.errorhandler(500)
def internal_server_error(error):
    app.logger.exception("Internal server error")
    return "Something went wrong. Please check the application logs.", 500


# =====================================================
# START APPLICATION
# =====================================================

create_database()

if __name__ == "__main__":
    app.run(debug=True)
