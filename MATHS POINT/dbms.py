from pymongo import MongoClient

# Connect to MongoDB
client = MongoClient("mongodb://localhost:27017/")
db = client['student_db']
exams_col = db['exams']

# Dictionary of class_subject -> list of exams
exams_dict = {
    "10_Math": [
        {"name": "Maths Test 1", "duration": 60, "total_marks": 50, "form_link": "https://forms.gle/mathform10"},
        {"name": "Algebra Quiz", "duration": 45, "total_marks": 40, "form_link": "https://forms.gle/algebra10"}
    ],
    "12_Physics": [
        {"name": "Physics Midterm", "duration": 50, "total_marks": 45, "form_link": "https://forms.gle/physicsform12"},
        {"name": "Mechanics Quiz", "duration": 35, "total_marks": 30, "form_link": "https://forms.gle/mechanics12"}
    ]
}

# Insert each class_subject as a separate document
for cls_sub, exams in exams_dict.items():
    exams_col.insert_one({
        "class_subject": cls_sub,
        "exams": exams
    })

print("Exams inserted successfully ✅")
