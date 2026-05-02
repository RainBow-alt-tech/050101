from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from functools import wraps
import os
import logging
from app import db
from app.models import Course, Chapter, Assignment, AssignmentSubmission, Quiz, Question, Enrollment, User
from app.forms import CourseForm, ChapterForm, AssignmentForm, QuizForm, QuestionForm, GradeForm, ProfileForm, PasswordForm
from app.utils.security import (
    get_current_time, utc_to_local, allowed_file, 
    save_file_securely, validate_file_upload, paginate_query,
    IMAGE_EXTENSIONS, DOCUMENT_EXTENSIONS
)

logger = logging.getLogger(__name__)

teacher = Blueprint('teacher', __name__)

def teacher_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_teacher():
            flash('您没有权限访问此页面', 'danger')
            return redirect(url_for('main.index'))
        return f(*args, **kwargs)
    return decorated_function

@teacher.route('/dashboard')
@login_required
@teacher_required
def dashboard():
    try:
        courses = current_user.courses_taught.filter_by(is_published=True).all()
        draft_courses = current_user.courses_taught.filter_by(is_published=False).all()
        
        try:
            total_students = db.session.query(Enrollment).join(Course).filter(
                Course.teacher_id == current_user.id
            ).count()
        except Exception:
            total_students = 0
        
        try:
            pending_submissions = db.session.query(AssignmentSubmission).filter(
                AssignmentSubmission.score == None,
                AssignmentSubmission.assignment_id.in_(
                    db.session.query(Assignment.id).join(Course).filter(Course.teacher_id == current_user.id)
                )
            ).count()
        except Exception:
            pending_submissions = 0
        
        return render_template('teacher/dashboard.html', 
                             courses=courses,
                             draft_courses=draft_courses,
                             total_students=total_students,
                             pending_submissions=pending_submissions)
    except Exception as e:
        logger.error(f"Teacher dashboard error: {e}")
        db.session.rollback()
        return render_template('teacher/dashboard.html', 
                             courses=[],
                             draft_courses=[],
                             total_students=0,
                             pending_submissions=0)

@teacher.route('/courses')
@login_required
@teacher_required
def courses():
    try:
        page = request.args.get('page', 1, type=int)
        
        query = current_user.courses_taught.order_by(Course.created_at.desc())
        pagination = paginate_query(query, page=page)
        
        return render_template('teacher/courses.html', 
                             courses=pagination['items'],
                             pagination=pagination)
    except Exception as e:
        logger.error(f"Teacher courses error: {e}")
        db.session.rollback()
        return render_template('teacher/courses.html', 
                             courses=[],
                             pagination={'items': [], 'current_page': 1, 'pages': 0, 'total': 0})

@teacher.route('/course/create', methods=['GET', 'POST'])
@login_required
@teacher_required
def create_course():
    try:
        form = CourseForm()
        if form.validate_on_submit():
            course = Course(
                title=form.title.data,
                description=form.description.data,
                category=form.category.data,
                difficulty=form.difficulty.data,
                teacher_id=current_user.id,
                created_at=get_current_time()
            )
            
            if form.thumbnail.data:
                max_size = 5 * 1024 * 1024
                
                is_valid, error_msg = validate_file_upload(
                    form.thumbnail.data, 
                    max_size=max_size,
                    allowed_types=IMAGE_EXTENSIONS
                )
                
                if not is_valid:
                    flash(error_msg, 'danger')
                    return render_template('teacher/course_form.html', form=form, title='创建课程')
                
                upload_dir = os.path.join('app', 'static', 'uploads', 'courses')
                prefix = "course"
                
                safe_filename, error = save_file_securely(
                    form.thumbnail.data, 
                    upload_dir, 
                    prefix=prefix,
                    category='image'
                )
                
                if error:
                    logger.error(f"Course thumbnail upload error: {error}")
                    flash('封面上传失败，请稍后重试', 'danger')
                    return render_template('teacher/course_form.html', form=form, title='创建课程')
                
                course.thumbnail = safe_filename
            
            try:
                db.session.add(course)
                db.session.commit()
                flash('课程创建成功！', 'success')
                return redirect(url_for('teacher.edit_course', course_id=course.id))
            except Exception as e:
                logger.error(f"Database error creating course: {e}")
                db.session.rollback()
                flash('创建失败，请稍后重试', 'danger')
        
        return render_template('teacher/course_form.html', form=form, title='创建课程')
    except Exception as e:
        logger.error(f"Create course error: {e}")
        db.session.rollback()
        flash('操作出错，请稍后重试', 'danger')
        return render_template('teacher/course_form.html', form=CourseForm(), title='创建课程')

@teacher.route('/course/<int:course_id>/edit', methods=['GET', 'POST'])
@login_required
@teacher_required
def edit_course(course_id):
    try:
        course = Course.query.get_or_404(course_id)
        if course.teacher_id != current_user.id:
            flash('您没有权限编辑此课程', 'danger')
            return redirect(url_for('teacher.courses'))
        
        form = CourseForm(obj=course)
        if form.validate_on_submit():
            course.title = form.title.data
            course.description = form.description.data
            course.category = form.category.data
            course.difficulty = form.difficulty.data
            course.updated_at = get_current_time()
            
            if form.thumbnail.data:
                max_size = 5 * 1024 * 1024
                
                is_valid, error_msg = validate_file_upload(
                    form.thumbnail.data, 
                    max_size=max_size,
                    allowed_types=IMAGE_EXTENSIONS
                )
                
                if not is_valid:
                    flash(error_msg, 'danger')
                    chapters = course.chapters.order_by('order').all()
                    return render_template('teacher/course_form.html', form=form, title='编辑课程', course=course, chapters=chapters)
                
                upload_dir = os.path.join('app', 'static', 'uploads', 'courses')
                prefix = f"course_{course_id}"
                
                safe_filename, error = save_file_securely(
                    form.thumbnail.data, 
                    upload_dir, 
                    prefix=prefix,
                    category='image'
                )
                
                if error:
                    logger.error(f"Course thumbnail update error: {error}")
                    flash('封面上传失败，请稍后重试', 'danger')
                    chapters = course.chapters.order_by('order').all()
                    return render_template('teacher/course_form.html', form=form, title='编辑课程', course=course, chapters=chapters)
                
                course.thumbnail = safe_filename
            
            try:
                db.session.commit()
                flash('课程更新成功！', 'success')
                return redirect(url_for('teacher.edit_course', course_id=course.id))
            except Exception as e:
                logger.error(f"Database error updating course: {e}")
                db.session.rollback()
                flash('更新失败，请稍后重试', 'danger')
        
        chapters = course.chapters.order_by('order').all()
        return render_template('teacher/course_form.html', form=form, title='编辑课程', course=course, chapters=chapters)
    except Exception as e:
        logger.error(f"Edit course error: {e}")
        db.session.rollback()
        flash('操作出错，请稍后重试', 'danger')
        return redirect(url_for('teacher.courses'))

@teacher.route('/course/<int:course_id>/publish', methods=['POST'])
@login_required
@teacher_required
def publish_course(course_id):
    try:
        course = Course.query.get_or_404(course_id)
        if course.teacher_id != current_user.id:
            flash('您没有权限发布此课程', 'danger')
            return redirect(url_for('teacher.courses'))
        
        course.is_published = not course.is_published
        course.updated_at = get_current_time()
        db.session.commit()
        
        if course.is_published:
            flash('课程已发布！', 'success')
        else:
            flash('课程已取消发布', 'info')
        
        return redirect(url_for('teacher.edit_course', course_id=course.id))
    except Exception as e:
        logger.error(f"Publish course error: {e}")
        db.session.rollback()
        flash('操作出错，请稍后重试', 'danger')
        return redirect(url_for('teacher.courses'))

@teacher.route('/course/<int:course_id>/chapter/create', methods=['GET', 'POST'])
@login_required
@teacher_required
def create_chapter(course_id):
    try:
        course = Course.query.get_or_404(course_id)
        if course.teacher_id != current_user.id:
            flash('您没有权限编辑此课程', 'danger')
            return redirect(url_for('teacher.courses'))
        
        form = ChapterForm()
        if form.validate_on_submit():
            chapter = Chapter(
                title=form.title.data,
                description=form.description.data,
                course_id=course_id,
                order=form.order.data or 0,
                content=form.content.data,
                video_url=form.video_url.data,
                created_at=get_current_time()
            )
            
            if form.document.data:
                max_size = 20 * 1024 * 1024
                
                is_valid, error_msg = validate_file_upload(
                    form.document.data, 
                    max_size=max_size,
                    allowed_types=DOCUMENT_EXTENSIONS
                )
                
                if not is_valid:
                    flash(error_msg, 'danger')
                    return render_template('teacher/chapter_form.html', form=form, course=course, title='添加章节')
                
                upload_dir = os.path.join('app', 'static', 'uploads', 'documents')
                prefix = f"doc_{course_id}"
                
                safe_filename, error = save_file_securely(
                    form.document.data, 
                    upload_dir, 
                    prefix=prefix,
                    category='document'
                )
                
                if error:
                    logger.error(f"Document upload error: {error}")
                    flash('文档上传失败，请稍后重试', 'danger')
                    return render_template('teacher/chapter_form.html', form=form, course=course, title='添加章节')
                
                chapter.document_url = safe_filename
            
            try:
                db.session.add(chapter)
                db.session.commit()
                flash('章节创建成功！', 'success')
                return redirect(url_for('teacher.edit_course', course_id=course_id))
            except Exception as e:
                logger.error(f"Database error creating chapter: {e}")
                db.session.rollback()
                flash('创建失败，请稍后重试', 'danger')
        
        return render_template('teacher/chapter_form.html', form=form, course=course, title='添加章节')
    except Exception as e:
        logger.error(f"Create chapter error: {e}")
        db.session.rollback()
        flash('操作出错，请稍后重试', 'danger')
        return redirect(url_for('teacher.edit_course', course_id=course_id))

@teacher.route('/chapter/<int:chapter_id>/edit', methods=['GET', 'POST'])
@login_required
@teacher_required
def edit_chapter(chapter_id):
    try:
        chapter = Chapter.query.get_or_404(chapter_id)
        course = chapter.course
        
        if course.teacher_id != current_user.id:
            flash('您没有权限编辑此章节', 'danger')
            return redirect(url_for('teacher.courses'))
        
        form = ChapterForm(obj=chapter)
        if form.validate_on_submit():
            chapter.title = form.title.data
            chapter.description = form.description.data
            chapter.order = form.order.data or 0
            chapter.content = form.content.data
            chapter.video_url = form.video_url.data
            
            if form.document.data:
                max_size = 20 * 1024 * 1024
                
                is_valid, error_msg = validate_file_upload(
                    form.document.data, 
                    max_size=max_size,
                    allowed_types=DOCUMENT_EXTENSIONS
                )
                
                if not is_valid:
                    flash(error_msg, 'danger')
                    return render_template('teacher/chapter_form.html', form=form, course=course, title='编辑章节', chapter=chapter)
                
                upload_dir = os.path.join('app', 'static', 'uploads', 'documents')
                prefix = f"doc_{chapter_id}"
                
                safe_filename, error = save_file_securely(
                    form.document.data, 
                    upload_dir, 
                    prefix=prefix,
                    category='document'
                )
                
                if error:
                    logger.error(f"Document update error: {error}")
                    flash('文档上传失败，请稍后重试', 'danger')
                    return render_template('teacher/chapter_form.html', form=form, course=course, title='编辑章节', chapter=chapter)
                
                chapter.document_url = safe_filename
            
            try:
                db.session.commit()
                flash('章节更新成功！', 'success')
                return redirect(url_for('teacher.edit_course', course_id=course.id))
            except Exception as e:
                logger.error(f"Database error updating chapter: {e}")
                db.session.rollback()
                flash('更新失败，请稍后重试', 'danger')
        
        return render_template('teacher/chapter_form.html', form=form, course=course, title='编辑章节', chapter=chapter)
    except Exception as e:
        logger.error(f"Edit chapter error: {e}")
        db.session.rollback()
        flash('操作出错，请稍后重试', 'danger')
        return redirect(url_for('teacher.courses'))

@teacher.route('/assignments')
@login_required
@teacher_required
def assignments():
    try:
        page = request.args.get('page', 1, type=int)
        
        teacher_courses = current_user.courses_taught.all()
        course_ids = [c.id for c in teacher_courses]
        
        query = Assignment.query.filter(
            Assignment.course_id.in_(course_ids)
        ).order_by(Assignment.created_at.desc())
        
        pagination = paginate_query(query, page=page)
        
        return render_template('teacher/assignments.html', 
                             assignments=pagination['items'],
                             pagination=pagination)
    except Exception as e:
        logger.error(f"Teacher assignments error: {e}")
        db.session.rollback()
        return render_template('teacher/assignments.html', 
                             assignments=[],
                             pagination={'items': [], 'current_page': 1, 'pages': 0, 'total': 0})

@teacher.route('/assignment/<int:course_id>/create', methods=['GET', 'POST'])
@login_required
@teacher_required
def create_assignment(course_id):
    try:
        course = Course.query.get_or_404(course_id)
        if course.teacher_id != current_user.id:
            flash('您没有权限为此课程创建作业', 'danger')
            return redirect(url_for('teacher.courses'))
        
        form = AssignmentForm()
        form.chapter_id.choices = [(c.id, c.title) for c in course.chapters.order_by('order').all()]
        
        if form.validate_on_submit():
            assignment = Assignment(
                title=form.title.data,
                description=form.description.data,
                course_id=course_id,
                chapter_id=form.chapter_id.data,
                due_date=form.due_date.data,
                max_score=form.max_score.data,
                created_at=get_current_time()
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
                    return render_template('teacher/assignment_form.html', form=form, course=course, title='发布作业')
                
                upload_dir = os.path.join('app', 'static', 'uploads', 'assignments')
                prefix = f"assign_{course_id}"
                
                safe_filename, error = save_file_securely(
                    form.file.data, 
                    upload_dir, 
                    prefix=prefix,
                    category='document'
                )
                
                if error:
                    logger.error(f"Assignment file upload error: {error}")
                    flash('文件上传失败，请稍后重试', 'danger')
                    return render_template('teacher/assignment_form.html', form=form, course=course, title='发布作业')
                
                assignment.file_url = safe_filename
            
            try:
                db.session.add(assignment)
                db.session.commit()
                flash('作业发布成功！', 'success')
                return redirect(url_for('teacher.assignments'))
            except Exception as e:
                logger.error(f"Database error creating assignment: {e}")
                db.session.rollback()
                flash('发布失败，请稍后重试', 'danger')
        
        return render_template('teacher/assignment_form.html', form=form, course=course, title='发布作业')
    except Exception as e:
        logger.error(f"Create assignment error: {e}")
        db.session.rollback()
        flash('操作出错，请稍后重试', 'danger')
        return redirect(url_for('teacher.assignments'))

@teacher.route('/assignment/<int:assignment_id>/submissions')
@login_required
@teacher_required
def assignment_submissions(assignment_id):
    try:
        page = request.args.get('page', 1, type=int)
        
        assignment = Assignment.query.get_or_404(assignment_id)
        if assignment.course.teacher_id != current_user.id:
            flash('您没有权限查看此作业', 'danger')
            return redirect(url_for('teacher.assignments'))
        
        query = assignment.submissions.order_by(AssignmentSubmission.submitted_at.desc())
        pagination = paginate_query(query, page=page)
        
        return render_template('teacher/assignment_submissions.html', 
                             assignment=assignment, 
                             submissions=pagination['items'],
                             pagination=pagination)
    except Exception as e:
        logger.error(f"Assignment submissions error: {e}")
        db.session.rollback()
        flash('操作出错，请稍后重试', 'danger')
        return redirect(url_for('teacher.assignments'))

@teacher.route('/submission/<int:submission_id>/grade', methods=['GET', 'POST'])
@login_required
@teacher_required
def grade_submission(submission_id):
    try:
        submission = AssignmentSubmission.query.get_or_404(submission_id)
        if submission.assignment.course.teacher_id != current_user.id:
            flash('您没有权限批改此作业', 'danger')
            return redirect(url_for('teacher.assignments'))
        
        form = GradeForm()
        if form.validate_on_submit():
            submission.score = form.score.data
            submission.feedback = form.feedback.data
            submission.graded_at = get_current_time()
            
            try:
                db.session.commit()
                flash('作业批改完成！', 'success')
                return redirect(url_for('teacher.assignment_submissions', assignment_id=submission.assignment_id))
            except Exception as e:
                logger.error(f"Database error grading submission: {e}")
                db.session.rollback()
                flash('批改失败，请稍后重试', 'danger')
        
        return render_template('teacher/grade_form.html', form=form, submission=submission)
    except Exception as e:
        logger.error(f"Grade submission error: {e}")
        db.session.rollback()
        flash('操作出错，请稍后重试', 'danger')
        return redirect(url_for('teacher.assignments'))

@teacher.route('/quizzes')
@login_required
@teacher_required
def quizzes():
    try:
        page = request.args.get('page', 1, type=int)
        
        teacher_courses = current_user.courses_taught.all()
        course_ids = [c.id for c in teacher_courses]
        
        query = Quiz.query.filter(
            Quiz.course_id.in_(course_ids)
        ).order_by(Quiz.created_at.desc())
        
        pagination = paginate_query(query, page=page)
        
        return render_template('teacher/quizzes.html', 
                             quizzes=pagination['items'],
                             pagination=pagination)
    except Exception as e:
        logger.error(f"Teacher quizzes error: {e}")
        db.session.rollback()
        return render_template('teacher/quizzes.html', 
                             quizzes=[],
                             pagination={'items': [], 'current_page': 1, 'pages': 0, 'total': 0})

@teacher.route('/quiz/<int:course_id>/create', methods=['GET', 'POST'])
@login_required
@teacher_required
def create_quiz(course_id):
    try:
        course = Course.query.get_or_404(course_id)
        if course.teacher_id != current_user.id:
            flash('您没有权限为此课程创建测验', 'danger')
            return redirect(url_for('teacher.courses'))
        
        form = QuizForm()
        form.chapter_id.choices = [(c.id, c.title) for c in course.chapters.order_by('order').all()]
        
        if form.validate_on_submit():
            quiz = Quiz(
                title=form.title.data,
                description=form.description.data,
                course_id=course_id,
                chapter_id=form.chapter_id.data,
                time_limit=form.time_limit.data,
                max_score=form.max_score.data,
                created_at=get_current_time()
            )
            
            try:
                db.session.add(quiz)
                db.session.commit()
                flash('测验创建成功！现在添加题目', 'success')
                return redirect(url_for('teacher.edit_quiz', quiz_id=quiz.id))
            except Exception as e:
                logger.error(f"Database error creating quiz: {e}")
                db.session.rollback()
                flash('创建失败，请稍后重试', 'danger')
        
        return render_template('teacher/quiz_form.html', form=form, course=course, title='创建测验')
    except Exception as e:
        logger.error(f"Create quiz error: {e}")
        db.session.rollback()
        flash('操作出错，请稍后重试', 'danger')
        return redirect(url_for('teacher.quizzes'))

@teacher.route('/quiz/<int:quiz_id>/edit', methods=['GET', 'POST'])
@login_required
@teacher_required
def edit_quiz(quiz_id):
    try:
        quiz = Quiz.query.get_or_404(quiz_id)
        if quiz.course.teacher_id != current_user.id:
            flash('您没有权限编辑此测验', 'danger')
            return redirect(url_for('teacher.quizzes'))
        
        questions = quiz.questions.order_by('order').all()
        return render_template('teacher/quiz_edit.html', quiz=quiz, questions=questions)
    except Exception as e:
        logger.error(f"Edit quiz error: {e}")
        db.session.rollback()
        flash('操作出错，请稍后重试', 'danger')
        return redirect(url_for('teacher.quizzes'))

@teacher.route('/quiz/<int:quiz_id>/publish', methods=['POST'])
@login_required
@teacher_required
def publish_quiz(quiz_id):
    try:
        quiz = Quiz.query.get_or_404(quiz_id)
        if quiz.course.teacher_id != current_user.id:
            flash('您没有权限发布此测验', 'danger')
            return redirect(url_for('teacher.quizzes'))
        
        quiz.is_published = not quiz.is_published
        db.session.commit()
        
        if quiz.is_published:
            flash('测验已发布！', 'success')
        else:
            flash('测验已取消发布', 'info')
        
        return redirect(url_for('teacher.edit_quiz', quiz_id=quiz.id))
    except Exception as e:
        logger.error(f"Publish quiz error: {e}")
        db.session.rollback()
        flash('操作出错，请稍后重试', 'danger')
        return redirect(url_for('teacher.quizzes'))

@teacher.route('/quiz/<int:quiz_id>/question/create', methods=['GET', 'POST'])
@login_required
@teacher_required
def create_question(quiz_id):
    try:
        quiz = Quiz.query.get_or_404(quiz_id)
        if quiz.course.teacher_id != current_user.id:
            flash('您没有权限为此测验添加题目', 'danger')
            return redirect(url_for('teacher.quizzes'))
        
        form = QuestionForm()
        if form.validate_on_submit():
            question = Question(
                quiz_id=quiz_id,
                question_type=form.question_type.data,
                content=form.content.data,
                options=form.options.data,
                correct_answer=form.correct_answer.data,
                explanation=form.explanation.data,
                points=form.points.data,
                knowledge_point=form.knowledge_point.data
            )
            
            try:
                db.session.add(question)
                db.session.commit()
                flash('题目添加成功！', 'success')
                return redirect(url_for('teacher.edit_quiz', quiz_id=quiz_id))
            except Exception as e:
                logger.error(f"Database error creating question: {e}")
                db.session.rollback()
                flash('添加失败，请稍后重试', 'danger')
        
        return render_template('teacher/question_form.html', form=form, quiz=quiz, title='添加题目')
    except Exception as e:
        logger.error(f"Create question error: {e}")
        db.session.rollback()
        flash('操作出错，请稍后重试', 'danger')
        return redirect(url_for('teacher.edit_quiz', quiz_id=quiz_id))

@teacher.route('/profile', methods=['GET', 'POST'])
@login_required
@teacher_required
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
                    return render_template('teacher/profile.html', form=form)
                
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
                    return render_template('teacher/profile.html', form=form)
                
                current_user.avatar = safe_filename
            
            try:
                db.session.commit()
                flash('个人信息更新成功！', 'success')
                return redirect(url_for('teacher.profile'))
            except Exception as e:
                logger.error(f"Database error saving profile: {e}")
                db.session.rollback()
                flash('保存失败，请稍后重试', 'danger')
        
        return render_template('teacher/profile.html', form=form)
    except Exception as e:
        logger.error(f"Profile error: {e}")
        db.session.rollback()
        flash('操作出错，请稍后重试', 'danger')
        return render_template('teacher/profile.html', form=ProfileForm())

@teacher.route('/change-password', methods=['GET', 'POST'])
@login_required
@teacher_required
def change_password():
    try:
        form = PasswordForm()
        if form.validate_on_submit():
            if current_user.check_password(form.old_password.data):
                current_user.set_password(form.new_password.data)
                try:
                    db.session.commit()
                    flash('密码修改成功！', 'success')
                    return redirect(url_for('teacher.profile'))
                except Exception as e:
                    logger.error(f"Database error changing password: {e}")
                    db.session.rollback()
                    flash('密码修改失败，请稍后重试', 'danger')
            else:
                flash('当前密码错误', 'danger')
        
        return render_template('teacher/change_password.html', form=form)
    except Exception as e:
        logger.error(f"Change password error: {e}")
        db.session.rollback()
        flash('操作出错，请稍后重试', 'danger')
        return render_template('teacher/change_password.html', form=PasswordForm())
