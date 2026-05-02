from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify, session
from flask_login import login_required, current_user
from datetime import datetime, timedelta
import logging
from app import db
from app.models import Quiz, Question, QuizAttempt, QuizAnswer, WrongQuestion, Enrollment
from app.utils.security import get_current_time

logger = logging.getLogger(__name__)

quiz = Blueprint('quiz', __name__)

@quiz.route('/<int:quiz_id>/start', methods=['POST'])
@login_required
def start_quiz(quiz_id):
    try:
        if not current_user.is_student():
            flash('只有学生可以参加测验', 'danger')
            return redirect(url_for('main.index'))
        
        quiz = Quiz.query.get_or_404(quiz_id)
        if not quiz.is_published:
            flash('此测验尚未开放', 'danger')
            return redirect(url_for('student.quizzes'))
        
        enrollment = Enrollment.query.filter_by(
            student_id=current_user.id,
            course_id=quiz.course_id
        ).first()
        
        if not enrollment:
            flash('请先选择此课程', 'danger')
            return redirect(url_for('main.course_detail', course_id=quiz.course_id))
        
        existing_attempt = QuizAttempt.query.filter_by(
            quiz_id=quiz_id,
            student_id=current_user.id
        ).first()
        
        if existing_attempt:
            flash('您已经参加过此测验', 'info')
            return redirect(url_for('quiz.view_result', attempt_id=existing_attempt.id))
        
        attempt = QuizAttempt(
            quiz_id=quiz_id,
            student_id=current_user.id,
            started_at=get_current_time()
        )
        db.session.add(attempt)
        db.session.commit()
        
        session[f'quiz_{quiz_id}_start'] = get_current_time().isoformat()
        
        return redirect(url_for('quiz.take_quiz', quiz_id=quiz_id))
    except Exception as e:
        logger.error(f"Start quiz error: {e}")
        db.session.rollback()
        flash('开始测验失败，请稍后重试', 'danger')
        return redirect(url_for('student.quizzes'))

@quiz.route('/<int:quiz_id>/take', methods=['GET', 'POST'])
@login_required
def take_quiz(quiz_id):
    try:
        if not current_user.is_student():
            flash('只有学生可以参加测验', 'danger')
            return redirect(url_for('main.index'))
        
        quiz = Quiz.query.get_or_404(quiz_id)
        
        attempt = QuizAttempt.query.filter_by(
            quiz_id=quiz_id,
            student_id=current_user.id,
            submitted_at=None
        ).first()
        
        if not attempt:
            flash('请先开始测验', 'danger')
            return redirect(url_for('student.quizzes'))
        
        questions = quiz.questions.order_by('order').all()
        
        if request.method == 'POST':
            try:
                score = 0
                total_points = 0
                
                for question in questions:
                    total_points += question.points
                    student_answer = request.form.get(f'question_{question.id}', '')
                    
                    is_correct = False
                    points_earned = 0
                    
                    if question.question_type in ['choice', 'true_false']:
                        if student_answer == question.correct_answer:
                            is_correct = True
                            points_earned = question.points
                            score += question.points
                    elif question.question_type == 'fill_blank':
                        if student_answer.strip().lower() == question.correct_answer.strip().lower():
                            is_correct = True
                            points_earned = question.points
                            score += question.points
                    
                    answer = QuizAnswer(
                        attempt_id=attempt.id,
                        question_id=question.id,
                        student_answer=student_answer,
                        is_correct=is_correct,
                        points_earned=points_earned,
                        answered_at=get_current_time()
                    )
                    db.session.add(answer)
                    
                    if not is_correct and question.question_type in ['choice', 'true_false', 'fill_blank']:
                        existing_wrong = WrongQuestion.query.filter_by(
                            student_id=current_user.id,
                            question_id=question.id
                        ).first()
                        
                        if existing_wrong:
                            existing_wrong.attempt_count += 1
                            existing_wrong.last_reviewed = get_current_time()
                        else:
                            wrong = WrongQuestion(
                                student_id=current_user.id,
                                question_id=question.id,
                                wrong_answer=student_answer,
                                correct_answer=question.correct_answer,
                                created_at=get_current_time()
                            )
                            db.session.add(wrong)
                
                start_time = session.get(f'quiz_{quiz_id}_start')
                if start_time:
                    start_dt = datetime.fromisoformat(start_time)
                    current_time = get_current_time()
                    attempt.total_time = int((current_time - start_dt).total_seconds())
                
                attempt.score = score
                attempt.submitted_at = get_current_time()
                db.session.commit()
                
                session.pop(f'quiz_{quiz_id}_start', None)
                
                flash(f'测验完成！您的得分：{score}', 'success')
                return redirect(url_for('quiz.view_result', attempt_id=attempt.id))
            except Exception as e:
                logger.error(f"Submit quiz error: {e}")
                db.session.rollback()
                flash('提交测验失败，请稍后重试', 'danger')
                return redirect(url_for('quiz.take_quiz', quiz_id=quiz_id))
        
        start_time = session.get(f'quiz_{quiz_id}_start')
        remaining_time = None
        if start_time and quiz.time_limit:
            start_dt = datetime.fromisoformat(start_time)
            current_time = get_current_time()
            elapsed = (current_time - start_dt).total_seconds()
            remaining_time = max(0, quiz.time_limit * 60 - int(elapsed))
        
        return render_template('quiz/take_quiz.html',
                             quiz=quiz,
                             questions=questions,
                             attempt=attempt,
                             remaining_time=remaining_time)
    except Exception as e:
        logger.error(f"Take quiz error: {e}")
        flash('加载测验失败，请稍后重试', 'danger')
        return redirect(url_for('student.quizzes'))

@quiz.route('/result/<int:attempt_id>')
@login_required
def view_result(attempt_id):
    try:
        attempt = QuizAttempt.query.get_or_404(attempt_id)
        
        if attempt.student_id != current_user.id:
            if current_user.is_teacher():
                if attempt.quiz.course.teacher_id != current_user.id:
                    flash('您没有权限查看此结果', 'danger')
                    return redirect(url_for('teacher.dashboard'))
            else:
                flash('您没有权限查看此结果', 'danger')
                return redirect(url_for('main.index'))
        
        answers = attempt.answers.all()
        questions = attempt.quiz.questions.order_by('order').all()
        
        answer_map = {a.question_id: a for a in answers}
        
        correct_count = sum(1 for a in answers if a.is_correct)
        total_count = len(questions)
        
        return render_template('quiz/result.html',
                             attempt=attempt,
                             questions=questions,
                             answer_map=answer_map,
                             correct_count=correct_count,
                             total_count=total_count)
    except Exception as e:
        logger.error(f"View quiz result error: {e}")
        flash('查看结果失败，请稍后重试', 'danger')
        return redirect(url_for('main.index'))
