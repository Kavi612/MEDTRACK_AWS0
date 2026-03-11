from app import app, db, User, Appointment
from flask_bcrypt import Bcrypt
import os

# Initialize bcrypt
bcrypt = Bcrypt(app)

def update_database():
    with app.app_context():
        # Drop all tables and recreate them
        db.drop_all()
        db.create_all()

        # Create admin user
        admin_password = bcrypt.generate_password_hash('admin123').decode('utf-8')
        admin = User(
            name='Admin User',
            email='admin@medtrack.com',
            password=admin_password,
            role='Admin'
        )
        db.session.add(admin)

        # Create sample doctors with specializations and ratings
        doctors_data = [
            {
                'name': 'Dr. Sarah Johnson',
                'email': 'sarah.johnson@medtrack.com',
                'specialization': 'Cardiology',
                'rating': 4.8
            },
            {
                'name': 'Dr. Michael Chen',
                'email': 'michael.chen@medtrack.com',
                'specialization': 'Neurology',
                'rating': 4.7
            },
            {
                'name': 'Dr. Emily Davis',
                'email': 'emily.davis@medtrack.com',
                'specialization': 'Orthopedics',
                'rating': 4.9
            },
            {
                'name': 'Dr. Robert Wilson',
                'email': 'robert.wilson@medtrack.com',
                'specialization': 'Pediatrics',
                'rating': 4.6
            },
            {
                'name': 'Dr. Lisa Brown',
                'email': 'lisa.brown@medtrack.com',
                'specialization': 'Dermatology',
                'rating': 4.5
            }
        ]

        for doctor_data in doctors_data:
            hashed_password = bcrypt.generate_password_hash('doctor123').decode('utf-8')
            doctor = User(
                name=doctor_data['name'],
                email=doctor_data['email'],
                password=hashed_password,
                role='Doctor',
                specialization=doctor_data['specialization'],
                rating=doctor_data['rating']
            )
            db.session.add(doctor)

        # Create sample patient
        patient_password = bcrypt.generate_password_hash('patient123').decode('utf-8')
        patient = User(
            name='John Doe',
            email='patient@test.com',
            password=patient_password,
            role='Patient'
        )
        db.session.add(patient)

        db.session.commit()
        print("Database recreated successfully with new schema and sample data!")
        print("Login credentials:")
        print("Admin: admin@medtrack.com / admin123")
        print("Doctor: [doctor email] / doctor123")
        print("Patient: patient@test.com / patient123")

if __name__ == '__main__':
    update_database()