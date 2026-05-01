from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from functools import wraps
from datetime import datetime, timedelta
import os
from app import db
from app.models import Course, Chapter, Enrollment, StudyRecord, Assignment, AssignmentSubmission, Quiz, QuizAttempt, WrongQuestion, Notification, User
from app.forms import AssignmentSubmitForm, ProfileForm, PasswordForm

student = Blueprint('student', __name__)

def student_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_student():
            flash('您没有权限访问此页面', 'danger')
            return redirect(url_for('main.index'))
        return f(*args, **kwargs)
    return decorated_function

@student.route('/dashboard')
@login_required
@student_required
def dashboard():
    enrollments = current_user.enrollments.all()
    courses = [e.course for e in enrollments if e.course.is_published]
    
    unread_notifications = current_user.notifications.filter_by(is_read=False).count()
    
    today = datetime.utcnow().date()
    week_ago = today - timedelta(days=7)
    recent_study = current_user.study_records.filter(
        StudyRecord.last_studied >= week_ago
    ).all()
    total_study_time = sum(r.study_duration for r in recent_study)
    
    pending_assignments = db.session.query(Assignment).join(Enrollment).filter(
        Enrollment.student_id == current_user.id,
        Assignment.course_id == Enrollment.course_id,
        Assignment.due_date > datetime.utcnow(),
        ~Assignment.id.in_(
            db.session.query(AssignmentSubmission.assignment_id).filter(
                AssignmentSubmission.student_id == current_user.id
            )
        )
    ).all()
    
    return render_template('student/dashboard.html',
                         courses=courses,
                         unread_notifications=unread_notifications,
                         total_study_time=total_study_time,
                         pending_assignments=pending_assignments)

@student.route('/courses')
@login_required
@student_required
def my_courses():
    enrollments = current_user.enrollments.all()
    courses = [e.course for e in enrollments if e.course.is_published]
    
    course_progress = {}
    for enrollment in enrollments:
        course = enrollment.course
        total_chapters = course.chapters.count()
        if total_chapters > 0:
            completed_chapters = db.session.query(StudyRecord).filter(
                StudyRecord.student_id == current_user.id,
                StudyRecord.chapter_id.in_([c.id for c in course.chapters]),
                StudyRecord.is_completed == True
            ).count()
            progress = (completed_chapters / total_chapters) * 100
        else:
            progress = 0
        course_progress[course.id] = round(progress, 1)
    
    return render_template('student/my_courses.html', courses=courses, course_progress=course_progress)

@student.route('/assignments')
@login_required
@student_required
def assignments():
    enrollments = current_user.enrollments.all()
    course_ids = [e.course_id for e in enrollments]
    
    assignments = Assignment.query.filter(Assignment.course_id.in_(course_ids)).order_by(Assignment.due_date.desc()).all()
    
    submission_status = {}
    for assignment in assignments:
        submission = AssignmentSubmission.query.filter_by(
            assignment_id=assignment.id,
            student_id=current_user.id
        ).first()
        submission_status[assignment.id] = submission
    
    return render_template('student/assignments.html', assignments=assignments, submission_status=submission_status)

@student.route('/assignment/<int:assignment_id>/submit', methods=['GET', 'POST'])
@login_required
@student_required
def submit_assignment(assignment_id):
    assignment = Assignment.query.get_or_404(assignment_id)
    
    enrollment = Enrollment.query.filter_by(
        student_id=current_user.id,
        course_id=assignment.course_id
    ).first()
    
    if not enrollment:
        flash('您没有权限提交此作业', 'danger')
        return redirect(url_for('student.assignments'))
    
    existing_submission = AssignmentSubmission.query.filter_by(
        assignment_id=assignment_id,
        student_id=current_user.id
    ).first()
    
    if existing_submission:
        flash('您已经提交过此作业', 'info')
        return redirect(url_for('student.assignments'))
    
    form = AssignmentSubmitForm()
    if form.validate_on_submit():
        submission = AssignmentSubmission(
            assignment_id=assignment_id,
            student_id=current_user.id,
            content=form.content.data
        )
        
        if form.file.data:
            filename = f"submission_{assignment_id}_{current_user.id}_{datetime.utcnow().timestamp()}_{form.file.data.filename}"
            upload_path = os.path.join('app/static/uploads/submissions', filename)
            os.makedirs(os.path.dirname(upload_path), exist_ok=True)
            form.file.data.save(upload_path)
            submission.file_url = filename
        
        if assignment.due_date and datetime.utcnow() > assignment.due_date:
            submission.is_late = True
        
        db.session.add(submission)
        db.session.commit()
        
        flash('作业提交成功！', 'success')
        return redirect(url_for('student.assignments'))
    
    return render_template('student/submit_assignment.html', form=form, assignment=assignment)

@student.route('/quizzes')
@login_required
@student_required
def quizzes():
    enrollments = current_user.enrollments.all()
    course_ids = [e.course_id for e in enrollments]
    
    quizzes = Quiz.query.filter(
        Quiz.course_id.in_(course_ids),
        Quiz.is_published == True
    ).order_by(Quiz.created_at.desc()).all()
    
    attempt_status = {}
    for quiz in quizzes:
        attempt = QuizAttempt.query.filter_by(
            quiz_id=quiz.id,
            student_id=current_user.id
        ).first()
        attempt_status[quiz.id] = attempt
    
    return render_template('student/quizzes.html', quizzes=quizzes, attempt_status=attempt_status)

@student.route('/wrong-questions')
@login_required
@student_required
def wrong_questions():
    wrong_questions = current_user.wrong_questions.filter_by(is_mastered=False).order_by(WrongQuestion.created_at.desc()).all()
    mastered_count = current_user.wrong_questions.filter_by(is_mastered=True).count()
    
    return render_template('student/wrong_questions.html', 
                         wrong_questions=wrong_questions,
                         mastered_count=mastered_count)

@student.route('/wrong-question/<int:wrong_id>/master', methods=['POST'])
@login_required
@student_required
def mark_mastered(wrong_id):
    wrong_q = WrongQuestion.query.get_or_404(wrong_id)
    if wrong_q.student_id != current_user.id:
        flash('您没有权限操作此题', 'danger')
        return redirect(url_for('student.wrong_questions'))
    
    wrong_q.is_mastered = True
    wrong_q.last_reviewed = datetime.utcnow()
    db.session.commit()
    
    flash('已标记为已掌握', 'success')
    return redirect(url_for('student.wrong_questions'))

@student.route('/notifications')
@login_required
@student_required
def notifications():
    notifications = current_user.notifications.order_by(Notification.created_at.desc()).all()
    
    unread = current_user.notifications.filter_by(is_read=False)
    for n in unread:
        n.is_read = True
        n.read_at = datetime.utcnow()
    db.session.commit()
    
    return render_template('student/notifications.html', notifications=notifications)

@student.route('/profile', methods=['GET', 'POST'])
@login_required
@student_required
def profile():
    form = ProfileForm(obj=current_user)
    if form.validate_on_submit():
        current_user.name = form.name.data
        current_user.email = form.email.data
        
        if form.avatar.data:
            filename = f"avatar_{current_user.id}_{datetime.utcnow().timestamp()}_{form.avatar.data.filename}"
            upload_path = os.path.join('app/static/uploads/avatars', filename)
            os.makedirs(os.path.dirname(upload_path), exist_ok=True)
            form.avatar.data.save(upload_path)
            current_user.avatar = filename
        
        db.session.commit()
        flash('个人信息更新成功！', 'success')
        return redirect(url_for('student.profile'))
    
    return render_template('student/profile.html', form=form)

@student.route('/change-password', methods=['GET', 'POST'])
@login_required
@student_required
def change_password():
    form = PasswordForm()
    if form.validate_on_submit():
        if current_user.check_password(form.old_password.data):
            current_user.set_password(form.new_password.data)
            db.session.commit()
            flash('密码修改成功！', 'success')
            return redirect(url_for('student.profile'))
        else:
            flash('当前密码错误', 'danger')
    
    return render_template('student/change_password.html', form=form)
