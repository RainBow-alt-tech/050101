from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
import logging
from app import db
from app.models import Course, Chapter, Enrollment, StudyRecord
from app.utils.security import get_current_time

logger = logging.getLogger(__name__)

course = Blueprint('course', __name__)

@course.route('/<int:course_id>/enroll', methods=['POST'])
@login_required
def enroll(course_id):
    try:
        if not current_user.is_student():
            flash('只有学生可以选课', 'danger')
            return redirect(url_for('main.course_detail', course_id=course_id))
        
        course = Course.query.get_or_404(course_id)
        if not course.is_published:
            flash('此课程尚未开放', 'danger')
            return redirect(url_for('main.course_detail', course_id=course_id))
        
        existing = Enrollment.query.filter_by(
            student_id=current_user.id,
            course_id=course_id
        ).first()
        
        if existing:
            flash('您已经选过此课程', 'info')
            return redirect(url_for('student.my_courses'))
        
        enrollment = Enrollment(
            student_id=current_user.id,
            course_id=course_id,
            enrolled_at=get_current_time()
        )
        db.session.add(enrollment)
        db.session.commit()
        
        flash('选课成功！', 'success')
        return redirect(url_for('student.my_courses'))
    except Exception as e:
        logger.error(f"Enroll error: {e}")
        db.session.rollback()
        flash('选课失败，请稍后重试', 'danger')
        return redirect(url_for('main.course_detail', course_id=course_id))

@course.route('/<int:course_id>/learn')
@login_required
def learn(course_id):
    try:
        if not current_user.is_student():
            flash('只有学生可以学习课程', 'danger')
            return redirect(url_for('main.course_detail', course_id=course_id))
        
        enrollment = Enrollment.query.filter_by(
            student_id=current_user.id,
            course_id=course_id
        ).first()
        
        if not enrollment:
            flash('请先选择此课程', 'danger')
            return redirect(url_for('main.course_detail', course_id=course_id))
        
        course = Course.query.get_or_404(course_id)
        chapters = course.chapters.order_by('order').all()
        
        progress_data = {}
        for chapter in chapters:
            record = StudyRecord.query.filter_by(
                student_id=current_user.id,
                chapter_id=chapter.id
            ).first()
            progress_data[chapter.id] = {
                'is_completed': record.is_completed if record else False,
                'study_duration': record.study_duration if record else 0
            }
        
        return render_template('course/learn.html', 
                             course=course, 
                             chapters=chapters,
                             progress_data=progress_data)
    except Exception as e:
        logger.error(f"Learn course error: {e}")
        flash('加载课程失败，请稍后重试', 'danger')
        return redirect(url_for('student.my_courses'))

@course.route('/chapter/<int:chapter_id>/study', methods=['GET', 'POST'])
@login_required
def study_chapter(chapter_id):
    try:
        if not current_user.is_student():
            flash('只有学生可以学习', 'danger')
            return redirect(url_for('main.index'))
        
        chapter = Chapter.query.get_or_404(chapter_id)
        course = chapter.course
        
        enrollment = Enrollment.query.filter_by(
            student_id=current_user.id,
            course_id=course.id
        ).first()
        
        if not enrollment:
            flash('请先选择此课程', 'danger')
            return redirect(url_for('main.course_detail', course_id=course.id))
        
        if request.method == 'POST':
            try:
                data = request.get_json() or {}
                duration = data.get('duration', 0)
                is_completed = data.get('is_completed', False)
                
                if not isinstance(duration, (int, float)) or duration < 0:
                    duration = 0
                
                record = StudyRecord.query.filter_by(
                    student_id=current_user.id,
                    chapter_id=chapter_id
                ).first()
                
                if not record:
                    record = StudyRecord(
                        student_id=current_user.id,
                        chapter_id=chapter_id,
                        first_studied=get_current_time()
                    )
                    db.session.add(record)
                
                record.study_duration += duration
                record.last_studied = get_current_time()
                
                if is_completed and not record.is_completed:
                    record.is_completed = True
                    record.completed_at = get_current_time()
                
                enrollment.last_accessed = get_current_time()
                
                total_chapters = course.chapters.count()
                if total_chapters > 0:
                    completed_chapters = StudyRecord.query.filter(
                        StudyRecord.student_id == current_user.id,
                        StudyRecord.chapter_id.in_([c.id for c in course.chapters]),
                        StudyRecord.is_completed == True
                    ).count()
                    enrollment.progress = min(100, (completed_chapters / total_chapters) * 100)
                
                db.session.commit()
                
                return jsonify({'success': True, 'progress': enrollment.progress})
            except Exception as e:
                logger.error(f"Study chapter POST error: {e}")
                db.session.rollback()
                return jsonify({'success': False, 'message': '更新学习进度失败'}), 500
        
        record = StudyRecord.query.filter_by(
            student_id=current_user.id,
            chapter_id=chapter_id
        ).first()
        
        chapters = course.chapters.order_by('order').all()
        chapter_index = None
        for i, c in enumerate(chapters):
            if c.id == chapter_id:
                chapter_index = i
                break
        
        prev_chapter = chapters[chapter_index - 1] if chapter_index and chapter_index > 0 else None
        next_chapter = chapters[chapter_index + 1] if chapter_index is not None and chapter_index < len(chapters) - 1 else None
        
        return render_template('course/chapter_study.html',
                             chapter=chapter,
                             course=course,
                             record=record,
                             prev_chapter=prev_chapter,
                             next_chapter=next_chapter)
    except Exception as e:
        logger.error(f"Study chapter error: {e}")
        flash('加载章节失败，请稍后重试', 'danger')
        return redirect(url_for('student.my_courses'))
