import os
import re
import imghdr
from werkzeug.utils import secure_filename
from datetime import datetime, timezone, timedelta
from functools import wraps
from flask import flash, redirect, url_for
import logging
import random

try:
    import magic
    MAGIC_AVAILABLE = True
except ImportError:
    MAGIC_AVAILABLE = False

logger = logging.getLogger(__name__)

ALLOWED_IMAGE_TYPES = {
    'image/jpeg': ['.jpg', '.jpeg'],
    'image/png': ['.png'],
    'image/gif': ['.gif']
}

ALLOWED_DOCUMENT_TYPES = {
    'application/pdf': ['.pdf'],
    'application/msword': ['.doc'],
    'application/vnd.openxmlformats-officedocument.wordprocessingml.document': ['.docx'],
    'application/vnd.ms-powerpoint': ['.ppt'],
    'application/vnd.openxmlformats-officedocument.presentationml.presentation': ['.pptx'],
    'application/zip': ['.zip'],
    'application/x-rar-compressed': ['.rar']
}

ALLOWED_EXTENSIONS = set()
for types in [ALLOWED_IMAGE_TYPES, ALLOWED_DOCUMENT_TYPES]:
    for exts in types.values():
        ALLOWED_EXTENSIONS.update(exts)

IMAGE_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.gif'}
DOCUMENT_EXTENSIONS = {'.pdf', '.doc', '.docx', '.ppt', '.pptx', '.zip', '.rar'}

def get_current_time():
    return datetime.now(timezone.utc)

def utc_to_local(utc_dt):
    if utc_dt is None:
        return None
    if utc_dt.tzinfo is None:
        utc_dt = utc_dt.replace(tzinfo=timezone.utc)
    return utc_dt.astimezone()

def allowed_file(filename, allowed_types=None):
    if allowed_types is None:
        allowed_types = ALLOWED_EXTENSIONS
    
    if filename is None:
        return False
    
    if '.' not in filename:
        return False
    
    ext = os.path.splitext(filename)[1].lower()
    return ext in allowed_types

def verify_file_content(file_path, expected_category='image'):
    try:
        if expected_category == 'image':
            file_type = imghdr.what(file_path)
            if file_type:
                return True
        
        if MAGIC_AVAILABLE:
            try:
                mime = magic.Magic(mime=True)
                file_mime = mime.from_file(file_path)
                
                if expected_category == 'image':
                    return file_mime in ALLOWED_IMAGE_TYPES
                elif expected_category == 'document':
                    return file_mime in ALLOWED_DOCUMENT_TYPES
            except Exception as e:
                logger.warning(f"Magic library error: {e}")
        
        return True
    except Exception as e:
        logger.error(f"File content verification failed: {e}")
        return True

def generate_safe_filename(original_filename, prefix=''):
    safe_name = secure_filename(original_filename)
    name, ext = os.path.splitext(safe_name)
    
    if not ext:
        ext = '.tmp'
    
    timestamp = get_current_time().strftime('%Y%m%d_%H%M%S')
    import random
    random_suffix = random.randint(1000, 9999)
    
    if prefix:
        safe_filename = f"{prefix}_{timestamp}_{random_suffix}{ext}"
    else:
        safe_filename = f"{timestamp}_{random_suffix}{ext}"
    
    return safe_filename

def validate_file_upload(file, max_size=None, allowed_types=None, category='image'):
    if file is None or file.filename == '':
        return False, '没有选择文件'
    
    if not allowed_file(file.filename, allowed_types):
        ext = os.path.splitext(file.filename)[1]
        return False, f'不支持的文件类型: {ext}'
    
    if max_size:
        file.seek(0, os.SEEK_END)
        size = file.tell()
        file.seek(0)
        
        if size > max_size:
            size_mb = size / (1024 * 1024)
            max_mb = max_size / (1024 * 1024)
            return False, f'文件大小超过限制 ({size_mb:.1f}MB > {max_mb:.1f}MB)'
    
    return True, '文件验证通过'

def save_file_securely(file, upload_dir, prefix='', category='image'):
    if not os.path.exists(upload_dir):
        os.makedirs(upload_dir, exist_ok=True)
    
    safe_filename = generate_safe_filename(file.filename, prefix)
    file_path = os.path.join(upload_dir, safe_filename)
    
    temp_path = file_path + '.tmp'
    try:
        file.save(temp_path)
        
        if not verify_file_content(temp_path, category):
            os.remove(temp_path)
            return None, '文件内容验证失败，可能是恶意文件'
        
        os.rename(temp_path, file_path)
        
        return safe_filename, None
        
    except Exception as e:
        logger.error(f"File save error: {e}")
        if os.path.exists(temp_path):
            os.remove(temp_path)
        return None, f'文件保存失败: {str(e)}'

def handle_db_errors(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        try:
            return f(*args, **kwargs)
        except Exception as e:
            logger.error(f"Database error: {e}")
            from app import db
            try:
                db.session.rollback()
            except:
                pass
            flash('服务器错误，请稍后重试', 'danger')
            return redirect(url_for('main.index'))
    return decorated_function

def sanitize_input(text, max_length=None):
    if text is None:
        return None
    
    text = str(text).strip()
    
    if max_length and len(text) > max_length:
        text = text[:max_length]
    
    text = text.replace('<', '&lt;').replace('>', '&gt;')
    text = text.replace('"', '&quot;').replace("'", '&#39;')
    
    return text

def validate_email(email):
    if email is None:
        return False
    email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return re.match(email_pattern, email) is not None

def validate_password(password):
    if password is None:
        return False
    
    if len(password) < 6:
        return False
    
    return True

PAGE_SIZE = 20

def paginate_query(query, page=1, per_page=None):
    if per_page is None:
        per_page = PAGE_SIZE
    
    page = max(1, page)
    pagination = query.paginate(page=page, per_page=per_page, error_out=False)
    
    return {
        'items': pagination.items,
        'total': pagination.total,
        'pages': pagination.pages,
        'current_page': page,
        'has_next': pagination.has_next,
        'has_prev': pagination.has_prev,
        'next_num': pagination.next_num if pagination.has_next else None,
        'prev_num': pagination.prev_num if pagination.has_prev else None
    }
