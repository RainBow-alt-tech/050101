from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, SubmitField, TextAreaField, SelectField, IntegerField, FloatField, DateTimeField, FileField
from wtforms.validators import DataRequired, Length, Email, EqualTo, NumberRange, Optional
from flask_wtf.file import FileAllowed, FileRequired

class LoginForm(FlaskForm):
    username = StringField('用户名', validators=[DataRequired(), Length(min=2, max=64)])
    password = PasswordField('密码', validators=[DataRequired()])
    submit = SubmitField('登录')

class RegistrationForm(FlaskForm):
    username = StringField('用户名', validators=[DataRequired(), Length(min=2, max=64)])
    email = StringField('邮箱', validators=[DataRequired(), Email()])
    password = PasswordField('密码', validators=[DataRequired(), Length(min=6)])
    password2 = PasswordField('确认密码', validators=[DataRequired(), EqualTo('password')])
    role = SelectField('角色', choices=[('student', '学生'), ('teacher', '教师')], validators=[DataRequired()])
    name = StringField('姓名', validators=[DataRequired(), Length(max=64)])
    submit = SubmitField('注册')

class CourseForm(FlaskForm):
    title = StringField('课程名称', validators=[DataRequired(), Length(max=100)])
    description = TextAreaField('课程描述', validators=[Optional()])
    category = StringField('课程分类', validators=[Optional(), Length(max=50)])
    difficulty = SelectField('难度等级', choices=[('beginner', '初级'), ('intermediate', '中级'), ('advanced', '高级')], default='beginner')
    thumbnail = FileField('课程封面', validators=[Optional(), FileAllowed(['jpg', 'png', 'jpeg'], '只允许图片文件')])
    submit = SubmitField('保存课程')

class ChapterForm(FlaskForm):
    title = StringField('章节名称', validators=[DataRequired(), Length(max=100)])
    description = TextAreaField('章节描述', validators=[Optional()])
    order = IntegerField('排序', validators=[Optional(), NumberRange(min=0)])
    content = TextAreaField('章节内容', validators=[Optional()])
    video_url = StringField('视频链接', validators=[Optional(), Length(max=200)])
    document = FileField('文档附件', validators=[Optional(), FileAllowed(['pdf', 'doc', 'docx', 'ppt', 'pptx'], '只允许文档文件')])
    submit = SubmitField('保存章节')

class AssignmentForm(FlaskForm):
    title = StringField('作业名称', validators=[DataRequired(), Length(max=100)])
    description = TextAreaField('作业描述', validators=[Optional()])
    chapter_id = SelectField('所属章节', coerce=int, validators=[DataRequired()])
    file = FileField('作业文件', validators=[Optional(), FileAllowed(['pdf', 'doc', 'docx', 'zip'], '只允许文档或压缩文件')])
    due_date = DateTimeField('截止日期', format='%Y-%m-%dT%H:%M', validators=[DataRequired()])
    max_score = IntegerField('满分', validators=[DataRequired(), NumberRange(min=1)])
    submit = SubmitField('发布作业')

class AssignmentSubmitForm(FlaskForm):
    file = FileField('上传作业', validators=[FileRequired(), FileAllowed(['pdf', 'doc', 'docx', 'zip', 'jpg', 'png'], '只允许文档、图片或压缩文件')])
    content = TextAreaField('作业说明', validators=[Optional()])
    submit = SubmitField('提交作业')

class QuizForm(FlaskForm):
    title = StringField('测验名称', validators=[DataRequired(), Length(max=100)])
    description = TextAreaField('测验描述', validators=[Optional()])
    chapter_id = SelectField('所属章节', coerce=int, validators=[DataRequired()])
    time_limit = IntegerField('时间限制（分钟）', validators=[Optional(), NumberRange(min=1)])
    max_score = IntegerField('满分', validators=[DataRequired(), NumberRange(min=1)])
    submit = SubmitField('保存测验')

class QuestionForm(FlaskForm):
    question_type = SelectField('题目类型', choices=[('choice', '选择题'), ('true_false', '判断题'), ('fill_blank', '填空题'), ('essay', '问答题')], validators=[DataRequired()])
    content = TextAreaField('题目内容', validators=[DataRequired()])
    options = TextAreaField('选项（选择题用，每行一个选项）', validators=[Optional()])
    correct_answer = TextAreaField('正确答案', validators=[DataRequired()])
    explanation = TextAreaField('答案解析', validators=[Optional()])
    points = IntegerField('分值', validators=[DataRequired(), NumberRange(min=1)])
    knowledge_point = StringField('知识点', validators=[Optional(), Length(max=100)])
    submit = SubmitField('保存题目')

class GradeForm(FlaskForm):
    score = FloatField('得分', validators=[DataRequired(), NumberRange(min=0)])
    feedback = TextAreaField('评语', validators=[Optional()])
    submit = SubmitField('批改完成')

class ProfileForm(FlaskForm):
    name = StringField('姓名', validators=[DataRequired(), Length(max=64)])
    email = StringField('邮箱', validators=[DataRequired(), Email()])
    avatar = FileField('头像', validators=[Optional(), FileAllowed(['jpg', 'png', 'jpeg'], '只允许图片文件')])
    submit = SubmitField('保存修改')

class PasswordForm(FlaskForm):
    old_password = PasswordField('当前密码', validators=[DataRequired()])
    new_password = PasswordField('新密码', validators=[DataRequired(), Length(min=6)])
    new_password2 = PasswordField('确认新密码', validators=[DataRequired(), EqualTo('new_password')])
    submit = SubmitField('修改密码')
