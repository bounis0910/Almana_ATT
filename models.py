from flask_sqlalchemy import SQLAlchemy
from datetime import time

db = SQLAlchemy()


class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(128), nullable=False)
    role = db.Column(db.String(32), nullable=False)  # admin, staff, teacher
    password_hash = db.Column(db.String(256), nullable=True)


class SchoolClass(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(64), nullable=False)


class Student(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(128), nullable=False)
    class_id = db.Column(db.Integer, db.ForeignKey('school_class.id'))
    clazz = db.relationship('SchoolClass')


class Subject(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(128), nullable=False)


class TeacherSubject(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    teacher_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    subject_id = db.Column(db.Integer, db.ForeignKey('subject.id'))
    teacher = db.relationship('User')
    subject = db.relationship('Subject')


class Schedule(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    class_id = db.Column(db.Integer, db.ForeignKey('school_class.id'))
    day_of_week = db.Column(db.Integer, nullable=False)  # 0=Mon
    period_number = db.Column(db.Integer, nullable=False)
    start_time = db.Column(db.Time, nullable=False)
    end_time = db.Column(db.Time, nullable=False)
    clazz = db.relationship('SchoolClass')


class Attendance(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('student.id'))
    class_id = db.Column(db.Integer, db.ForeignKey('school_class.id'))
    date = db.Column(db.Date, nullable=False)
    period_number = db.Column(db.Integer, nullable=False)
    status = db.Column(db.String(16), nullable=False)  # present / absent
    noted_by = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    student = db.relationship('Student')


class Note(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('student.id'))
    teacher_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    date = db.Column(db.Date, nullable=False)
    note_text = db.Column(db.Text)
    student = db.relationship('Student')


def init_db(app):
    with app.app_context():
        db.create_all()
        # create sample admin/staff/teacher if not present
        if not User.query.filter_by(role='admin').first():
            from werkzeug.security import generate_password_hash
            a = User(name='Administrator', role='admin', password_hash=generate_password_hash('admin123'))
            s = User(name='StaffUser', role='staff', password_hash=generate_password_hash('staff123'))
            t = User(name='TeacherOne', role='teacher')
            db.session.add_all([a, s, t])
            db.session.commit()
