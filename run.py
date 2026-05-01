from app import create_app, db
from app.models import User, Course, Chapter, Enrollment, StudyRecord, Assignment, Quiz, Question, Notification
from datetime import datetime, timedelta

app = create_app('development')

@app.shell_context_processor
def make_shell_context():
    return {
        'db': db,
        'User': User,
        'Course': Course,
        'Chapter': Chapter,
        'Enrollment': Enrollment,
        'StudyRecord': StudyRecord,
        'Assignment': Assignment,
        'Quiz': Quiz,
        'Question': Question,
        'Notification': Notification
    }

@app.cli.command()
def initdb():
    db.create_all()
    print('数据库初始化完成！')

@app.cli.command()
def seeddb():
    teacher1 = User(
        username='teacher1',
        email='teacher1@example.com',
        role='teacher',
        name='张老师'
    )
    teacher1.set_password('123456')
    
    teacher2 = User(
        username='teacher2',
        email='teacher2@example.com',
        role='teacher',
        name='李老师'
    )
    teacher2.set_password('123456')
    
    student1 = User(
        username='student1',
        email='student1@example.com',
        role='student',
        name='小明'
    )
    student1.set_password('123456')
    
    student2 = User(
        username='student2',
        email='student2@example.com',
        role='student',
        name='小红'
    )
    student2.set_password('123456')
    
    db.session.add_all([teacher1, teacher2, student1, student2])
    db.session.commit()
    
    course1 = Course(
        title='Python 编程入门',
        description='从零开始学习 Python 编程语言，掌握基础语法和常用数据结构。',
        category='编程开发',
        difficulty='beginner',
        teacher_id=teacher1.id,
        is_published=True
    )
    
    course2 = Course(
        title='数据分析与可视化',
        description='使用 Pandas 和 Matplotlib 进行数据分析和可视化。',
        category='数据科学',
        difficulty='intermediate',
        teacher_id=teacher1.id,
        is_published=True
    )
    
    course3 = Course(
        title='机器学习基础',
        description='学习机器学习的基本概念和常用算法。',
        category='人工智能',
        difficulty='intermediate',
        teacher_id=teacher2.id,
        is_published=True
    )
    
    db.session.add_all([course1, course2, course3])
    db.session.commit()
    
    chapters1 = [
        Chapter(title='Python 简介与环境搭建', description='了解 Python 历史，安装开发环境', course_id=course1.id, order=1),
        Chapter(title='变量与数据类型', description='学习变量、字符串、数字等基本数据类型', course_id=course1.id, order=2),
        Chapter(title='列表与字典', description='掌握列表和字典的使用方法', course_id=course1.id, order=3),
        Chapter(title='条件语句与循环', description='学习 if、for、while 等控制流程', course_id=course1.id, order=4),
        Chapter(title='函数定义与调用', description='了解如何定义和使用函数', course_id=course1.id, order=5),
    ]
    
    chapters2 = [
        Chapter(title='NumPy 基础', description='学习 NumPy 数组操作', course_id=course2.id, order=1),
        Chapter(title='Pandas 数据结构', description='掌握 Series 和 DataFrame', course_id=course2.id, order=2),
        Chapter(title='数据清洗', description='学习数据清洗和预处理技巧', course_id=course2.id, order=3),
        Chapter(title='数据可视化', description='使用 Matplotlib 绘制图表', course_id=course2.id, order=4),
    ]
    
    chapters3 = [
        Chapter(title='机器学习概述', description='了解机器学习的基本概念', course_id=course3.id, order=1),
        Chapter(title='线性回归', description='学习线性回归算法', course_id=course3.id, order=2),
        Chapter(title='逻辑回归', description='掌握分类问题的基础算法', course_id=course3.id, order=3),
        Chapter(title='决策树与随机森林', description='学习集成学习方法', course_id=course3.id, order=4),
    ]
    
    db.session.add_all(chapters1 + chapters2 + chapters3)
    db.session.commit()
    
    enrollment1 = Enrollment(student_id=student1.id, course_id=course1.id)
    enrollment2 = Enrollment(student_id=student1.id, course_id=course2.id)
    enrollment3 = Enrollment(student_id=student2.id, course_id=course1.id)
    
    db.session.add_all([enrollment1, enrollment2, enrollment3])
    db.session.commit()
    
    quiz1 = Quiz(
        title='Python 基础测验',
        description='测试 Python 基础知识掌握情况',
        course_id=course1.id,
        chapter_id=chapters1[1].id,
        time_limit=30,
        max_score=100,
        is_published=True
    )
    db.session.add(quiz1)
    db.session.commit()
    
    questions1 = [
        Question(
            quiz_id=quiz1.id,
            question_type='choice',
            content='Python 中定义函数使用哪个关键字？',
            options='A. function\nB. def\nC. func\nD. define',
            correct_answer='B',
            explanation='Python 中使用 def 关键字来定义函数。',
            points=20,
            knowledge_point='函数定义'
        ),
        Question(
            quiz_id=quiz1.id,
            question_type='choice',
            content='以下哪个不是 Python 的数据类型？',
            options='A. int\nB. string\nC. boolean\nD. array',
            correct_answer='D',
            explanation='Python 中的基本数据类型包括 int, str, bool, list, dict 等，array 不是内置类型。',
            points=20,
            knowledge_point='数据类型'
        ),
        Question(
            quiz_id=quiz1.id,
            question_type='true_false',
            content='Python 是一种强类型语言，变量类型不能改变。',
            options='',
            correct_answer='False',
            explanation='Python 是动态类型语言，变量可以在运行时改变类型。',
            points=20,
            knowledge_point='Python 特性'
        ),
        Question(
            quiz_id=quiz1.id,
            question_type='fill_blank',
            content='Python 中用于获取列表长度的函数是 ________。',
            options='',
            correct_answer='len',
            explanation='len() 函数用于获取序列（如列表、字符串等）的长度。',
            points=20,
            knowledge_point='内置函数'
        ),
        Question(
            quiz_id=quiz1.id,
            question_type='choice',
            content='以下哪个方法可以向列表末尾添加元素？',
            options='A. append()\nB. add()\nC. insert()\nD. extend()',
            correct_answer='A',
            explanation='append() 方法用于在列表末尾添加单个元素。',
            points=20,
            knowledge_point='列表操作'
        ),
    ]
    
    db.session.add_all(questions1)
    db.session.commit()
    
    assignment1 = Assignment(
        title='编写第一个 Python 程序',
        description='编写一个程序，输出 "Hello, World!"，并计算 1 到 100 的和。',
        course_id=course1.id,
        chapter_id=chapters1[0].id,
        due_date=datetime.utcnow() + timedelta(days=7),
        max_score=100
    )
    
    assignment2 = Assignment(
        title='数据结构练习',
        description='创建一个列表和字典，并进行基本操作。',
        course_id=course1.id,
        chapter_id=chapters1[2].id,
        due_date=datetime.utcnow() + timedelta(days=14),
        max_score=100
    )
    
    db.session.add_all([assignment1, assignment2])
    db.session.commit()
    
    notification1 = Notification(
        user_id=student1.id,
        title='欢迎加入智能教育系统',
        message='欢迎您加入智能教育系统，开始您的学习之旅吧！',
        notification_type='system'
    )
    
    notification2 = Notification(
        user_id=student1.id,
        title='新课程上线',
        message='您感兴趣的"数据分析与可视化"课程已经上线，快来学习吧！',
        notification_type='course'
    )
    
    db.session.add_all([notification1, notification2])
    db.session.commit()
    
    print('测试数据填充完成！')
    print('教师账号: teacher1 / 123456')
    print('学生账号: student1 / 123456')

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True, host='0.0.0.0', port=5000)
