from flask import Blueprint, render_template
from flask_login import current_user
from app.models import Course

main = Blueprint('main', __name__)

@main.route('/')
def index():
    courses = Course.query.filter_by(is_published=True).order_by(Course.created_at.desc()).limit(6).all()
    return render_template('index.html', courses=courses)

@main.route('/courses')
def courses():
    courses = Course.query.filter_by(is_published=True).order_by(Course.created_at.desc()).all()
    return render_template('courses.html', courses=courses)

@main.route('/course/<int:course_id>')
def course_detail(course_id):
    course = Course.query.get_or_404(course_id)
    if not course.is_published:
        if not current_user.is_authenticated or current_user.id != course.teacher_id:
            return render_template('404.html'), 404
    
    chapters = course.chapters.order_by('order').all()
    return render_template('course_detail.html', course=course, chapters=chapters)
