from flask import Flask, render_template, redirect, url_for, request, session, flash
from pymongo import MongoClient
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = 'your_secret_key'

# Connect to MongoDB (local or Atlas)
client = MongoClient("mongodb+srv://student_db:babi2005@cluster0.5q9zecb.mongodb.net/")
db = client['student_db']
users = db['users']
students = db['students']
# ================= Routes ================= #

@app.route('/')
def home():
    if 'user' in session:
        return redirect(url_for('dashboard'))
    return render_template('home.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']

        user = users.find_one({'email': email})
        if user and check_password_hash(user['password'], password):
            # Store basic info in session
            session['user'] = user['fullname']
            session['email'] = user['email']
            session['user_type'] = user.get('user_type', 'student')  # default to student if not set

            flash('Login successful!', 'success')
            
            # Redirect based on user_type
            if user.get('user_type') == 'teacher':
                return redirect(url_for('teacher_dashboard'))
            else:
                return redirect(url_for('dashboard'))
        else:
            flash('Invalid credentials', 'danger')
            return redirect(url_for('login'))

    return render_template('login.html')




@app.route('/dashboard')
def dashboard():
    if 'user' not in session:
        return redirect(url_for('login'))
    return render_template('dashboard.html', user=session['user'])



@app.route('/performance_stats')
def performance_stats():
    if 'user' not in session:
        return redirect(url_for('login'))
    fetch_scores()
    email = session['email']
    user = users.find_one({"email": email})

    if not user:
        flash("User not found!", "danger")
        return redirect(url_for('dashboard'))

    student = students.find_one({"user_id": user['_id']})

    if not student:
        flash("Student record not found!", "danger")
        return redirect(url_for('dashboard'))

    # Fetch marks and class_subject
    marks = student.get('marks', [])
    class_subject = student.get('class_subject')

    # Fetch classmates for averages/highest
    classmates = students.find({"class_subject": class_subject})

    # Compute average and highest for each test
    avg_marks = []
    high_marks = []

    if marks:
        num_tests = len(marks)
        all_marks = [[] for _ in range(num_tests)]

        for s in classmates:
            s_marks = s.get('marks', [])
            for i in range(min(len(s_marks), num_tests)):
                all_marks[i].append(s_marks[i])

        avg_marks = [sum(m)/len(m) if m else 0 for m in all_marks]
        high_marks = [max(m) if m else 0 for m in all_marks]

    return render_template('performance_stats.html',
                           user=user['fullname'],
                           marks=marks,
                           avg_marks=avg_marks,
                           high_marks=high_marks)



@app.route('/new_exams')
def new_exams():
    if 'user' not in session:
        return redirect(url_for('login'))

    # Fetch user from DB using email
    email = session['email']
    user = users.find_one({'email': email})
    if not user or user['user_type'] != 'student':
        flash("Only students can access exams.", "danger")
        return redirect(url_for('dashboard'))

    # Get class_subject for this student
    student = students.find_one({'user_id': user['_id']})
    if not student or 'class_subject' not in student:
        flash("Class/Subject info not found!", "danger")
        return redirect(url_for('dashboard'))

    class_subject = student['class_subject']

    # Fetch exams from exams collection
    doc = db['exams'].find_one({'class_subject': class_subject}, {'_id': 0})
    exams_data = doc['exams'] if doc else []

    return render_template('new_exams.html', exams=exams_data, user=session['user'])


@app.route('/start_exam/<exam_id>')
def start_exam(exam_id):
    if 'user' not in session:
        return redirect(url_for('login'))

    # Later, you can fetch the actual exam from MongoDB using exam_id
    # For now, just show a placeholder page
    return render_template('start_exam.html', exam_id=exam_id, user=session['user'])



@app.route('/fees')
def fees():
    if 'user' not in session:
        return redirect(url_for('login'))

    # Fetch only the current logged-in student
    email = session['email']
    user = users.find_one({"email": email})
    if not user:
        flash("User not found!", "danger")
        return redirect(url_for('dashboard'))

    student = students.find_one({"user_id": user['_id']}, {"fees_paid": 1, "_id": 0})
    fee_status = student['fees_paid'] if student and 'fees_paid' in student else "No fee record available"

    return render_template('fees_status.html', fee_status=fee_status)



@app.route('/logout')
def logout():
    session.pop('user', None)
    flash('You have been logged out.', 'info')
    return redirect(url_for('home'))

# ================= Utility ================= #

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        fullname = request.form['fullname']
        email = request.form['email']
        password = request.form['password']
        confirm_password = request.form['confirm_password']
        phone = request.form.get('phone')
        user_type = request.form.get('user_type')  # student or teacher
        class_subject = request.form.get('class_subject')

        # Check if passwords match
        if password != confirm_password:
            flash("Passwords do not match!", "danger")
            return redirect(url_for('register'))

        # Check if email already exists
        if users.find_one({'email': email}):
            flash("Email already registered. Please login.", "danger")
            return redirect(url_for('login'))

        # Hash the password
        hashed_password = generate_password_hash(password)

        # Insert into users collection
        user_id = users.insert_one({
            'fullname': fullname,
            'email': email,
            'password': hashed_password,
            'user_type': user_type,
            'phone': phone
        }).inserted_id

        # If student, insert into students collection
        if user_type == 'student':
            students.insert_one({
                'user_id': user_id,
                'class_subject': class_subject,
                'fees_paid': "",
                'marks':[]
            })

        flash("Registration successful! Please log in.", "success")
        return redirect(url_for('login'))

    # GET request
    return render_template('register.html')
import gspread
from oauth2client.service_account import ServiceAccountCredentials

def fetch_scores():
    print("Fetching scores from Google Sheets...")

    scope = ["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive"]
    creds = ServiceAccountCredentials.from_json_keyfile_name("credentials.json", scope)
    client = gspread.authorize(creds)

    # Use sheet ID
    SHEET_ID = "1iNkD2qY1kR2-lWfs_t0TN5FiV77je4Uw74lFQNlkYOY"
    sheet = client.open_by_key(SHEET_ID).sheet1

    records = sheet.get_all_records()

    # Update DB first
    for row in records:
        email = row.get("Email")       # must match your sheet header exactly
        marks = row.get("Score")       # e.g., "2/2"

        if email and marks:
            try:
                arr = marks.split('/')
                obtained = float(arr[0])
                total = float(arr[1])
                m = int((obtained / total) * 100)  # percentage
            except (ValueError, IndexError):
                print(f"⚠️ Could not parse marks for {email}: {marks}")
                continue

            user = users.find_one({"email": email})
            if not user:
                print(f"⚠️ User not found for {email}")
                continue

            students.update_one(
                {"user_id": user['_id']},
                {"$push": {"marks": m}}
            )

            print(f"✅ Added marks for {email}: {m}")

    print("Marks updated successfully!")

    # ✅ Clear the entire sheet after updating DB
    # Keep the header (row 1), delete everything else
    all_rows = sheet.get_all_values()
    if len(all_rows) > 1:  # if there are any response rows
        sheet.delete_rows(2, len(all_rows))  # deletes from row 2 to the last row
        print("All student responses cleared, header kept!")
    else:
        print("No responses to delete.")

    print("Google Sheet cleared successfully!")


@app.route('/teacher_dashboard')
def teacher_dashboard():
    if 'user' not in session or session.get('user_type') != 'teacher':
        return redirect(url_for('login'))
    return render_template('teacher_dashboard.html', teacher=session['user'])

@app.route('/teacher_exams')
def teacher_exams():
    if 'user' not in session or session.get('user_type') != 'teacher':
        return redirect(url_for('login'))

    # Fetch all class_subject documents
    all_exams = list(db.exams.find({}))  # each doc has 'class_subject' + 'exams' array

    return render_template('teacher_exams.html', all_exams=all_exams)


@app.route('/add_exam', methods=['GET', 'POST'])
def add_exam():
    if 'user' not in session or session.get('user_type') != 'teacher':
        return redirect(url_for('login'))

    if request.method == 'POST':
        class_subject = request.form['class_subject']
        name = request.form['name']
        duration = int(request.form['duration'])
        total_marks = int(request.form['total_marks'])
        form_link = request.form['form_link']

        new_exam = {
            "name": name,
            "duration": duration,
            "total_marks": total_marks,
            "form_link": form_link
        }

        db.exams.update_one(
            {"class_subject": class_subject},
            {"$push": {"exams": new_exam}},
            upsert=True
        )

        flash("New exam added successfully!", "success")
        return redirect(url_for('teacher_exams'))

    return render_template('add_exam.html')
@app.route('/student_stats')
def student_stats():
    if 'user' not in session or session.get('user_type') != 'teacher':
        return redirect(url_for('login'))

    # Fetch all students
    students_data = list(db.students.find({}, {"_id": 0, "user_id": 1, "class_subject": 1, "marks": 1}))

    # Group by class_subject
    grouped_stats = {}
    for s in students_data:
        user = users.find_one({"_id": s['user_id']})
        if not user:
            continue
        entry = {
            "name": user['fullname'],
            "marks": s.get('marks', [])
        }
        grouped_stats.setdefault(s.get('class_subject', 'Unknown'), []).append(entry)

    return render_template('student_stats.html', student_stats=grouped_stats or {})


@app.route('/fee_details')
def fee_details():
    if 'user' not in session or session.get('user_type') != 'teacher':
        return redirect(url_for('login'))

    # Fetch all students
    students_data = list(db.students.find({}, {"_id": 0, "user_id": 1, "class_subject": 1, "fees_paid": 1}))

    # Group by class_subject
    grouped_fees = {}
    for s in students_data:
        user = users.find_one({"_id": s['user_id']})
        if not user:
            continue
        entry = {
            "name": user['fullname'],
            "fees_paid": s.get("fees_paid", "N/A")
        }
        grouped_fees.setdefault(s.get("class_subject", "Unknown"), []).append(entry)

    return render_template("fee_details.html", grouped_fees=grouped_fees)

if __name__ == '__main__':

    app.run(debug=True)

