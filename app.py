from flask import Flask, render_template, request, redirect, url_for, flash, session, send_file
from werkzeug.security import generate_password_hash, check_password_hash
from models import db, init_db, User, SchoolClass, Student, Subject, TeacherSubject, Schedule, Attendance, Note
from utils import ensure_data_folder, import_from_excel, update_attendance_excel, export_attendance_pdf, export_attendance_excel
import os
from datetime import datetime, date

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///attdbalmana.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev_secret')

db.init_app(app)


def setup():
    # Initialize database and data folder inside app context.
    # Avoid using the `before_first_request` decorator to prevent
    # AttributeError in environments where it's unavailable.
    with app.app_context():
        init_db(app)
        ensure_data_folder()

# Run setup immediately so DB and data folder exist before server start.
setup()


def find_user_by_password_only(pw):
    users = User.query.all()
    for u in users:
        if u.password_hash and check_password_hash(u.password_hash, pw):
            return u
    return None


@app.route('/')
def index():
    return render_template('index.html')


@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        password = request.form.get('password')
        user = find_user_by_password_only(password)
        if user and user.role == 'admin':
            session['user_id'] = user.id
            session['role'] = 'admin'
            return redirect(url_for('admin_dashboard'))
        flash('خطأ في كلمة المرور أو الصلاحية')
    return render_template('login_admin.html')


@app.route('/staff/login', methods=['GET', 'POST'])
def staff_login():
    if request.method == 'POST':
        password = request.form.get('password')
        user = find_user_by_password_only(password)
        if user and user.role == 'staff':
            session['user_id'] = user.id
            session['role'] = 'staff'
            return redirect(url_for('staff_dashboard'))
        flash('خطأ في كلمة المرور أو الصلاحية')
    return render_template('login_staff.html')


@app.route('/teacher/select', methods=['GET', 'POST'])
def teacher_select():
    teachers = User.query.filter_by(role='teacher').all()
    classes = SchoolClass.query.all()
    if request.method == 'POST':
        teacher_id = int(request.form.get('teacher_id'))
        class_id = int(request.form.get('class_id'))
        session['teacher_id'] = teacher_id
        session['class_id'] = class_id
        session['role'] = 'teacher'
        return redirect(url_for('teacher_dashboard'))
    return render_template('teacher_select.html', teachers=teachers, classes=classes)


def current_period_for_class(class_id):
    now = datetime.now().time()
    today = datetime.today().weekday()  # 0=Monday
    schedules = Schedule.query.filter_by(class_id=class_id).all()
    for s in schedules:
        if s.day_of_week != today:
            continue
        if s.start_time <= now <= s.end_time:
            return s.period_number
    return None


@app.route('/teacher/dashboard', methods=['GET', 'POST'])
def teacher_dashboard():
    if session.get('role') != 'teacher':
        return redirect(url_for('teacher_select'))
    teacher = User.query.get(session['teacher_id'])
    class_id = session['class_id']
    assigned_class = SchoolClass.query.get(class_id)
    students = Student.query.filter_by(class_id=class_id).all()
    period = current_period_for_class(class_id)
    today = date.today()

    if request.method == 'POST':
        # save attendance for current period
        for s in students:
            key = f'status_{s.id}'
            status = request.form.get(key, 'present')
            a = Attendance(student_id=s.id, class_id=class_id, date=today, period_number=period or 0, status=status, noted_by=teacher.id)
            db.session.add(a)
            # propagate absence to other periods same day (create entries if missing)
            if status == 'absent':
                schedules = Schedule.query.filter_by(class_id=class_id).all()
                for sched in schedules:
                    existing = Attendance.query.filter_by(student_id=s.id, class_id=class_id, date=today, period_number=sched.period_number).first()
                    if not existing:
                        db.session.add(Attendance(student_id=s.id, class_id=class_id, date=today, period_number=sched.period_number, status='absent', noted_by=teacher.id))
        db.session.commit()
        # update Excel
        update_attendance_excel(today)
        flash('تم حفظ الحضور')
        return redirect(url_for('teacher_dashboard'))

    # build attendance display
    attendance = Attendance.query.filter_by(class_id=class_id, date=today).all()
    schedules = Schedule.query.filter_by(class_id=class_id).all()
    return render_template('teacher_dashboard.html', teacher=teacher, assigned_class=assigned_class, students=students, period=period, schedules=schedules, attendance=attendance)


@app.route('/staff/dashboard')
def staff_dashboard():
    if session.get('role') != 'staff':
        return redirect(url_for('staff_login'))
    staff = User.query.get(session['user_id'])
    today = date.today()
    # for simplicity show all classes' attendance for today
    classes = SchoolClass.query.all()
    stats = []
    for c in classes:
        total = Student.query.filter_by(class_id=c.id).count()
        present = Attendance.query.filter_by(class_id=c.id, date=today, status='present').count()
        absent = Attendance.query.filter_by(class_id=c.id, date=today, status='absent').count()
        stats.append({'class': c, 'total': total, 'present': present, 'absent': absent})
    return render_template('staff_dashboard.html', staff=staff, stats=stats, date=today)


@app.route('/admin/dashboard')
def admin_dashboard():
    if session.get('role') != 'admin':
        return redirect(url_for('admin_login'))
    users = User.query.all()
    classes = SchoolClass.query.all()
    subjects = Subject.query.all()
    return render_template('admin_dashboard.html', users=users, classes=classes, subjects=subjects)


@app.route('/admin/import', methods=['GET', 'POST'])
def admin_import():
    if session.get('role') != 'admin':
        return redirect(url_for('admin_login'))
    if request.method == 'POST':
        f = request.files.get('file')
        if f:
            path = os.path.join('data', f.filename)
            f.save(path)
            import_from_excel(path)
            flash('تم الاستيراد')
            return redirect(url_for('admin_dashboard'))
    return render_template('import.html')


@app.route('/export/daily_pdf')
def export_daily_pdf():
    if session.get('role') != 'staff':
        return redirect(url_for('staff_login'))
    today = date.today()
    pdf_path = export_attendance_pdf(today)
    return send_file(pdf_path, as_attachment=True)


@app.route('/export/daily_excel')
def export_daily_excel():
    if session.get('role') != 'staff':
        return redirect(url_for('staff_login'))
    today = date.today()
    path = export_attendance_excel(today)
    return send_file(path, as_attachment=True)


if __name__ == '__main__':
    app.run(debug=True)
