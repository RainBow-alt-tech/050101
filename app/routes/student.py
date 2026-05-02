from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from functools import wraps
import os
import logging
from app import db
from app.models import Course, Chapter, Enrollment, StudyRecord, Assignment, AssignmentSubmission, Quiz, QuizAttempt, WrongQuestion, Notification, User
from app.forms import AssignmentSubmitForm, ProfileForm, PasswordForm
from app.utils.security import (
    get_current_time, utc_to_local, allowed_file, 
    save_file_securely, paginate_query,
    IMAGE_EXTENSIONS, DOCUMENT_EXTENSIONS
)

logger = logging.getLogger(__name__)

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
    try:
        enrollments = current_user.enrollments.all()
        courses = [e.course for e in enrollments if e.course and e.course.is_published]
        
        course_progress = {}
        for enrollment in enrollments:
            if enrollment.course:
                course = enrollment.course
                total_chapters = course.chapters.count() if course.chapters else 0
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
        
        try:
            unread_notifications = current_user.notifications.filter_by(is_read=False).count()
        except Exception:
            unread_notifications = 0
        
        today = get_current_time().date()
        week_ago = today - timedelta(days=7)
        
        try:
            recent_study = current_user.study_records.filter(
                StudyRecord.last_studied >= week_ago
            ).all()
            total_study_time = sum(r.study_duration for r in recent_study if r.study_duration)
        except Exception:
            total_study_time = 0
        
        wrong_questions_count = current_user.wrong_questions.filter_by(is_mastered=False).count()
        
        try:
            pending_assignments = db.session.query(Assignment).join(Enrollment).filter(
                Enrollment.student_id == current_user.id,
                Assignment.course_id == Enrollment.course_id,
                Assignment.due_date > get_current_time(),
                ~Assignment.id.in_(
                    db.session.query(AssignmentSubmission.assignment_id).filter(
                        AssignmentSubmission.student_id == current_user.id
                    )
                )
            ).all()
        except Exception as e:
            logger.error(f"Error fetching pending assignments: {e}")
            pending_assignments = []
        
        return render_template('student/dashboard.html',
                             courses=courses,
                             course_progress=course_progress,
                             unread_notifications=unread_notifications,
                             total_study_time=total_study_time,
                             pending_assignments=pending_assignments,
                             wrong_questions_count=wrong_questions_count,
                             now=get_current_time())
    except Exception as e:
        logger.error(f"Student dashboard error: {e}")
        db.session.rollback()
        flash('加载数据时出错，请稍后重试', 'danger')
        return render_template('student/dashboard.html',
                             courses=[],
                             course_progress={},
                             unread_notifications=0,
                             total_study_time=0,
                             pending_assignments=[],
                             wrong_questions_count=0,
                             now=get_current_time())

@student.route('/courses')
@login_required
@student_required
def my_courses():
    try:
        enrollments = current_user.enrollments.all()
        courses = [e.course for e in enrollments if e.course and e.course.is_published]
        
        course_progress = {}
        for enrollment in enrollments:
            if enrollment.course:
                course = enrollment.course
                try:
                    total_chapters = course.chapters.count() if course.chapters else 0
                    if total_chapters > 0:
                        chapter_ids = [c.id for c in course.chapters]
                        if chapter_ids:
                            completed_chapters = StudyRecord.query.filter(
                                StudyRecord.student_id == current_user.id,
                                StudyRecord.chapter_id.in_(chapter_ids),
                                StudyRecord.is_completed == True
                            ).count()
                            progress = (completed_chapters / total_chapters) * 100
                        else:
                            progress = 0
                    else:
                        progress = 0
                    course_progress[course.id] = round(progress, 1)
                except Exception as e:
                    logger.error(f"Error calculating progress for course {course.id}: {e}")
                    course_progress[course.id] = 0
        
        return render_template('student/my_courses.html', courses=courses, course_progress=course_progress)
    except Exception as e:
        logger.error(f"Student my_courses error: {e}")
        db.session.rollback()
        flash('加载课程时出错，请稍后重试', 'danger')
        return render_template('student/my_courses.html', courses=[], course_progress={})

@student.route('/assignments')
@login_required
@student_required
def assignments():
    try:
        page = request.args.get('page', 1, type=int)
        
        enrollments = current_user.enrollments.all()
        course_ids = [e.course_id for e in enrollments if e.course_id]
        
        query = Assignment.query.filter(
            Assignment.course_id.in_(course_ids)
        ).order_by(Assignment.due_date.desc())
        
        pagination = paginate_query(query, page=page)
        assignments = pagination['items']
        
        submission_status = {}
        for assignment in assignments:
            try:
                submission = AssignmentSubmission.query.filter_by(
                    assignment_id=assignment.id,
                    student_id=current_user.id
                ).first()
                submission_status[assignment.id] = submission
            except Exception:
                submission_status[assignment.id] = None
        
        return render_template('student/assignments.html', 
                             assignments=assignments, 
                             submission_status=submission_status,
                             pagination=pagination)
    except Exception as e:
        logger.error(f"Student assignments error: {e}")
        db.session.rollback()
        flash('加载作业时出错，请稍后重试', 'danger')
        return render_template('student/assignments.html', 
                             assignments=[], 
                             submission_status={},
                             pagination={'items': [], 'current_page': 1, 'pages': 0, 'total': 0})

@student.route('/assignment/<int:assignment_id>/submit', methods=['GET', 'POST'])
@login_required
@student_required
def submit_assignment(assignment_id):
    try:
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
                content=form.content.data,
                submitted_at=get_current_time()
            )
            
            if form.file.data:
                max_size = 20 * 1024 * 1024
                
                is_valid, error_msg = validate_file_upload(
                    form.file.data, 
                    max_size=max_size,
                    allowed_types=DOCUMENT_EXTENSIONS
                )
                
                if not is_valid:
                    flash(error_msg, 'danger')
                    return render_template('student/submit_assignment.html', form=form, assignment=assignment)
                
                upload_dir = os.path.join('app', 'static', 'uploads', 'submissions')
                prefix = f"submission_{assignment_id}_{current_user.id}"
                
                safe_filename, error = save_file_securely(
                    form.file.data, 
                    upload_dir, 
                    prefix=prefix,
                    category='document'
                )
                
                if error:
                    logger.error(f"Assignment upload error: {error}")
                    flash('文件上传失败，请稍后重试', 'danger')
                    return render_template('student/submit_assignment.html', form=form, assignment=assignment)
                
                submission.file_url = safe_filename
            
            current_time = get_current_time()
            if assignment.due_date and current_time > assignment.due_date:
                submission.is_late = True
            
            try:
                db.session.add(submission)
                db.session.commit()
                flash('作业提交成功！', 'success')
                return redirect(url_for('student.assignments'))
            except Exception as e:
                logger.error(f"Database error saving assignment: {e}")
                db.session.rollback()
                flash('提交失败，请稍后重试', 'danger')
        
        return render_template('student/submit_assignment.html', form=form, assignment=assignment)
    except Exception as e:
        logger.error(f"Submit assignment error: {e}")
        db.session.rollback()
        flash('操作出错，请稍后重试', 'danger')
        return redirect(url_for('student.assignments'))

@student.route('/quizzes')
@login_required
@student_required
def quizzes():
    try:
        page = request.args.get('page', 1, type=int)
        
        enrollments = current_user.enrollments.all()
        course_ids = [e.course_id for e in enrollments if e.course_id]
        
        query = Quiz.query.filter(
            Quiz.course_id.in_(course_ids),
            Quiz.is_published == True
        ).order_by(Quiz.created_at.desc())
        
        pagination = paginate_query(query, page=page)
        quizzes = pagination['items']
        
        attempt_status = {}
        for quiz in quizzes:
            try:
                attempt = QuizAttempt.query.filter_by(
                    quiz_id=quiz.id,
                    student_id=current_user.id
                ).first()
                attempt_status[quiz.id] = attempt
            except Exception:
                attempt_status[quiz.id] = None
        
        return render_template('student/quizzes.html', 
                             quizzes=quizzes, 
                             attempt_status=attempt_status,
                             pagination=pagination)
    except Exception as e:
        logger.error(f"Student quizzes error: {e}")
        db.session.rollback()
        flash('加载测验时出错，请稍后重试', 'danger')
        return render_template('student/quizzes.html', 
                             quizzes=[], 
                             attempt_status={},
                             pagination={'items': [], 'current_page': 1, 'pages': 0, 'total': 0})

@student.route('/wrong-questions')
@login_required
@student_required
def wrong_questions():
    try:
        page = request.args.get('page', 1, type=int)
        
        query = current_user.wrong_questions.filter_by(
            is_mastered=False
        ).order_by(WrongQuestion.created_at.desc())
        
        pagination = paginate_query(query, page=page)
        wrong_questions_list = pagination['items']
        
        mastered_count = current_user.wrong_questions.filter_by(is_mastered=True).count()
        
        return render_template('student/wrong_questions.html', 
                             wrong_questions=wrong_questions_list,
                             mastered_count=mastered_count,
                             pagination=pagination)
    except Exception as e:
        logger.error(f"Wrong questions error: {e}")
        db.session.rollback()
        flash('加载错题时出错，请稍后重试', 'danger')
        return render_template('student/wrong_questions.html', 
                             wrong_questions=[],
                             mastered_count=0,
                             pagination={'items': [], 'current_page': 1, 'pages': 0, 'total': 0})

@student.route('/wrong-question/<int:wrong_id>/master', methods=['POST'])
@login_required
@student_required
def mark_mastered(wrong_id):
    try:
        wrong_q = WrongQuestion.query.get_or_404(wrong_id)
        if wrong_q.student_id != current_user.id:
            flash('您没有权限操作此题', 'danger')
            return redirect(url_for('student.wrong_questions'))
        
        wrong_q.is_mastered = True
        wrong_q.last_reviewed = get_current_time()
        db.session.commit()
        
        flash('已标记为已掌握', 'success')
        return redirect(url_for('student.wrong_questions'))
    except Exception as e:
        logger.error(f"Mark mastered error: {e}")
        db.session.rollback()
        flash('操作出错，请稍后重试', 'danger')
        return redirect(url_for('student.wrong_questions'))

@student.route('/notifications')
@login_required
@student_required
def notifications():
    try:
        page = request.args.get('page', 1, type=int)
        
        query = current_user.notifications.order_by(Notification.created_at.desc())
        pagination = paginate_query(query, page=page)
        notifications_list = pagination['items']
        
        try:
            unread = current_user.notifications.filter_by(is_read=False).all()
            for n in unread:
                n.is_read = True
                n.read_at = get_current_time()
            db.session.commit()
        except Exception as e:
            logger.error(f"Error marking notifications as read: {e}")
        
        return render_template('student/notifications.html', 
                             notifications=notifications_list,
                             pagination=pagination)
    except Exception as e:
        logger.error(f"Notifications error: {e}")
        db.session.rollback()
        return render_template('student/notifications.html', 
                             notifications=[],
                             pagination={'items': [], 'current_page': 1, 'pages': 0, 'total': 0})

@student.route('/profile', methods=['GET', 'POST'])
@login_required
@student_required
def profile():
    try:
        form = ProfileForm(obj=current_user)
        if form.validate_on_submit():
            current_user.name = form.name.data
            current_user.email = form.email.data
            
            if form.avatar.data:
                max_size = 5 * 1024 * 1024
                
                is_valid, error_msg = validate_file_upload(
                    form.avatar.data, 
                    max_size=max_size,
                    allowed_types=IMAGE_EXTENSIONS
                )
                
                if not is_valid:
                    flash(error_msg, 'danger')
                    return render_template('student/profile.html', form=form)
                
                upload_dir = os.path.join('app', 'static', 'uploads', 'avatars')
                prefix = f"avatar_{current_user.id}"
                
                safe_filename, error = save_file_securely(
                    form.avatar.data, 
                    upload_dir, 
                    prefix=prefix,
                    category='image'
                )
                
                if error:
                    logger.error(f"Avatar upload error: {error}")
                    flash('头像上传失败，请稍后重试', 'danger')
                    return render_template('student/profile.html', form=form)
                
                current_user.avatar = safe_filename
            
            try:
                db.session.commit()
                flash('个人信息更新成功！', 'success')
                return redirect(url_for('student.profile'))
            except Exception as e:
                logger.error(f"Database error saving profile: {e}")
                db.session.rollback()
                flash('保存失败，请稍后重试', 'danger')
        
        return render_template('student/profile.html', form=form)
    except Exception as e:
        logger.error(f"Profile error: {e}")
        db.session.rollback()
        flash('操作出错，请稍后重试', 'danger')
        return render_template('student/profile.html', form=ProfileForm())

@student.route('/change-password', methods=['GET', 'POST'])
@login_required
@student_required
def change_password():
    try:
        form = PasswordForm()
        if form.validate_on_submit():
            if current_user.check_password(form.old_password.data):
                current_user.set_password(form.new_password.data)
                try:
                    db.session.commit()
                    flash('密码修改成功！', 'success')
                    return redirect(url_for('student.profile'))
                except Exception as e:
                    logger.error(f"Database error changing password: {e}")
                    db.session.rollback()
                    flash('密码修改失败，请稍后重试', 'danger')
            else:
                flash('当前密码错误', 'danger')
        
        return render_template('student/change_password.html', form=form)
    except Exception as e:
        logger.error(f"Change password error: {e}")
        db.session.rollback()
        flash('操作出错，请稍后重试', 'danger')
        return render_template('student/change_password.html', form=PasswordForm())
