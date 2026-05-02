from flask import Blueprint, render_template, request
from flask_login import current_user
import logging
from app import db
from app.models import Course, Chapter
from app.utils.security import paginate_query

logger = logging.getLogger(__name__)

main = Blueprint('main', __name__)

@main.route('/')
def index():
    try:
        courses = Course.query.filter_by(is_published=True).order_by(Course.created_at.desc()).limit(6).all()
        return render_template('index.html', courses=courses)
    except Exception as e:
        logger.error(f"Index page error: {e}")
        return render_template('index.html', courses=[])

@main.route('/courses')
def courses():
    try:
        page = request.args.get('page', 1, type=int)
        
        query = Course.query.filter_by(is_published=True).order_by(Course.created_at.desc())
        pagination = paginate_query(query, page=page)
        
        return render_template('courses.html', 
                             courses=pagination['items'],
                             pagination=pagination)
    except Exception as e:
        logger.error(f"Courses page error: {e}")
        return render_template('courses.html', 
                             courses=[],
                             pagination={'items': [], 'current_page': 1, 'pages': 0, 'total': 0})

@main.route('/course/<int:course_id>')
def course_detail(course_id):
    try:
        course = Course.query.get_or_404(course_id)
        
        if not course.is_published:
            if not current_user.is_authenticated or current_user.id != course.teacher_id:
                return render_template('404.html'), 404
        
        chapters = course.chapters.order_by('order').all()
        return render_template('course_detail.html', course=course, chapters=chapters)
    except Exception as e:
        logger.error(f"Course detail error: {e}")
        return render_template('404.html'), 404
