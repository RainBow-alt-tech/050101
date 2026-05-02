from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_user, logout_user, login_required, current_user
import logging
from app import db
from app.models import User
from app.forms import LoginForm, RegistrationForm
from app.utils.security import get_current_time, validate_email, validate_password

logger = logging.getLogger(__name__)

auth = Blueprint('auth', __name__)

@auth.route('/login', methods=['GET', 'POST'])
def login():
    try:
        if current_user.is_authenticated:
            return redirect(url_for('main.index'))
        
        form = LoginForm()
        if form.validate_on_submit():
            try:
                user = User.query.filter_by(username=form.username.data).first()
                if user and user.check_password(form.password.data):
                    login_user(user)
                    user.last_login = get_current_time()
                    db.session.commit()
                    
                    next_page = request.args.get('next')
                    if next_page:
                        return redirect(next_page)
                    
                    if user.is_teacher():
                        return redirect(url_for('teacher.dashboard'))
                    else:
                        return redirect(url_for('student.dashboard'))
                else:
                    flash('用户名或密码错误', 'danger')
            except Exception as e:
                logger.error(f"Login error: {e}")
                db.session.rollback()
                flash('登录失败，请稍后重试', 'danger')
        
        return render_template('auth/login.html', form=form)
    except Exception as e:
        logger.error(f"Login page error: {e}")
        return render_template('auth/login.html', form=LoginForm())

@auth.route('/register', methods=['GET', 'POST'])
def register():
    try:
        if current_user.is_authenticated:
            return redirect(url_for('main.index'))
        
        form = RegistrationForm()
        if form.validate_on_submit():
            try:
                existing_user = User.query.filter_by(username=form.username.data).first()
                if existing_user:
                    flash('用户名已存在，请选择其他用户名', 'danger')
                    return redirect(url_for('auth.register'))
                
                existing_email = User.query.filter_by(email=form.email.data).first()
                if existing_email:
                    flash('邮箱已被注册，请使用其他邮箱', 'danger')
                    return redirect(url_for('auth.register'))
                
                if not validate_password(form.password.data):
                    flash('密码格式不正确（至少6位）', 'danger')
                    return redirect(url_for('auth.register'))
                
                if not validate_email(form.email.data):
                    flash('邮箱格式不正确', 'danger')
                    return redirect(url_for('auth.register'))
                
                user = User(
                    username=form.username.data,
                    email=form.email.data,
                    role=form.role.data,
                    name=form.name.data,
                    created_at=get_current_time()
                )
                user.set_password(form.password.data)
                
                db.session.add(user)
                db.session.commit()
                
                flash('注册成功！请登录', 'success')
                return redirect(url_for('auth.login'))
            except Exception as e:
                logger.error(f"Registration error: {e}")
                db.session.rollback()
                flash('注册失败，请稍后重试', 'danger')
        
        return render_template('auth/register.html', form=form)
    except Exception as e:
        logger.error(f"Register page error: {e}")
        return render_template('auth/register.html', form=RegistrationForm())

@auth.route('/logout')
@login_required
def logout():
    try:
        logout_user()
        flash('您已成功退出登录', 'info')
        return redirect(url_for('main.index'))
    except Exception as e:
        logger.error(f"Logout error: {e}")
        return redirect(url_for('main.index'))
