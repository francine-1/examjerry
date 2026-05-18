# Philippine Banknote Recognition System

A Flask web application designed to help visually impaired individuals identify Philippine banknotes using AI-powered image recognition and voice feedback.

## Features

- **AI-Powered Recognition**: Uses ResNet50 deep learning model for accurate banknote denomination identification
- **Voice Feedback**: Text-to-speech announcements of recognized denominations
- **User Authentication**: Secure login system with email verification
- **Role-Based Access Control**: Three roles (user, admin, superadmin) with different permissions
- **Audit Logging**: Comprehensive tracking of all system events
- **Data Encryption**: AES-256-CBC encryption for sensitive user data
- **Password Security**: SHA-512 hashing with username-based salting
- **Admin Dashboard**: Analytics, user management, and scan log monitoring
- **Responsive Design**: Accessible interface with dark/light mode toggle
- **Camera Support**: Direct camera capture for mobile devices

## Project Structure

```
SIRJERRYFINALEXAM/
├── datasets/                  # Raw training images
│   ├── 20/
│   ├── 50/
│   ├── 100/
│   ├── 200/
│   ├── 500/
│   └── 1000/
├── preprocess/                # Preprocessed images
│   ├── gaussian_blur/
│   ├── lab_conversion/
│   ├── clahe/
│   └── sharpen(final_result)/
├── app/                       # Flask application
│   ├── app.py               # Main application file
│   ├── ml_models/           # Trained model files
│   │   ├── ResNet50_best.keras
│   │   └── class_indices.json
│   ├── static/
│   │   ├── uploads/         # User-uploaded images
│   │   └── css/
│   │       └── style.css
│   ├── templates/           # HTML templates
│   │   ├── base.html
│   │   ├── index.html
│   │   ├── login.html
│   │   ├── register.html
│   │   ├── verify_email.html
│   │   ├── forgot_password.html
│   │   ├── reset_password.html
│   │   ├── user_dashboard.html
│   │   ├── admin_dashboard.html
│   │   ├── 404.html
│   │   ├── 500.html
│   │   ├── 403.html
│   │   └── 413.html
│   ├── banknote.sql         # Database schema
│   ├── requirements.txt     # Python dependencies
│   └── .env.example         # Environment variables template
├── generate_keys.py         # Key generation utility
├── preprocess.py            # Image preprocessing pipeline
└── trainmodel.py            # Model training script
```

## Prerequisites

- Python 3.11 or higher
- MySQL 5.7 or higher
- pip (Python package manager)

## Installation

### 1. Clone or Download the Project

```bash
cd SIRJERRYFINALEXAM
```

### 2. Create Virtual Environment

```bash
python -m venv venv
```

**Windows:**
```bash
venv\Scripts\activate
```

**Linux/Mac:**
```bash
source venv/bin/activate
```

### 3. Install Dependencies

```bash
cd app
pip install -r requirements.txt
```

### 4. Generate Encryption Keys

Run the key generation script to create secure keys:

```bash
cd ..
python generate_keys.py
```

This will output three keys:
- `AES_KEY` (32 bytes, base64-encoded)
- `AES_IV` (16 bytes, base64-encoded)
- `SECRET_KEY` (64 hex characters)

### 5. Configure Environment Variables

Copy the example environment file:

```bash
cd app
copy .env.example .env
```

Edit `.env` and fill in the required values:

```env
SECRET_KEY=your-generated-secret-key-here
DATABASE_URI=mysql+pymysql://username:password@localhost/banknote_db
AES_KEY=your-generated-aes-key-here
AES_IV=your-generated-aes-iv-here
SMTP_SERVER=smtp.gmail.com
SMTP_PORT=587
SMTP_USE_TLS=True
SMTP_USERNAME=your-gmail@gmail.com
SMTP_PASSWORD=your-app-password
ADMIN_EMAIL=your-gmail@gmail.com
```

**Important Notes:**
- For Gmail, you need to use an App Password, not your regular password
- Enable 2-factor authentication on your Gmail account
- Generate an App Password at: https://myaccount.google.com/apppasswords

### 6. Setup MySQL Database

Create a MySQL database:

```sql
CREATE DATABASE banknote_db;
```

The application will automatically create the required tables on first run.

### 7. Verify Model Files

Ensure the trained model files are in `app/ml_models/`:
- `ResNet50_best.keras`
- `class_indices.json`

If you need to train the model, run:
```bash
python trainmodel.py
```

## Running the Application

### Start the Flask Server

```bash
cd app
python app.py
```

The application will start on `http://localhost:5000`

### First Run

On the first run, the application will:
1. Create database tables from `banknote.sql`
2. Load the ML model
3. Create a default superadmin account

**Default Superadmin Credentials:**
- Username: `admin`
- Password: `Admin@12345`

**Important:** Change the default password immediately after first login!

## Usage

### For Regular Users

1. **Register**: Create an account with email verification
2. **Login**: Access the user dashboard
3. **Scan Banknote**: 
   - Upload an image or use camera capture
   - Click "Scan Banknote"
   - Hear the denomination announced
   - View confidence percentage
4. **View History**: See your recent scan history

### For Admins

1. **Login** with admin credentials
2. **Access Admin Dashboard**
3. **View Statistics**: Total users, scans, and analytics
4. **Manage Users**: View and delete regular users
5. **View Logs**: Monitor scan logs and audit trails
6. **View Charts**: Visual analytics of scan data

### For Superadmins

All admin privileges plus:
- **Add Admins**: Create new admin accounts
- **Delete Admins**: Remove admin accounts
- **Full Audit Access**: View all system events
- **Complete User Management**: Manage all user types

## API Endpoints

### Public Routes
- `GET /` - Landing page
- `GET /login` - Login page
- `POST /login` - Login submission
- `GET /register` - Registration page
- `POST /register` - Registration submission
- `GET /verify-email` - Email verification page
- `POST /verify-email` - OTP verification
- `POST /resend-otp` - Resend verification code
- `GET /forgot-password` - Forgot password page
- `POST /forgot-password` - Request reset code
- `GET /reset-password` - Reset password page
- `POST /reset-password` - Submit new password

### User Routes (Login Required)
- `GET /user-dashboard` - User dashboard
- `GET /user-dashboard/history` - Scan history (JSON)
- `POST /scan` - Scan banknote image
- `POST /logout` - Logout

### Admin Routes (Admin/Superadmin Required)
- `GET /admin-dashboard` - Admin dashboard
- `GET /admin-dashboard/stats` - Dashboard statistics (JSON)
- `GET /admin-dashboard/charts` - Chart data (JSON)
- `GET /admin/users` - Users list (JSON)
- `GET /admin/logs` - Scan/audit logs (JSON)
- `POST /admin/delete-user/<id>` - Delete user
- `POST /logout` - Logout

### Superadmin Routes (Superadmin Only)
- `POST /admin/add-admin` - Add new admin
- `POST /admin/delete-admin/<id>` - Delete admin

## Security Features

- **AES-256-CBC Encryption**: All PII (email, full name) encrypted at rest
- **SHA-512 Password Hashing**: Username-salted password hashes
- **Email Verification**: OTP-based email verification
- **Role-Based Access Control**: Three-tier permission system
- **Audit Logging**: Comprehensive event tracking
- **CSRF Protection**: Built-in Flask CSRF protection
- **Secure File Upload**: File type and size validation
- **SQL Injection Prevention**: SQLAlchemy ORM with parameterized queries

## Accessibility Features

- **ARIA Labels**: All form elements have proper ARIA labels
- **Keyboard Navigation**: Full keyboard support for all interactions
- **Screen Reader Support**: Semantic HTML and ARIA roles
- **High Contrast Mode**: Support for high contrast preferences
- **Reduced Motion**: Respects user's motion preferences
- **Skip to Content**: Skip link for keyboard users
- **Voice Feedback**: Text-to-speech announcements for scan results
- **Focus Indicators**: Clear focus states for keyboard navigation

## Troubleshooting

### Database Connection Error

If you get a database connection error:
1. Verify MySQL is running
2. Check DATABASE_URI in `.env`
3. Ensure the database exists
4. Verify MySQL credentials

### Email Not Sending

If OTP emails are not sent:
1. Verify SMTP credentials in `.env`
2. For Gmail, use an App Password (not regular password)
3. Check if SMTP port (587) is blocked by firewall
4. Verify SMTP_USE_TLS is set to True

### Model Loading Error

If the model fails to load:
1. Verify `ResNet50_best.keras` exists in `app/ml_models/`
2. Verify `class_indices.json` exists in `app/ml_models/`
3. Check TensorFlow installation: `pip show tensorflow`

### File Upload Error

If file uploads fail:
1. Verify file size is under 5MB
2. Check file format (JPG, JPEG, PNG only)
3. Ensure `static/uploads/` directory exists and is writable

## Development

### Running in Debug Mode

The application runs in debug mode by default. To disable debug mode:

```python
# In app.py, change:
app.run(debug=True, host='0.0.0.0', port=5000)

# To:
app.run(debug=False, host='0.0.0.0', port=5000)
```

### Adding New Features

1. Add routes in `app.py` under "SECTION 13: FLASK ROUTES"
2. Create corresponding HTML templates in `app/templates/`
3. Add CSS styles in `app/static/css/style.css`
4. Update database schema in `app/banknote.sql` if needed

### Training the Model

To retrain the ML model with new data:

```bash
python trainmodel.py
```

Ensure your training data is organized in `datasets/` folder by denomination.

## License

This project is created for educational purposes for the Final Requirement - SIRJERRYFINALEXAM.

## Support

For issues or questions, please contact the development team.

## Acknowledgments

- Flask web framework
- TensorFlow/Keras for ML model
- gTTS for text-to-speech
- Bootstrap for responsive design
- DataTables for data tables
- Chart.js for visualizations
