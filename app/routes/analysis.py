from flask import Blueprint, render_template, jsonify
from flask_login import login_required, current_user
from datetime import datetime, timedelta
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import io
import base64
import logging
from app import db
from app.models import StudyRecord, QuizAttempt, AssignmentSubmission, Enrollment, Course, Chapter, Question, WrongQuestion, User
from app.utils.security import get_current_time

logger = logging.getLogger(__name__)

analysis = Blueprint('analysis', __name__)

def create_base64_plot(fig):
    try:
        buffer = io.BytesIO()
        fig.savefig(buffer, format='png', dpi=100, bbox_inches='tight')
        buffer.seek(0)
        image_base64 = base64.b64encode(buffer.getvalue()).decode()
        plt.close(fig)
        return image_base64
    except Exception as e:
        logger.error(f"Create plot error: {e}")
        return None

@analysis.route('/student')
@login_required
def student_analysis():
    try:
        if not current_user.is_student():
            return render_template('403.html'), 403
        
        enrollments = current_user.enrollments.all()
        courses = [e.course for e in enrollments]
        
        total_study_time = db.session.query(db.func.sum(StudyRecord.study_duration)).filter(
            StudyRecord.student_id == current_user.id
        ).scalar() or 0
        
        total_quizzes = QuizAttempt.query.filter_by(student_id=current_user.id).count()
        average_score = db.session.query(db.func.avg(QuizAttempt.score)).filter(
            QuizAttempt.student_id == current_user.id,
            QuizAttempt.score != None
        ).scalar() or 0
        
        wrong_questions_count = WrongQuestion.query.filter_by(
            student_id=current_user.id,
            is_mastered=False
        ).count()
        
        study_trend_plot = generate_study_trend_plot()
        course_progress_plot = generate_course_progress_plot()
        knowledge_radar_plot = generate_knowledge_radar_plot()
        score_distribution_plot = generate_score_distribution_plot()
        
        return render_template('analysis/student.html',
                             total_study_time=total_study_time,
                             total_quizzes=total_quizzes,
                             average_score=round(average_score, 1),
                             wrong_questions_count=wrong_questions_count,
                             courses=courses,
                             study_trend_plot=study_trend_plot,
                             course_progress_plot=course_progress_plot,
                             knowledge_radar_plot=knowledge_radar_plot,
                             score_distribution_plot=score_distribution_plot)
    except Exception as e:
        logger.error(f"Student analysis error: {e}")
        return render_template('analysis/student.html',
                             total_study_time=0,
                             total_quizzes=0,
                             average_score=0,
                             wrong_questions_count=0,
                             courses=[],
                             study_trend_plot=None,
                             course_progress_plot=None,
                             knowledge_radar_plot=None,
                             score_distribution_plot=None)

def generate_study_trend_plot():
    try:
        days = 7
        dates = []
        study_times = []
        
        now = get_current_time()
        for i in range(days):
            date = now.date() - timedelta(days=days - 1 - i)
            dates.append(date.strftime('%m-%d'))
            
            start_of_day = datetime.combine(date, datetime.min.time())
            end_of_day = datetime.combine(date, datetime.max.time())
            
            daily_time = db.session.query(db.func.sum(StudyRecord.study_duration)).filter(
                StudyRecord.student_id == current_user.id,
                StudyRecord.last_studied >= start_of_day,
                StudyRecord.last_studied <= end_of_day
            ).scalar() or 0
            
            study_times.append(daily_time / 60)
        
        fig, ax = plt.subplots(figsize=(8, 4))
        ax.plot(dates, study_times, marker='o', linewidth=2, color='#3b82f6')
        ax.fill_between(dates, study_times, alpha=0.3, color='#3b82f6')
        ax.set_xlabel('日期')
        ax.set_ylabel('学习时长（分钟）')
        ax.set_title('近7天学习趋势')
        ax.grid(True, alpha=0.3)
        plt.xticks(rotation=45)
        plt.tight_layout()
        
        return create_base64_plot(fig)
    except Exception as e:
        logger.error(f"Generate study trend plot error: {e}")
        return None

def generate_course_progress_plot():
    try:
        enrollments = current_user.enrollments.all()
        
        if not enrollments:
            return None
        
        course_names = []
        progress_values = []
        
        for enrollment in enrollments:
            course = enrollment.course
            course_names.append(course.title[:15] + '...' if len(course.title) > 15 else course.title)
            progress_values.append(enrollment.progress or 0)
        
        fig, ax = plt.subplots(figsize=(8, 4))
        bars = ax.barh(course_names, progress_values, color=['#3b82f6', '#10b981', '#f59e0b', '#ef4444', '#8b5cf6'])
        ax.set_xlabel('完成进度（%）')
        ax.set_title('各课程学习进度')
        ax.set_xlim(0, 100)
        
        for bar in bars:
            width = bar.get_width()
            ax.text(width + 1, bar.get_y() + bar.get_height()/2,
                    f'{width:.1f}%',
                    va='center')
        
        plt.tight_layout()
        return create_base64_plot(fig)
    except Exception as e:
        logger.error(f"Generate course progress plot error: {e}")
        return None

def generate_knowledge_radar_plot():
    try:
        wrong_questions = WrongQuestion.query.filter_by(
            student_id=current_user.id,
            is_mastered=False
        ).all()
        
        knowledge_points = {}
        for wq in wrong_questions:
            kp = wq.question.knowledge_point or '未分类'
            if kp not in knowledge_points:
                knowledge_points[kp] = {'total': 0, 'wrong': 0}
            knowledge_points[kp]['total'] += 1
            knowledge_points[kp]['wrong'] += wq.attempt_count
        
        if not knowledge_points:
            return None
        
        labels = list(knowledge_points.keys())[:6]
        values = []
        
        for kp in labels:
            total = knowledge_points[kp]['total']
            wrong = knowledge_points[kp]['wrong']
            mastery = max(0, 100 - (wrong / max(1, total) * 50))
            values.append(mastery)
        
        if len(labels) < 3:
            return None
        
        num_vars = len(labels)
        angles = np.linspace(0, 2 * np.pi, num_vars, endpoint=False).tolist()
        values += values[:1]
        angles += angles[:1]
        
        fig, ax = plt.subplots(figsize=(6, 6), subplot_kw=dict(polar=True))
        ax.fill(angles, values, alpha=0.3, color='#3b82f6')
        ax.plot(angles, values, color='#3b82f6', linewidth=2)
        ax.set_xticks(angles[:-1])
        ax.set_xticklabels(labels, fontsize=8)
        ax.set_ylim(0, 100)
        ax.set_title('知识点掌握度雷达图', y=1.1)
        
        return create_base64_plot(fig)
    except Exception as e:
        logger.error(f"Generate knowledge radar plot error: {e}")
        return None

def generate_score_distribution_plot():
    try:
        attempts = QuizAttempt.query.filter_by(
            student_id=current_user.id
        ).filter(QuizAttempt.score != None).all()
        
        if not attempts:
            return None
        
        scores = [a.score for a in attempts]
        
        fig, ax = plt.subplots(figsize=(8, 4))
        n, bins, patches = ax.hist(scores, bins=10, edgecolor='white', color='#3b82f6', alpha=0.7)
        ax.set_xlabel('分数')
        ax.set_ylabel('次数')
        ax.set_title('测验成绩分布')
        ax.grid(True, alpha=0.3, axis='y')
        
        mean_score = np.mean(scores)
        ax.axvline(mean_score, color='#ef4444', linestyle='dashed', linewidth=2, label=f'平均分: {mean_score:.1f}')
        ax.legend()
        
        plt.tight_layout()
        return create_base64_plot(fig)
    except Exception as e:
        logger.error(f"Generate score distribution plot error: {e}")
        return None

@analysis.route('/teacher/course/<int:course_id>')
@login_required
def teacher_course_analysis(course_id):
    try:
        if not current_user.is_teacher():
            return render_template('403.html'), 403
        
        course = Course.query.get_or_404(course_id)
        if course.teacher_id != current_user.id:
            return render_template('403.html'), 403
        
        enrollments = course.enrollments.all()
        total_students = len(enrollments)
        
        chapters = course.chapters.all()
        total_chapters = len(chapters)
        
        chapter_progress = []
        for chapter in chapters:
            completed = StudyRecord.query.filter_by(
                chapter_id=chapter.id,
                is_completed=True
            ).count()
            chapter_progress.append({
                'title': chapter.title,
                'completed': completed,
                'total': total_students,
                'percentage': (completed / total_students * 100) if total_students > 0 else 0
            })
        
        assignments = course.assignments.all()
        assignment_stats = []
        for assignment in assignments:
            submissions = assignment.submissions.all()
            submitted_count = len(submissions)
            graded_count = sum(1 for s in submissions if s.score is not None)
            avg_score = db.session.query(db.func.avg(AssignmentSubmission.score)).filter(
                AssignmentSubmission.assignment_id == assignment.id,
                AssignmentSubmission.score != None
            ).scalar() or 0
            
            assignment_stats.append({
                'title': assignment.title,
                'submitted': submitted_count,
                'graded': graded_count,
                'avg_score': round(avg_score, 1)
            })
        
        quizzes = course.quizzes.filter_by(is_published=True).all()
        quiz_stats = []
        for quiz in quizzes:
            attempts = quiz.attempts.all()
            attempt_count = len(attempts)
            avg_score = db.session.query(db.func.avg(QuizAttempt.score)).filter(
                QuizAttempt.quiz_id == quiz.id,
                QuizAttempt.score != None
            ).scalar() or 0
            
            quiz_stats.append({
                'title': quiz.title,
                'attempts': attempt_count,
                'avg_score': round(avg_score, 1)
            })
        
        student_progress_plot = generate_student_progress_plot(course)
        score_comparison_plot = generate_score_comparison_plot(course)
        
        return render_template('analysis/teacher_course.html',
                             course=course,
                             total_students=total_students,
                             total_chapters=total_chapters,
                             chapter_progress=chapter_progress,
                             assignment_stats=assignment_stats,
                             quiz_stats=quiz_stats,
                             student_progress_plot=student_progress_plot,
                             score_comparison_plot=score_comparison_plot)
    except Exception as e:
        logger.error(f"Teacher course analysis error: {e}")
        return render_template('500.html'), 500

def generate_student_progress_plot(course):
    try:
        enrollments = course.enrollments.all()
        
        if not enrollments:
            return None
        
        student_names = []
        progress_values = []
        
        for enrollment in enrollments[:15]:
            student = enrollment.student
            student_names.append(student.name[:10] if student.name else student.username[:10])
            progress_values.append(enrollment.progress or 0)
        
        if not student_names:
            return None
        
        fig, ax = plt.subplots(figsize=(10, 6))
        y_pos = range(len(student_names))
        bars = ax.barh(y_pos, progress_values, color='#3b82f6')
        ax.set_yticks(y_pos)
        ax.set_yticklabels(student_names)
        ax.set_xlabel('学习进度（%）')
        ax.set_title('学生学习进度分布')
        ax.set_xlim(0, 100)
        
        for i, bar in enumerate(bars):
            width = bar.get_width()
            ax.text(width + 1, bar.get_y() + bar.get_height()/2,
                    f'{progress_values[i]:.1f}%',
                    va='center')
        
        plt.tight_layout()
        return create_base64_plot(fig)
    except Exception as e:
        logger.error(f"Generate student progress plot error: {e}")
        return None

def generate_score_comparison_plot(course):
    try:
        quizzes = course.quizzes.filter_by(is_published=True).all()
        
        if not quizzes:
            return None
        
        quiz_titles = []
        avg_scores = []
        
        for quiz in quizzes:
            quiz_titles.append(quiz.title[:12] + '...' if len(quiz.title) > 12 else quiz.title)
            avg_score = db.session.query(db.func.avg(QuizAttempt.score)).filter(
                QuizAttempt.quiz_id == quiz.id,
                QuizAttempt.score != None
            ).scalar() or 0
            avg_scores.append(avg_score)
        
        fig, ax = plt.subplots(figsize=(8, 4))
        bars = ax.bar(quiz_titles, avg_scores, color='#10b981')
        ax.set_ylabel('平均分')
        ax.set_title('各测验平均分对比')
        ax.set_ylim(0, max(avg_scores) + 10 if avg_scores else 100)
        
        for bar in bars:
            height = bar.get_height()
            ax.text(bar.get_x() + bar.get_width()/2., height + 1,
                    f'{height:.1f}',
                    ha='center')
        
        plt.xticks(rotation=45, ha='right')
        plt.tight_layout()
        return create_base64_plot(fig)
    except Exception as e:
        logger.error(f"Generate score comparison plot error: {e}")
        return None
