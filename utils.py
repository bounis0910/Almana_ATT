import os
from datetime import date
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment
from openpyxl.utils import get_column_letter
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from models import db, SchoolClass, Student, Subject, User, Attendance
import pandas as pd


def ensure_data_folder():
    if not os.path.exists('data'):
        os.makedirs('data')


def import_from_excel(path):
    # Expect sheet names: students, classes, subjects, teachers or a simple table with columns
    wb = load_workbook(path)
    sheet_names = wb.sheetnames
    from models import db
    if 'classes' in sheet_names:
        ws = wb['classes']
        for row in ws.iter_rows(min_row=2, values_only=True):
            name = row[0]
            if name:
                if not SchoolClass.query.filter_by(name=name).first():
                    db.session.add(SchoolClass(name=name))
    if 'students' in sheet_names:
        ws = wb['students']
        for row in ws.iter_rows(min_row=2, values_only=True):
            name, class_name = row[0], row[1]
            if name:
                clazz = SchoolClass.query.filter_by(name=class_name).first()
                if clazz:
                    if not Student.query.filter_by(name=name, class_id=clazz.id).first():
                        db.session.add(Student(name=name, class_id=clazz.id))
    if 'teachers' in sheet_names:
        ws = wb['teachers']
        for row in ws.iter_rows(min_row=2, values_only=True):
            name = row[0]
            if name and not User.query.filter_by(name=name, role='teacher').first():
                db.session.add(User(name=name, role='teacher'))
    if 'subjects' in sheet_names:
        ws = wb['subjects']
        for row in ws.iter_rows(min_row=2, values_only=True):
            name = row[0]
            if name and not Subject.query.filter_by(name=name).first():
                db.session.add(Subject(name=name))
    db.session.commit()


def update_attendance_excel(target_date: date):
    # create or update data/attendance_YYYY-MM-DD.xlsx
    fname = f'data/attendance_{target_date.isoformat()}.xlsx'
    if os.path.exists(fname):
        wb = load_workbook(fname)
    else:
        wb = Workbook()
        # remove default sheet if empty
        if 'Sheet' in wb.sheetnames and len(wb.sheetnames) == 1:
            wb.remove(wb['Sheet'])

    classes = SchoolClass.query.all()
    for c in classes:
        students = Student.query.filter_by(class_id=c.id).all()
        sheet_name = c.name[:31]
        if sheet_name in wb.sheetnames:
            ws = wb[sheet_name]
        else:
            ws = wb.create_sheet(sheet_name)
            # header rows
            ws.append([f'{target_date.isoformat()} - {c.name}'])
            ws.append([''] + [s.name for s in students])
        # find periods count via schedule
        from models import Schedule
        periods = Schedule.query.filter_by(class_id=c.id).order_by(Schedule.period_number).all()
        period_cols = len(periods)
        # ensure columns for periods exist
        header = ['Students'] + [f'الحصة {p.period_number}' for p in periods]
        # write rows: second row we placed student names; next rows we ensure length
        # build a map of existing attendance
        att_map = {}
        atts = Attendance.query.filter_by(class_id=c.id, date=target_date).all()
        for a in atts:
            att_map[(a.student_id, a.period_number)] = a.status

        # rebuild sheet content: top two rows then students rows
        ws.delete_rows(1, ws.max_row)
        ws.append([f'{target_date.isoformat()} - {c.name}'])
        ws.append([''] + [s.name for s in students])
        for p in periods:
            row = [f'الحصة {p.period_number}']
            for s in students:
                row.append(att_map.get((s.id, p.period_number), ''))
            ws.append(row)
        ws.sheet_view.rightToLeft = True
        # set align
        for col in ws.columns:
            for cell in col:
                cell.alignment = Alignment(horizontal='center')

    wb.save(fname)
    return fname


def export_attendance_excel(target_date: date):
    # create a copy or ensure update and return path
    path = update_attendance_excel(target_date)
    return path


def export_attendance_pdf(target_date: date):
    fname = f'data/attendance_{target_date.isoformat()}.pdf'
    classes = SchoolClass.query.all()
    doc = SimpleDocTemplate(fname, pagesize=A4)
    elems = []
    styles = getSampleStyleSheet()
    for c in classes:
        elems.append(Paragraph(c.name, styles['Heading2']))
        students = Student.query.filter_by(class_id=c.id).all()
        header = ['Student']
        from models import Schedule
        periods = Schedule.query.filter_by(class_id=c.id).order_by(Schedule.period_number).all()
        header += [f'P{p.period_number}' for p in periods]
        data = [header]
        for s in students:
            row = [s.name]
            for p in periods:
                a = Attendance.query.filter_by(student_id=s.id, class_id=c.id, date=target_date, period_number=p.period_number).first()
                row.append(a.status if a else '')
            data.append(row)
        t = Table(data)
        t.setStyle(TableStyle([('GRID', (0,0), (-1,-1), 0.5, colors.black), ('ALIGN', (0,0), (-1,-1), 'CENTER')]))
        elems.append(t)
    doc.build(elems)
    return fname
