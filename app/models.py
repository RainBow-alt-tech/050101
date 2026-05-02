from datetime import datetime, timezone
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from app import db

def get_utc_now():
    return datetime.now(timezone.utc)

class User(UserMixin, db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(128))
    role = db.Column(db.String(20), nullable=False)
    name = db.Column(db.String(64))
    avatar = db.Column(db.String(200), default='default_avatar.png')
    created_at = db.Column(db.DateTime, default=get_utc_now)
    last_login = db.Column(db.DateTime)
    
    courses_taught = db.relationship('Course', backref='teacher', lazy='dynamic')
    enrollments = db.relationship('Enrollment', backref='student', lazy='dynamic')
    assignments_submitted = db.relationship('AssignmentSubmission', backref='student', lazy='dynamic')
    quiz_attempts = db.relationship('QuizAttempt', backref='student', lazy='dynamic')
    study_records = db.relationship('StudyRecord', backref='student', lazy='dynamic')
    wrong_questions = db.relationship('WrongQuestion', backref='student', lazy='dynamic')
    notifications = db.relationship('Notification', backref='user', lazy='dynamic')
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def is_teacher(self):
        return self.role == 'teacher'
    
    def is_student(self):
        return self.role == 'student'

class Course(db.Model):
    __tablename__ = 'courses'
    
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    category = db.Column(db.String(50))
    difficulty = db.Column(db.String(20), default='beginner')
    teacher_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    thumbnail = db.Column(db.String(200))
    is_published = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=get_utc_now)
    updated_at = db.Column(db.DateTime, default=get_utc_now, onupdate=get_utc_now)
    
    chapters = db.relationship('Chapter', backref='course', lazy='dynamic', cascade='all, delete-orphan')
    enrollments = db.relationship('Enrollment', backref='course', lazy='dynamic', cascade='all, delete-orphan')
    assignments = db.relationship('Assignment', backref='course', lazy='dynamic', cascade='all, delete-orphan')
    quizzes = db.relationship('Quiz', backref='course', lazy='dynamic', cascade='all, delete-orphan')

class Chapter(db.Model):
    __tablename__ = 'chapters'
    
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    course_id = db.Column(db.Integer, db.ForeignKey('courses.id'))
    order = db.Column(db.Integer, default=0)
    content = db.Column(db.Text)
    video_url = db.Column(db.String(200))
    document_url = db.Column(db.String(200))
    created_at = db.Column(db.DateTime, default=get_utc_now)
    
    study_records = db.relationship('StudyRecord', backref='chapter', lazy='dynamic')

class Enrollment(db.Model):
    __tablename__ = 'enrollments'
    
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    course_id = db.Column(db.Integer, db.ForeignKey('courses.id'))
    enrolled_at = db.Column(db.DateTime, default=get_utc_now)
    progress = db.Column(db.Float, default=0.0)
    last_accessed = db.Column(db.DateTime, default=get_utc_now)

class StudyRecord(db.Model):
    __tablename__ = 'study_records'
    
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    chapter_id = db.Column(db.Integer, db.ForeignKey('chapters.id'))
    study_duration = db.Column(db.Integer, default=0)
    is_completed = db.Column(db.Boolean, default=False)
    first_studied = db.Column(db.DateTime, default=get_utc_now)
    completed_at = db.Column(db.DateTime)
    last_studied = db.Column(db.DateTime, default=get_utc_now, onupdate=get_utc_now)

class Assignment(db.Model):
    __tablename__ = 'assignments'
    
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    course_id = db.Column(db.Integer, db.ForeignKey('courses.id'))
    chapter_id = db.Column(db.Integer, db.ForeignKey('chapters.id'))
    file_url = db.Column(db.String(200))
    due_date = db.Column(db.DateTime)
    max_score = db.Column(db.Integer, default=100)
    created_at = db.Column(db.DateTime, default=get_utc_now)
    updated_at = db.Column(db.DateTime, default=get_utc_now, onupdate=get_utc_now)
    
    submissions = db.relationship('AssignmentSubmission', backref='assignment', lazy='dynamic')

class AssignmentSubmission(db.Model):
    __tablename__ = 'assignment_submissions'
    
    id = db.Column(db.Integer, primary_key=True)
    assignment_id = db.Column(db.Integer, db.ForeignKey('assignments.id'))
    student_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    file_url = db.Column(db.String(200))
    content = db.Column(db.Text)
    submitted_at = db.Column(db.DateTime, default=get_utc_now)
    score = db.Column(db.Float)
    feedback = db.Column(db.Text)
    graded_at = db.Column(db.DateTime)
    is_late = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=get_utc_now)

class Quiz(db.Model):
    __tablename__ = 'quizzes'
    
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    course_id = db.Column(db.Integer, db.ForeignKey('courses.id'))
    chapter_id = db.Column(db.Integer, db.ForeignKey('chapters.id'))
    time_limit = db.Column(db.Integer)
    max_score = db.Column(db.Integer, default=100)
    is_published = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=get_utc_now)
    updated_at = db.Column(db.DateTime, default=get_utc_now, onupdate=get_utc_now)
    
    questions = db.relationship('Question', backref='quiz', lazy='dynamic', cascade='all, delete-orphan')
    attempts = db.relationship('QuizAttempt', backref='quiz', lazy='dynamic')

class Question(db.Model):
    __tablename__ = 'questions'
    
    id = db.Column(db.Integer, primary_key=True)
    quiz_id = db.Column(db.Integer, db.ForeignKey('quizzes.id'))
    question_type = db.Column(db.String(20), nullable=False)
    content = db.Column(db.Text, nullable=False)
    options = db.Column(db.Text)
    correct_answer = db.Column(db.Text)
    explanation = db.Column(db.Text)
    points = db.Column(db.Integer, default=10)
    order = db.Column(db.Integer, default=0)
    knowledge_point = db.Column(db.String(100))
    created_at = db.Column(db.DateTime, default=get_utc_now)
    updated_at = db.Column(db.DateTime, default=get_utc_now, onupdate=get_utc_now)

class QuizAttempt(db.Model):
    __tablename__ = 'quiz_attempts'
    
    id = db.Column(db.Integer, primary_key=True)
    quiz_id = db.Column(db.Integer, db.ForeignKey('quizzes.id'))
    student_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    score = db.Column(db.Float)
    total_time = db.Column(db.Integer)
    started_at = db.Column(db.DateTime, default=get_utc_now)
    submitted_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=get_utc_now)
    
    answers = db.relationship('QuizAnswer', backref='attempt', lazy='dynamic', cascade='all, delete-orphan')

class QuizAnswer(db.Model):
    __tablename__ = 'quiz_answers'
    
    id = db.Column(db.Integer, primary_key=True)
    attempt_id = db.Column(db.Integer, db.ForeignKey('quiz_attempts.id'))
    question_id = db.Column(db.Integer, db.ForeignKey('questions.id'))
    student_answer = db.Column(db.Text)
    is_correct = db.Column(db.Boolean)
    points_earned = db.Column(db.Float, default=0)
    answered_at = db.Column(db.DateTime, default=get_utc_now)

class WrongQuestion(db.Model):
    __tablename__ = 'wrong_questions'
    
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    question_id = db.Column(db.Integer, db.ForeignKey('questions.id'))
    wrong_answer = db.Column(db.Text)
    correct_answer = db.Column(db.Text)
    attempt_count = db.Column(db.Integer, default=1)
    is_mastered = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=get_utc_now)
    last_reviewed = db.Column(db.DateTime, default=get_utc_now, onupdate=get_utc_now)

class Notification(db.Model):
    __tablename__ = 'notifications'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    title = db.Column(db.String(100), nullable=False)
    message = db.Column(db.Text)
    notification_type = db.Column(db.String(20))
    is_read = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=get_utc_now)
    read_at = db.Column(db.DateTime)
