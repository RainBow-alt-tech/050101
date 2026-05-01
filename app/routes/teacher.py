from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from functools import wraps
from datetime import datetime
import os
from app import db
from app.models import Course, Chapter, Assignment, AssignmentSubmission, Quiz, Question, Enrollment, User
from app.forms import CourseForm, ChapterForm, AssignmentForm, QuizForm, QuestionForm, GradeForm, ProfileForm, PasswordForm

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
    courses = current_user.courses_taught.filter_by(is_published=True).all()
    draft_courses = current_user.courses_taught.filter_by(is_published=False).all()
    
    total_students = db.session.query(Enrollment).join(Course).filter(Course.teacher_id == current_user.id).count()
    pending_submissions = db.session.query(AssignmentSubmission).filter(
        AssignmentSubmission.score == None,
        AssignmentSubmission.assignment_id.in_(
            db.session.query(Assignment.id).join(Course).filter(Course.teacher_id == current_user.id)
        )
    ).count()
    
    return render_template('teacher/dashboard.html', 
                         courses=courses,
                         draft_courses=draft_courses,
                         total_students=total_students,
                         pending_submissions=pending_submissions)

@teacher.route('/courses')
@login_required
@teacher_required
def courses():
    courses = current_user.courses_taught.order_by(Course.created_at.desc()).all()
    return render_template('teacher/courses.html', courses=courses)

@teacher.route('/course/create', methods=['GET', 'POST'])
@login_required
@teacher_required
def create_course():
    form = CourseForm()
    if form.validate_on_submit():
        course = Course(
            title=form.title.data,
            description=form.description.data,
            category=form.category.data,
            difficulty=form.difficulty.data,
            teacher_id=current_user.id
        )
        
        if form.thumbnail.data:
            filename = f"course_{datetime.utcnow().timestamp()}_{form.thumbnail.data.filename}"
            upload_path = os.path.join('app/static/uploads/courses', filename)
            os.makedirs(os.path.dirname(upload_path), exist_ok=True)
            form.thumbnail.data.save(upload_path)
            course.thumbnail = filename
        
        db.session.add(course)
        db.session.commit()
        
        flash('课程创建成功！', 'success')
        return redirect(url_for('teacher.edit_course', course_id=course.id))
    
    return render_template('teacher/course_form.html', form=form, title='创建课程')

@teacher.route('/course/<int:course_id>/edit', methods=['GET', 'POST'])
@login_required
@teacher_required
def edit_course(course_id):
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
        
        if form.thumbnail.data:
            filename = f"course_{datetime.utcnow().timestamp()}_{form.thumbnail.data.filename}"
            upload_path = os.path.join('app/static/uploads/courses', filename)
            os.makedirs(os.path.dirname(upload_path), exist_ok=True)
            form.thumbnail.data.save(upload_path)
            course.thumbnail = filename
        
        db.session.commit()
        flash('课程更新成功！', 'success')
        return redirect(url_for('teacher.edit_course', course_id=course.id))
    
    chapters = course.chapters.order_by('order').all()
    return render_template('teacher/course_form.html', form=form, title='编辑课程', course=course, chapters=chapters)

@teacher.route('/course/<int:course_id>/publish', methods=['POST'])
@login_required
@teacher_required
def publish_course(course_id):
    course = Course.query.get_or_404(course_id)
    if course.teacher_id != current_user.id:
        flash('您没有权限发布此课程', 'danger')
        return redirect(url_for('teacher.courses'))
    
    course.is_published = not course.is_published
    db.session.commit()
    
    if course.is_published:
        flash('课程已发布！', 'success')
    else:
        flash('课程已取消发布', 'info')
    
    return redirect(url_for('teacher.edit_course', course_id=course.id))

@teacher.route('/course/<int:course_id>/chapter/create', methods=['GET', 'POST'])
@login_required
@teacher_required
def create_chapter(course_id):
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
            video_url=form.video_url.data
        )
        
        if form.document.data:
            filename = f"doc_{datetime.utcnow().timestamp()}_{form.document.data.filename}"
            upload_path = os.path.join('app/static/uploads/documents', filename)
            os.makedirs(os.path.dirname(upload_path), exist_ok=True)
            form.document.data.save(upload_path)
            chapter.document_url = filename
        
        db.session.add(chapter)
        db.session.commit()
        
        flash('章节创建成功！', 'success')
        return redirect(url_for('teacher.edit_course', course_id=course_id))
    
    return render_template('teacher/chapter_form.html', form=form, course=course, title='添加章节')

@teacher.route('/chapter/<int:chapter_id>/edit', methods=['GET', 'POST'])
@login_required
@teacher_required
def edit_chapter(chapter_id):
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
            filename = f"doc_{datetime.utcnow().timestamp()}_{form.document.data.filename}"
            upload_path = os.path.join('app/static/uploads/documents', filename)
            os.makedirs(os.path.dirname(upload_path), exist_ok=True)
            form.document.data.save(upload_path)
            chapter.document_url = filename
        
        db.session.commit()
        flash('章节更新成功！', 'success')
        return redirect(url_for('teacher.edit_course', course_id=course.id))
    
    return render_template('teacher/chapter_form.html', form=form, course=course, title='编辑章节', chapter=chapter)

@teacher.route('/assignments')
@login_required
@teacher_required
def assignments():
    teacher_courses = current_user.courses_taught.all()
    course_ids = [c.id for c in teacher_courses]
    assignments = Assignment.query.filter(Assignment.course_id.in_(course_ids)).order_by(Assignment.created_at.desc()).all()
    
    return render_template('teacher/assignments.html', assignments=assignments)

@teacher.route('/assignment/<int:course_id>/create', methods=['GET', 'POST'])
@login_required
@teacher_required
def create_assignment(course_id):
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
            max_score=form.max_score.data
        )
        
        if form.file.data:
            filename = f"assign_{datetime.utcnow().timestamp()}_{form.file.data.filename}"
            upload_path = os.path.join('app/static/uploads/assignments', filename)
            os.makedirs(os.path.dirname(upload_path), exist_ok=True)
            form.file.data.save(upload_path)
            assignment.file_url = filename
        
        db.session.add(assignment)
        db.session.commit()
        
        flash('作业发布成功！', 'success')
        return redirect(url_for('teacher.assignments'))
    
    return render_template('teacher/assignment_form.html', form=form, course=course, title='发布作业')

@teacher.route('/assignment/<int:assignment_id>/submissions')
@login_required
@teacher_required
def assignment_submissions(assignment_id):
    assignment = Assignment.query.get_or_404(assignment_id)
    if assignment.course.teacher_id != current_user.id:
        flash('您没有权限查看此作业', 'danger')
        return redirect(url_for('teacher.assignments'))
    
    submissions = assignment.submissions.order_by(AssignmentSubmission.submitted_at.desc()).all()
    return render_template('teacher/assignment_submissions.html', assignment=assignment, submissions=submissions)

@teacher.route('/submission/<int:submission_id>/grade', methods=['GET', 'POST'])
@login_required
@teacher_required
def grade_submission(submission_id):
    submission = AssignmentSubmission.query.get_or_404(submission_id)
    if submission.assignment.course.teacher_id != current_user.id:
        flash('您没有权限批改此作业', 'danger')
        return redirect(url_for('teacher.assignments'))
    
    form = GradeForm()
    if form.validate_on_submit():
        submission.score = form.score.data
        submission.feedback = form.feedback.data
        submission.graded_at = datetime.utcnow()
        db.session.commit()
        
        flash('作业批改完成！', 'success')
        return redirect(url_for('teacher.assignment_submissions', assignment_id=submission.assignment_id))
    
    return render_template('teacher/grade_form.html', form=form, submission=submission)

@teacher.route('/quizzes')
@login_required
@teacher_required
def quizzes():
    teacher_courses = current_user.courses_taught.all()
    course_ids = [c.id for c in teacher_courses]
    quizzes = Quiz.query.filter(Quiz.course_id.in_(course_ids)).order_by(Quiz.created_at.desc()).all()
    
    return render_template('teacher/quizzes.html', quizzes=quizzes)

@teacher.route('/quiz/<int:course_id>/create', methods=['GET', 'POST'])
@login_required
@teacher_required
def create_quiz(course_id):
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
            max_score=form.max_score.data
        )
        
        db.session.add(quiz)
        db.session.commit()
        
        flash('测验创建成功！现在添加题目', 'success')
        return redirect(url_for('teacher.edit_quiz', quiz_id=quiz.id))
    
    return render_template('teacher/quiz_form.html', form=form, course=course, title='创建测验')

@teacher.route('/quiz/<int:quiz_id>/edit', methods=['GET', 'POST'])
@login_required
@teacher_required
def edit_quiz(quiz_id):
    quiz = Quiz.query.get_or_404(quiz_id)
    if quiz.course.teacher_id != current_user.id:
        flash('您没有权限编辑此测验', 'danger')
        return redirect(url_for('teacher.quizzes'))
    
    questions = quiz.questions.order_by('order').all()
    return render_template('teacher/quiz_edit.html', quiz=quiz, questions=questions)

@teacher.route('/quiz/<int:quiz_id>/publish', methods=['POST'])
@login_required
@teacher_required
def publish_quiz(quiz_id):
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

@teacher.route('/quiz/<int:quiz_id>/question/create', methods=['GET', 'POST'])
@login_required
@teacher_required
def create_question(quiz_id):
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
        
        db.session.add(question)
        db.session.commit()
        
        flash('题目添加成功！', 'success')
        return redirect(url_for('teacher.edit_quiz', quiz_id=quiz_id))
    
    return render_template('teacher/question_form.html', form=form, quiz=quiz, title='添加题目')

@teacher.route('/profile', methods=['GET', 'POST'])
@login_required
@teacher_required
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
        return redirect(url_for('teacher.profile'))
    
    return render_template('teacher/profile.html', form=form)

@teacher.route('/change-password', methods=['GET', 'POST'])
@login_required
@teacher_required
def change_password():
    form = PasswordForm()
    if form.validate_on_submit():
        if current_user.check_password(form.old_password.data):
            current_user.set_password(form.new_password.data)
            db.session.commit()
            flash('密码修改成功！', 'success')
            return redirect(url_for('teacher.profile'))
        else:
            flash('当前密码错误', 'danger')
    
    return render_template('teacher/change_password.html', form=form)
