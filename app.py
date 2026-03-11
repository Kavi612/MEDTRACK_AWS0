from flask import Flask, render_template, request, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from flask_bcrypt import Bcrypt
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
import logging
from datetime import datetime

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your_secret_key_here'  # Change this to a random secret key
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///medtrack.db'
db = SQLAlchemy(app)
bcrypt = Bcrypt(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'

# Configure logging
logging.basicConfig(filename='app.log', level=logging.INFO, format='%(asctime)s - %(message)s')

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(60), nullable=False)
    role = db.Column(db.String(20), nullable=False)  # Patient, Doctor, Admin
    specialization = db.Column(db.String(100))  # For doctors only
    rating = db.Column(db.Float, default=4.5)  # For doctors only

class Appointment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    doctor_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    date = db.Column(db.DateTime, nullable=False)
    symptoms = db.Column(db.Text)  # Made optional
    priority = db.Column(db.String(20), default='Normal')  # Normal, Urgent, Emergency
    status = db.Column(db.String(20), default='Pending')  # Pending, Confirmed, Completed

    patient = db.relationship('User', foreign_keys=[patient_id])
    doctor = db.relationship('User', foreign_keys=[doctor_id])

class Diagnosis(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    appointment_id = db.Column(db.Integer, db.ForeignKey('appointment.id'), nullable=False)
    diagnosis = db.Column(db.Text, nullable=False)
    medication = db.Column(db.Text)  # Medication, Dosage, and Duration

    appointment = db.relationship('Appointment', backref='diagnoses')

@app.route('/')
def home():
    return redirect(url_for('login'))

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        password = bcrypt.generate_password_hash(request.form['password']).decode('utf-8')
        role = request.form['role']
        user = User(name=name, email=email, password=password, role=role)
        db.session.add(user)
        db.session.commit()
        flash('Account created successfully!', 'success')
        return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        user = User.query.filter_by(email=email).first()
        if user and bcrypt.check_password_hash(user.password, password):
            login_user(user)
            if user.role == 'Doctor':
                return redirect(url_for('doctor_dashboard'))
            elif user.role == 'Patient':
                return redirect(url_for('patient_dashboard'))
            else:
                return redirect(url_for('admin_dashboard'))
        else:
            flash('Login unsuccessful. Please check email and password', 'danger')
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('home'))

@app.route('/patient_dashboard')
@login_required
def patient_dashboard():
    if current_user.role != 'Patient':
        return redirect(url_for('home'))
    appointments = Appointment.query.filter_by(patient_id=current_user.id).all()
    return render_template('patient_dashboard.html', appointments=appointments)

@app.route('/book_appointment', methods=['GET', 'POST'])
@login_required
def book_appointment():
    if current_user.role != 'Patient':
        return redirect(url_for('home'))

    doctors = User.query.filter_by(role='Doctor').all()

    # Get unique specializations
    specializations = list(set(doctor.specialization for doctor in doctors if doctor.specialization))

    # Get booked slots for time slot filtering
    booked_slots = {}
    for doctor in doctors:
        doctor_appointments = Appointment.query.filter_by(doctor_id=doctor.id).all()
        booked_slots[str(doctor.id)] = [apt.date.strftime('%Y-%m-%d %H:%M') for apt in doctor_appointments]

    if request.method == 'POST':
        # debug form contents
        print('DEBUG form keys:', request.form.keys())
        print('DEBUG form data:', request.form)
        
        doctor_id = request.form['doctor_id']
        date_input = request.form['date']
        symptoms = request.form.get('symptoms', '')  # Made optional
        priority = request.form.get('priority', 'Normal')

        # the frontend now uses a single datetime-local input which returns a
        # string like "2026-03-10T14:30". We can parse that directly instead of
        # expecting a separate time_slot field.
        try:
            date = datetime.strptime(date_input, '%Y-%m-%dT%H:%M')
        except ValueError:
            # fall back to previous behaviour if somehow both date and time are
            # posted separately (legacy support)
            time_str = request.form.get('time_slot', '')
            date_str = date_input
            date_str_full = f"{date_str} {time_str}"
            date = datetime.strptime(date_str_full, '%Y-%m-%d %H:%M')

        appointment = Appointment(
            patient_id=current_user.id,
            doctor_id=doctor_id,
            date=date,
            symptoms=symptoms,  # Now optional
            priority=priority
        )
        db.session.add(appointment)
        db.session.commit()
        flash('Appointment booked successfully!', 'success')
        return redirect(url_for('appointment_confirmation', appointment_id=appointment.id))

    min_date = datetime.now().date()
    return render_template('book_appointment.html',
                         doctors=doctors,
                         specializations=specializations,
                         min_date=min_date,
                         booked_slots=booked_slots)

@app.route('/appointment_confirmation/<int:appointment_id>')
@login_required
def appointment_confirmation(appointment_id):
    if current_user.role != 'Patient':
        return redirect(url_for('home'))
    appointment = Appointment.query.get_or_404(appointment_id)
    # Ensure the appointment belongs to the current user
    if appointment.patient_id != current_user.id:
        return redirect(url_for('home'))
    return render_template('appointment_confirmation.html', appointment=appointment)

# ---------------------- new patient pages ----------------------
@app.route('/update_profile', methods=['GET','POST'])
@login_required
def update_profile():
    # allow both patients and doctors to update
    if current_user.role not in ('Patient','Doctor'):
        return redirect(url_for('home'))
    if request.method == 'POST':
        current_user.name = request.form['name']
        current_user.email = request.form['email']
        pwd = request.form.get('password')
        if pwd:
            current_user.password = bcrypt.generate_password_hash(pwd).decode('utf-8')
        db.session.commit()
        flash('Profile updated successfully', 'success')
        if current_user.role == 'Patient':
            return redirect(url_for('patient_dashboard'))
        else:
            return redirect(url_for('doctor_dashboard'))
    return render_template('update_profile.html')

@app.route('/doctor_records')
@login_required
def doctor_records():
    if current_user.role != 'Doctor':
        return redirect(url_for('home'))
    records = Diagnosis.query.join(Appointment).filter(Appointment.doctor_id == current_user.id).all()
    return render_template('doctor_records.html', records=records)

@app.route('/view_records')
@login_required
def view_records():
    if current_user.role != 'Patient':
        return redirect(url_for('home'))
    records = Diagnosis.query.join(Appointment).filter(Appointment.patient_id == current_user.id).all()
    return render_template('view_records.html', records=records)

@app.route('/medications')
@login_required
def medications():
    if current_user.role != 'Patient':
        return redirect(url_for('home'))
    meds = Diagnosis.query.join(Appointment).filter(Appointment.patient_id == current_user.id).all()
    return render_template('medications.html', meds=meds)
@app.route('/doctor_dashboard')
@login_required
def doctor_dashboard():

    if current_user.role != 'Doctor':
        return redirect(url_for('home'))

    # Base query
    query = Appointment.query.filter_by(doctor_id=current_user.id)

    # ---------------- Filters ----------------
    search = request.args.get('search')
    priority_filter = request.args.get('priority')
    status_filter = request.args.get('status')
    selected_id = request.args.get('appointment_id')

    # Search by patient name
    if search:
        query = query.join(User, Appointment.patient_id == User.id)\
                     .filter(User.name.ilike(f"%{search}%"))

    # Filter by priority
    if priority_filter:
        query = query.filter(Appointment.priority == priority_filter)

    # Filter by status
    if status_filter:
        query = query.filter(Appointment.status == status_filter)

    # Get appointments
    appointments = query.order_by(Appointment.date.asc()).all()

    # ---------------- Dashboard Stats ----------------
    today_date = datetime.now().date()

    total_appointments_today = Appointment.query.filter(
        Appointment.doctor_id == current_user.id,
        db.func.date(Appointment.date) == today_date
    ).count()

    pending_reports = Appointment.query.filter(
        Appointment.doctor_id == current_user.id,
        Appointment.status == 'Pending'
    ).count()

    urgent_cases = Appointment.query.filter(
        Appointment.doctor_id == current_user.id,
        Appointment.priority.in_(['Urgent', 'Emergency'])
    ).count()

    # ---------------- Selected Appointment ----------------
    selected_appointment = None

    if selected_id:
        selected_appointment = Appointment.query.get(selected_id)

        if selected_appointment and selected_appointment.doctor_id != current_user.id:
            selected_appointment = None

    # ---------------- Render Page ----------------
    return render_template(
        'doctor_dashboard.html',
        appointments=appointments,
        total_appointments_today=total_appointments_today,
        pending_reports=pending_reports,
        urgent_cases=urgent_cases,
        selected_appointment=selected_appointment,
        search_value=search or "",
        priority_value=priority_filter or "",
        status_value=status_filter or ""
    )
@app.route('/submit_diagnosis/<int:appointment_id>', methods=['GET', 'POST'])
@login_required
def submit_diagnosis(appointment_id):
    if current_user.role != 'Doctor':
        return redirect(url_for('home'))
    
    appointment = Appointment.query.get_or_404(appointment_id)
    
    if request.method == 'POST':
        diagnosis_text = request.form['diagnosis']
        medication = request.form['medication']
        
        new_diag = Diagnosis(appointment_id=appointment_id, diagnosis=diagnosis_text, medication=medication)
        
        # Update status so it moves to "Completed" on the dashboard
        appointment.status = 'Completed'
        
        db.session.add(new_diag)
        db.session.commit()
        flash('Diagnosis submitted successfully!', 'success')
        return redirect(url_for('doctor_dashboard'))
    
    return render_template('submit_diagnosis.html', appointment=appointment)

@app.route('/admin_dashboard')
@login_required
def admin_dashboard():
    if current_user.role != 'Admin':
        return redirect(url_for('home'))
    return render_template('admin_dashboard.html')

if __name__ == '__main__':
    print("Starting MEDTRACK application...")
    print("Flask app is running on http://127.0.0.1:5000")
    app.run(debug=False, host='0.0.0.0', port=5000, use_reloader=False, use_debugger=False)