#!/usr/bin/env python3
"""
Philippine Banknote Recognition System - Flask Web Application
Main application file containing all logic for the web application
"""

# ─── SECTION 1: IMPORTS ──
import os
import base64
import hashlib
import secrets
import json
import tempfile
import uuid
from datetime import datetime, timedelta
from io import BytesIO

from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, session, abort
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash
from werkzeug.utils import secure_filename
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

import tensorflow as tf
from tensorflow.keras.models import load_model
from PIL import Image
import numpy as np
from gtts import gTTS
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad, unpad

# ─── SECTION 2: ENVIRONMENT & CONFIGURATION ──
from dotenv import load_dotenv
load_dotenv()

BASE_DIR = os.path.abspath(os.path.dirname(__file__))

SECRET_KEY = os.environ.get("SECRET_KEY")
if not SECRET_KEY:
    raise ValueError("SECRET_KEY environment variable is not set")

DATABASE_URI = os.environ.get("DATABASE_URI")
if not DATABASE_URI:
    raise ValueError("DATABASE_URI environment variable is not set")

AES_KEY = base64.b64decode(os.environ.get("AES_KEY"))
if len(AES_KEY) != 32:
    raise ValueError("AES_KEY must be 32 bytes (base64-encoded)")

AES_IV = base64.b64decode(os.environ.get("AES_IV"))
if len(AES_IV) != 16:
    raise ValueError("AES_IV must be 16 bytes (base64-encoded)")

# Email / SMTP Configuration
SMTP_SERVER = os.environ.get("SMTP_SERVER", "smtp.gmail.com")
SMTP_PORT = int(os.environ.get("SMTP_PORT", 587))
SMTP_USE_TLS = os.environ.get("SMTP_USE_TLS", "True") == "True"
SMTP_USERNAME = os.environ.get("SMTP_USERNAME", "francine.valdez022@gmail.com")
SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD", "gonz zgir mjpg ylki")
ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", SMTP_USERNAME)

# Upload folder
UPLOAD_FOLDER = os.path.join(BASE_DIR, "static", "uploads")
ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png"}
MAX_CONTENT_LENGTH = 5 * 1024 * 1024  # 5 MB

# ─── SECTION 3: FLASK APP INIT ──
app = Flask(__name__)
app.config['SECRET_KEY'] = SECRET_KEY
app.config['SQLALCHEMY_DATABASE_URI'] = DATABASE_URI
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = MAX_CONTENT_LENGTH

# Ensure upload folder exists
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# Initialize extensions
db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'
login_manager.login_message = 'Please log in to access this page.'

# ─── SECTION 4: AES ENCRYPTION HELPERS ──
def encrypt(plaintext: str) -> str:
    """Encrypt plaintext using AES-256-CBC with PKCS7 padding."""
    cipher = AES.new(AES_KEY, AES.MODE_CBC, AES_IV)
    padded_data = pad(plaintext.encode('utf-8'), AES.block_size)
    ciphertext = cipher.encrypt(padded_data)
    return base64.b64encode(ciphertext).decode('utf-8')

def decrypt(ciphertext: str) -> str:
    """Decrypt ciphertext using AES-256-CBC with PKCS7 padding."""
    cipher = AES.new(AES_KEY, AES.MODE_CBC, AES_IV)
    ciphertext_bytes = base64.b64decode(ciphertext)
    padded_plaintext = cipher.decrypt(ciphertext_bytes)
    plaintext = unpad(padded_plaintext, AES.block_size)
    return plaintext.decode('utf-8')

# ─── SECTION 5: PASSWORD HASHING HELPERS ──
def hash_password(username: str, password: str) -> str:
    """Hash password using SHA-512 with username as salt."""
    return hashlib.sha512((username + password).encode()).hexdigest()

def verify_password(username: str, password: str, stored_hash: str) -> bool:
    """Verify password against stored hash."""
    return hash_password(username, password) == stored_hash

# ─── SECTION 6: KEY GENERATION HELPER ──
def generate_keys():
    """Generate new AES keys and secret key."""
    aes_key = base64.b64encode(os.urandom(32)).decode()
    aes_iv = base64.b64encode(os.urandom(16)).decode()
    secret_key = os.urandom(32).hex()
    
    print("=" * 70)
    print("GENERATED KEYS FOR PHILIPPINE BANKNOTE RECOGNITION SYSTEM")
    print("=" * 70)
    print()
    print("Add these to your .env file:")
    print()
    print(f"AES_KEY={aes_key}")
    print(f"AES_IV={aes_iv}")
    print(f"SECRET_KEY={secret_key}")
    print()
    print("=" * 70)

# ─── SECTION 7: DATABASE MODELS ──
class User(UserMixin, db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email_enc = db.Column(db.Text, nullable=False)
    password_hash = db.Column(db.String(128), nullable=False)
    first_name_enc = db.Column(db.Text)
    last_name_enc = db.Column(db.Text)
    role = db.Column(db.String(20), nullable=False, default='user')
    is_verified = db.Column(db.Boolean, nullable=False, default=False)
    otp_code = db.Column(db.String(6))
    otp_expires = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_login = db.Column(db.DateTime)
    
    @property
    def email(self):
        return decrypt(self.email_enc)
    
    @property
    def first_name(self):
        return decrypt(self.first_name_enc) if self.first_name_enc else None
    
    @property
    def last_name(self):
        return decrypt(self.last_name_enc) if self.last_name_enc else None
    
    @property
    def full_name(self):
        fn = self.first_name or ''
        ln = self.last_name or ''
        return f"{fn} {ln}".strip() or None
    
    def get_email(self):
        return decrypt(self.email_enc)
    
    def get_first_name(self):
        return decrypt(self.first_name_enc) if self.first_name_enc else None
    
    def get_last_name(self):
        return decrypt(self.last_name_enc) if self.last_name_enc else None
    
    def get_full_name(self):
        fn = self.get_first_name() or ''
        ln = self.get_last_name() or ''
        return f"{fn} {ln}".strip() or None

class ScanLog(db.Model):
    __tablename__ = 'scan_logs'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    image_filename_enc = db.Column(db.Text, nullable=False)
    predicted_denom_enc = db.Column(db.Text, nullable=False)
    confidence_enc = db.Column(db.Text, nullable=False)
    audio_filename_enc = db.Column(db.Text)
    scanned_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    user = db.relationship('User', backref=db.backref('scan_logs', lazy=True, cascade='all, delete-orphan'))
    
    @property
    def image_filename(self):
        return decrypt(self.image_filename_enc)
    
    @property
    def predicted_denom(self):
        return decrypt(self.predicted_denom_enc)
    
    @property
    def confidence(self):
        return float(decrypt(self.confidence_enc))
    
    @property
    def audio_filename(self):
        return decrypt(self.audio_filename_enc) if self.audio_filename_enc else None

class AuditLog(db.Model):
    __tablename__ = 'audit_logs'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='SET NULL'))
    event_type_enc = db.Column(db.Text, nullable=False)
    detail_enc = db.Column(db.Text)
    ip_address_enc = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    user = db.relationship('User', backref=db.backref('audit_logs', lazy=True))
    
    @property
    def event_type(self):
        return decrypt(self.event_type_enc)
    
    @property
    def detail(self):
        return decrypt(self.detail_enc) if self.detail_enc else None
    
    @property
    def ip_address(self):
        return decrypt(self.ip_address_enc) if self.ip_address_enc else None

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

def db_init():
    """Initialize database and run migrations to ensure correct schema."""
    from sqlalchemy import inspect, text

    inspector = inspect(db.engine)

    # ── 1. Create tables from SQL file if they don't exist yet ──────────────
    if not inspector.has_table('users'):
        sql_file = os.path.join(BASE_DIR, 'banknote.sql')
        if os.path.exists(sql_file):
            with open(sql_file, 'r', encoding='utf-8') as f:
                sql_content = f.read()

            with db.engine.connect() as conn:
                statements = [s.strip() for s in sql_content.split(';') if s.strip()]
                for statement in statements:
                    if statement and not statement.startswith('--'):
                        try:
                            conn.execute(text(statement))
                            conn.commit()
                        except Exception as e:
                            print(f"Error executing SQL: {e}")
                            conn.rollback()

            create_default_superadmin()
            print("Database initialized successfully.")
        else:
            # Fall back to SQLAlchemy model-based creation
            db.create_all()
            create_default_superadmin()
            print("Database tables created via SQLAlchemy (banknote.sql not found).")
    else:
        # ── 2. Migration: rename old plain columns → _enc columns ──────────
        #    This fixes the OperationalError when the DB was created with an
        #    older schema that used non-encrypted column names.
        _migrate_scan_logs(inspector)
        _migrate_audit_logs(inspector)
        _migrate_users_fullname(inspector)
        print("Database tables already exist — migration check complete.")


def _get_column_names(inspector, table):
    return [c['name'] for c in inspector.get_columns(table)]


def _migrate_scan_logs(inspector):
    """Rename legacy plain columns in scan_logs to their _enc equivalents."""
    from sqlalchemy import text

    if not inspector.has_table('scan_logs'):
        return

    cols = _get_column_names(inspector, 'scan_logs')
    renames = [
        ('image_filename', 'image_filename_enc'),
        ('predicted_denom', 'predicted_denom_enc'),
        ('confidence',      'confidence_enc'),
        ('audio_filename',  'audio_filename_enc'),
    ]

    with db.engine.connect() as conn:
        for old, new in renames:
            if old in cols and new not in cols:
                try:
                    # MySQL syntax: CHANGE COLUMN old new <same definition>
                    conn.execute(text(
                        f"ALTER TABLE scan_logs CHANGE COLUMN `{old}` `{new}` TEXT"
                    ))
                    conn.commit()
                    print(f"  Migrated scan_logs.{old} → {new}")
                except Exception as e:
                    print(f"  Migration warning (scan_logs.{old}): {e}")
                    conn.rollback()
        # Add missing _enc columns that may not exist at all
        for _, new in renames:
            cols = _get_column_names(inspector, 'scan_logs')  # refresh
            if new not in cols:
                nullable = "NULL" if new == 'audio_filename_enc' else "NOT NULL DEFAULT ''"
                try:
                    conn.execute(text(
                        f"ALTER TABLE scan_logs ADD COLUMN `{new}` TEXT {nullable}"
                    ))
                    conn.commit()
                    print(f"  Added missing column scan_logs.{new}")
                except Exception as e:
                    print(f"  Migration warning adding {new}: {e}")
                    conn.rollback()


def _migrate_users_fullname(inspector):
    """Migrate full_name_enc → first_name_enc + last_name_enc in users table."""
    from sqlalchemy import text

    if not inspector.has_table('users'):
        return

    cols = _get_column_names(inspector, 'users')

    with db.engine.connect() as conn:
        # Add first_name_enc if missing
        if 'first_name_enc' not in cols:
            try:
                conn.execute(text("ALTER TABLE users ADD COLUMN `first_name_enc` TEXT NULL"))
                conn.commit()
                print("  Added column users.first_name_enc")
            except Exception as e:
                print(f"  Migration warning (first_name_enc): {e}")
                conn.rollback()

        # Add last_name_enc if missing
        if 'last_name_enc' not in cols:
            try:
                conn.execute(text("ALTER TABLE users ADD COLUMN `last_name_enc` TEXT NULL"))
                conn.commit()
                print("  Added column users.last_name_enc")
            except Exception as e:
                print(f"  Migration warning (last_name_enc): {e}")
                conn.rollback()

        # Copy full_name_enc → first_name_enc where first_name_enc is still NULL
        if 'full_name_enc' in cols:
            try:
                conn.execute(text(
                    "UPDATE users SET first_name_enc = full_name_enc "
                    "WHERE first_name_enc IS NULL AND full_name_enc IS NOT NULL"
                ))
                conn.commit()
                print("  Migrated full_name_enc → first_name_enc")
            except Exception as e:
                print(f"  Migration warning (copy full_name): {e}")
                conn.rollback()


def _migrate_audit_logs(inspector):
    """Rename legacy plain columns in audit_logs to their _enc equivalents."""
    from sqlalchemy import text

    if not inspector.has_table('audit_logs'):
        return

    cols = _get_column_names(inspector, 'audit_logs')
    renames = [
        ('event_type',  'event_type_enc'),
        ('detail',      'detail_enc'),
        ('ip_address',  'ip_address_enc'),
    ]

    with db.engine.connect() as conn:
        for old, new in renames:
            if old in cols and new not in cols:
                try:
                    conn.execute(text(
                        f"ALTER TABLE audit_logs CHANGE COLUMN `{old}` `{new}` TEXT"
                    ))
                    conn.commit()
                    print(f"  Migrated audit_logs.{old} → {new}")
                except Exception as e:
                    print(f"  Migration warning (audit_logs.{old}): {e}")
                    conn.rollback()
        for _, new in renames:
            cols = _get_column_names(inspector, 'audit_logs')
            if new not in cols:
                try:
                    conn.execute(text(
                        f"ALTER TABLE audit_logs ADD COLUMN `{new}` TEXT NULL"
                    ))
                    conn.commit()
                    print(f"  Added missing column audit_logs.{new}")
                except Exception as e:
                    print(f"  Migration warning adding {new}: {e}")
                    conn.rollback()

def create_default_superadmin():
    """Create default superadmin account (admin / admin123) with encrypted fields."""
    from sqlalchemy import text
    
    # Check if admin exists
    result = db.session.execute(text("SELECT COUNT(*) FROM users WHERE username = 'admin'")).scalar()
    
    if result == 0:
        # Hash password: admin + admin123
        password_hash = hash_password('admin', 'admin123')
        
        # Encrypt sensitive fields
        email_enc = encrypt('admin@banknote-system.local')
        first_name_enc = encrypt('System')
        last_name_enc = encrypt('Administrator')
        
        # Insert superadmin
        db.session.execute(text("""
            INSERT INTO users (username, email_enc, password_hash, first_name_enc, last_name_enc, role, is_verified)
            VALUES ('admin', :email, :hash, :fname, :lname, 'superadmin', 1)
        """), {
            'email': email_enc,
            'hash': password_hash,
            'fname': first_name_enc,
            'lname': last_name_enc
        })
        db.session.commit()
        print("Default superadmin account created (username: admin, password: admin123)")

# ─── SECTION 8: ML MODEL LOADING ──
_model = None
_idx_to_label = None

def load_model_once():
    """Load the ResNet50 model and class indices exactly once."""
    global _model, _idx_to_label
    
    if _model is None:
        model_path = os.path.join(BASE_DIR, 'ml_models', 'ResNet50_best.keras')
        class_indices_path = os.path.join(BASE_DIR, 'ml_models', 'class_indices.json')
        
        if not os.path.exists(model_path):
            raise FileNotFoundError(f"Model file not found: {model_path}")
        if not os.path.exists(class_indices_path):
            raise FileNotFoundError(f"Class indices file not found: {class_indices_path}")
        
        _model = load_model(model_path)
        
        with open(class_indices_path, 'r') as f:
            class_indices = json.load(f)
            _idx_to_label = {v: k for k, v in class_indices.items()}
        
        print("ML model loaded successfully.")

def predict_banknote(image_path: str) -> dict:
    """Predict banknote denomination from image."""
    if _model is None:
        load_model_once()
    
    # Load and preprocess image
    img = Image.open(image_path)
    img = img.convert('RGB')
    img = img.resize((128, 128))
    img_array = np.array(img) / 255.0
    img_array = np.expand_dims(img_array, axis=0)
    
    # Predict
    predictions = _model.predict(img_array, verbose=0)
    predicted_idx = np.argmax(predictions[0])
    confidence = float(predictions[0][predicted_idx])
    
    # Map to label
    denomination = _idx_to_label.get(predicted_idx, 'Unknown')
    
    # Get all probabilities
    all_probs = {label: float(prob) for label, prob in zip(_idx_to_label.values(), predictions[0])}
    
    return {
        'denomination': denomination,
        'confidence': confidence,
        'all_probs': all_probs
    }

# ─── SECTION 9: VOICE / TTS HELPER ──
def generate_voice(denomination: str) -> str:
    """Generate voice announcement for denomination."""
    text = f"This is a Philippine {denomination} peso banknote."
    
    try:
        tts = gTTS(text=text, lang='en')
        
        # Save to temp file
        temp_dir = tempfile.gettempdir()
        audio_filename = f"{uuid.uuid4()}.mp3"
        audio_path = os.path.join(temp_dir, audio_filename)
        
        tts.save(audio_path)
        
        return audio_path
    except Exception as e:
        print(f"Error generating voice: {e}")
        return None

# ─── SECTION 10: EMAIL HELPER ──
def send_email(to_email: str, subject: str, html_body: str):
    """Send email using SMTP."""
    try:
        msg = MIMEMultipart('alternative')
        msg['Subject'] = subject
        msg['From'] = SMTP_USERNAME
        msg['To'] = to_email
        
        msg.attach(MIMEText(html_body, 'html'))
        
        with smtplib.SMTP(SMTP_SERVER, SMTP_PORT) as server:
            if SMTP_USE_TLS:
                server.starttls()
            server.login(SMTP_USERNAME, SMTP_PASSWORD)
            server.send_message(msg)
        
        print(f"Email sent to {to_email}")
    except Exception as e:
        print(f"Error sending email: {e}")
        raise

def send_verification_email(to_email: str, username: str, otp: str):
    """Send email verification OTP."""
    subject = "Verify Your Email - Philippine Banknote Recognition System"
    html_body = f"""
    <html>
    <body style="font-family: Arial, sans-serif;">
        <h2>Email Verification</h2>
        <p>Hello {username},</p>
        <p>Your verification code is: <strong>{otp}</strong></p>
        <p>This code will expire in 10 minutes.</p>
        <p>If you did not request this verification, please ignore this email.</p>
        <br>
        <p>Best regards,<br>Philippine Banknote Recognition System</p>
    </body>
    </html>
    """
    send_email(to_email, subject, html_body)

def send_otp_reset_email(to_email: str, username: str, otp: str):
    """Send password reset OTP."""
    subject = "Password Reset - Philippine Banknote Recognition System"
    html_body = f"""
    <html>
    <body style="font-family: Arial, sans-serif;">
        <h2>Password Reset</h2>
        <p>Hello {username},</p>
        <p>Your password reset code is: <strong>{otp}</strong></p>
        <p>This code will expire in 10 minutes.</p>
        <p>If you did not request this reset, please ignore this email.</p>
        <br>
        <p>Best regards,<br>Philippine Banknote Recognition System</p>
    </body>
    </html>
    """
    send_email(to_email, subject, html_body)

# ─── SECTION 11: AUDIT LOG HELPER ──
def log_event(event_type: str, detail: str = None, user_id: int = None, ip: str = None):
    """Log an event to the audit log with encryption."""
    if ip is None:
        ip = request.remote_addr if request else 'Unknown'
    
    audit_log = AuditLog(
        user_id=user_id,
        event_type_enc=encrypt(event_type),
        detail_enc=encrypt(detail) if detail else None,
        ip_address_enc=encrypt(ip)
    )
    db.session.add(audit_log)
    db.session.commit()

# ─── SECTION 12: RBAC DECORATORS ──
from functools import wraps

def role_required(*roles):
    """Decorator to require specific roles."""
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if not current_user.is_authenticated:
                return redirect(url_for('login'))
            
            if current_user.role not in roles:
                log_event('UNAUTHORIZED_ACCESS', 
                         f"User {current_user.username} attempted to access restricted resource",
                         user_id=current_user.id)
                abort(403)
            
            return f(*args, **kwargs)
        return decorated_function
    return decorator

# ─── SECTION 13: FLASK ROUTES ──

@app.route('/')
def index():
    """Landing page."""
    return render_template('index.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    """User login."""
    if current_user.is_authenticated:
        if current_user.role in ['admin', 'superadmin']:
            return redirect(url_for('admin_dashboard'))
        return redirect(url_for('user_dashboard'))
    
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        user = User.query.filter_by(username=username).first()
        
        if user and verify_password(username, password, user.password_hash):
            if not user.is_verified:
                flash('Please verify your email first.', 'warning')
                return redirect(url_for('login'))
            
            login_user(user)
            user.last_login = datetime.utcnow()
            db.session.commit()
            
            log_event('LOGIN', f'User {username} logged in', user_id=user.id)
            
            flash('Login successful!', 'success')
            
            if user.role in ['admin', 'superadmin']:
                return redirect(url_for('admin_dashboard'))
            return redirect(url_for('user_dashboard'))
        else:
            flash('Invalid username or password.', 'danger')
    
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    """User registration."""
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        first_name = request.form.get('first_name', '').strip()
        last_name = request.form.get('last_name', '').strip()
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')
        
        # Validation
        if User.query.filter_by(username=username).first():
            flash('Username already exists.', 'danger')
            return render_template('register.html')
        
        # Check email uniqueness by decrypting all emails
        all_users = User.query.all()
        for user in all_users:
            if user.get_email() == email:
                flash('Email already registered.', 'danger')
                return render_template('register.html')
        
        if password != confirm_password:
            flash('Passwords do not match.', 'danger')
            return render_template('register.html')
        
        # Hash password
        password_hash = hash_password(username, password)
        
        # Encrypt sensitive data
        email_enc = encrypt(email)
        first_name_enc = encrypt(first_name) if first_name else None
        last_name_enc = encrypt(last_name) if last_name else None
        
        # Generate OTP
        otp_code = str(secrets.randbelow(900000) + 100000)
        otp_expires = datetime.utcnow() + timedelta(minutes=10)
        
        # Create user
        user = User(
            username=username,
            email_enc=email_enc,
            password_hash=password_hash,
            first_name_enc=first_name_enc,
            last_name_enc=last_name_enc,
            otp_code=otp_code,
            otp_expires=otp_expires,
            is_verified=False
        )
        
        db.session.add(user)
        db.session.commit()
        
        # Send verification email
        send_verification_email(email, username, otp_code)
        
        # Store pending user ID in session
        session['pending_user_id'] = user.id
        
        log_event('REGISTER', f'New user registered: {username}', user_id=user.id)
        
        flash('Registration successful! Please check your email for verification code.', 'success')
        return redirect(url_for('verify_email'))
    
    return render_template('register.html')

@app.route('/verify-email', methods=['GET', 'POST'])
def verify_email():
    """Email verification with OTP."""
    if 'pending_user_id' not in session:
        flash('Please register first.', 'warning')
        return redirect(url_for('register'))
    
    user = User.query.get(session['pending_user_id'])
    if not user:
        flash('User not found. Please register again.', 'danger')
        return redirect(url_for('register'))
    
    if request.method == 'POST':
        otp = ''.join([request.form.get(f'otp{i}', '') for i in range(1, 7)])
        
        if user.otp_code == otp and user.otp_expires > datetime.utcnow():
            user.is_verified = True
            user.otp_code = None
            user.otp_expires = None
            db.session.commit()
            
            log_event('EMAIL_VERIFIED', f'User {user.username} verified email', user_id=user.id)
            
            session.pop('pending_user_id', None)
            
            flash('Email verified successfully! You can now login.', 'success')
            return redirect(url_for('login'))
        else:
            flash('Invalid or expired verification code.', 'danger')
    
    return render_template('verify_email.html')

@app.route('/resend-otp', methods=['POST'])
def resend_otp():
    """Resend verification OTP."""
    if 'pending_user_id' not in session:
        return jsonify({'success': False, 'error': 'No pending registration'}), 400
    
    user = User.query.get(session['pending_user_id'])
    if not user:
        return jsonify({'success': False, 'error': 'User not found'}), 400
    
    # Generate new OTP
    otp_code = str(secrets.randbelow(900000) + 100000)
    otp_expires = datetime.utcnow() + timedelta(minutes=10)
    
    user.otp_code = otp_code
    user.otp_expires = otp_expires
    db.session.commit()
    
    # Send email
    send_verification_email(user.get_email(), user.username, otp_code)
    
    return jsonify({'success': True})

@app.route('/forgot-password', methods=['GET', 'POST'])
def forgot_password():
    """Forgot password - request OTP."""
    if request.method == 'POST':
        email = request.form.get('email')
        
        # Find user by email (decrypt all emails)
        user = None
        all_users = User.query.all()
        for u in all_users:
            if u.get_email() == email:
                user = u
                break
        
        # Generic response for security
        if user:
            otp_code = str(secrets.randbelow(900000) + 100000)
            otp_expires = datetime.utcnow() + timedelta(minutes=10)
            
            user.otp_code = otp_code
            user.otp_expires = otp_expires
            db.session.commit()
            
            send_otp_reset_email(email, user.username, otp_code)
            session['reset_user_id'] = user.id
            
            log_event('PASSWORD_RESET_REQUESTED', f'User {user.username} requested password reset', user_id=user.id)
        
        flash('If your email is registered, you will receive a reset code.', 'info')
        return redirect(url_for('reset_password'))
    
    return render_template('forgot_password.html')

@app.route('/reset-password', methods=['GET', 'POST'])
def reset_password():
    """Reset password with OTP."""
    if 'reset_user_id' not in session:
        flash('Please request a password reset first.', 'warning')
        return redirect(url_for('forgot_password'))
    
    user = User.query.get(session['reset_user_id'])
    if not user:
        flash('User not found. Please request a password reset again.', 'danger')
        return redirect(url_for('forgot_password'))
    
    if request.method == 'POST':
        otp = ''.join([request.form.get(f'otp{i}', '') for i in range(1, 7)])
        new_password = request.form.get('new_password')
        confirm_password = request.form.get('confirm_new_password')
        
        # Validate OTP
        if user.otp_code != otp or user.otp_expires <= datetime.utcnow():
            flash('Invalid or expired reset code.', 'danger')
            return render_template('reset_password.html')
        
        # Validate password
        if new_password != confirm_password:
            flash('Passwords do not match.', 'danger')
            return render_template('reset_password.html')
        
        if len(new_password) < 8:
            flash('Password must be at least 8 characters.', 'danger')
            return render_template('reset_password.html')
        
        # Update password
        user.password_hash = hash_password(user.username, new_password)
        user.otp_code = None
        user.otp_expires = None
        db.session.commit()
        
        session.pop('reset_user_id', None)
        
        log_event('PASSWORD_RESET_SUCCESS', f'User {user.username} reset password', user_id=user.id)
        
        flash('Password reset successful! You can now login with your new password.', 'success')
        return redirect(url_for('login'))
    
    return render_template('reset_password.html')

@app.route('/user-dashboard')
@login_required
def user_dashboard():
    """User dashboard for banknote scanning."""
    if current_user.role in ['admin', 'superadmin']:
        return redirect(url_for('admin_dashboard'))
    return render_template('user_dashboard.html')

@app.route('/user-dashboard/history')
@login_required
def user_scan_history():
    """Get user's scan history as JSON."""
    if current_user.role in ['admin', 'superadmin']:
        return redirect(url_for('admin_dashboard'))
    
    scans = ScanLog.query.filter_by(user_id=current_user.id)\
                        .order_by(ScanLog.scanned_at.desc())\
                        .limit(10).all()
    
    return jsonify([{
        'image_filename': scan.image_filename,
        'predicted_denom': scan.predicted_denom,
        'confidence': scan.confidence,
        'scanned_at': scan.scanned_at.isoformat()
    } for scan in scans])

@app.route('/scan', methods=['POST'])
@login_required
def scan():
    """Scan banknote image."""
    if current_user.role in ['admin', 'superadmin']:
        return jsonify({'error': 'Admins cannot scan banknotes'}), 403
    
    if 'image' not in request.files:
        return jsonify({'error': 'No image file provided'}), 400
    
    file = request.files['image']
    
    if file.filename == '':
        return jsonify({'error': 'No file selected'}), 400
    
    # Validate file extension
    if not allowed_file(file.filename):
        return jsonify({'error': 'Invalid file type. Only JPG, JPEG, PNG allowed'}), 400
    
    # Generate unique filename
    filename = secure_filename(str(uuid.uuid4()) + os.path.splitext(file.filename)[1])
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    file.save(filepath)
    
    try:
        # Predict
        result = predict_banknote(filepath)
        
        # Generate voice
        audio_path = generate_voice(result['denomination'])
        audio_data_uri = None
        
        if audio_path:
            with open(audio_path, 'rb') as audio_file:
                audio_bytes = audio_file.read()
                audio_data_uri = f"data:audio/mpeg;base64,{base64.b64encode(audio_bytes).decode('utf-8')}"
            # Delete temp file
            os.remove(audio_path)
        
        # Save scan log with encryption
        audio_filename = f"{uuid.uuid4()}.mp3" if audio_path else None
        scan_log = ScanLog(
            user_id=current_user.id,
            image_filename_enc=encrypt(filename),
            predicted_denom_enc=encrypt(result['denomination']),
            confidence_enc=encrypt(str(result['confidence'])),
            audio_filename_enc=encrypt(audio_filename) if audio_filename else None
        )
        db.session.add(scan_log)
        db.session.commit()
        
        log_event('SCAN', 
                 f'User {current_user.username} scanned → {result["denomination"]} ({result["confidence"]:.2%})',
                 user_id=current_user.id)
        
        return jsonify({
            'denomination': result['denomination'],
            'confidence': result['confidence'],
            'audio_data_uri': audio_data_uri,
            'image_url': url_for('static', filename=f'uploads/{filename}')
        })
    
    except Exception as e:
        # Clean up file on error
        if os.path.exists(filepath):
            os.remove(filepath)
        return jsonify({'error': str(e)}), 500

def allowed_file(filename):
    """Check if file extension is allowed."""
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@app.route('/admin-dashboard')
@login_required
@role_required('admin', 'superadmin')
def admin_dashboard():
    """Admin dashboard."""
    return render_template('admin_dashboard.html')

@app.route('/admin-dashboard/stats')
@login_required
@role_required('admin', 'superadmin')
def admin_stats():
    """Get dashboard statistics."""
    total_users = User.query.count()
    total_scans = ScanLog.query.count()
    
    today = datetime.utcnow().date()
    today_scans = ScanLog.query.filter(
        db.func.date(ScanLog.scanned_at) == today
    ).count()
    
    # Most scanned denomination
    from sqlalchemy import func
    most_scanned = db.session.query(
        ScanLog.predicted_denom,
        func.count(ScanLog.id).label('count')
    ).group_by(ScanLog.predicted_denom)\
     .order_by(func.count(ScanLog.id).desc())\
     .first()
    
    most_scanned_denom = most_scanned[0] if most_scanned else '0'
    
    data = {
        'total_users': total_users,
        'total_scans': total_scans,
        'today_scans': today_scans,
        'most_scanned': most_scanned_denom
    }
    
    if current_user.role == 'superadmin':
        total_admins = User.query.filter(User.role.in_(['admin', 'superadmin'])).count()
        data['total_admins'] = total_admins
    
    return jsonify(data)

@app.route('/admin-dashboard/charts')
@login_required
@role_required('admin', 'superadmin')
def admin_charts():
    """Get chart data."""
    from sqlalchemy import func
    
    # Denomination counts
    denom_counts = db.session.query(
        ScanLog.predicted_denom,
        func.count(ScanLog.id).label('count')
    ).group_by(ScanLog.predicted_denom).all()
    
    denomination_labels = [d[0] for d in denom_counts]
    denomination_counts = [d[1] for d in denom_counts]
    
    # Time series (last 30 days)
    thirty_days_ago = datetime.utcnow() - timedelta(days=30)
    time_counts = db.session.query(
        db.func.date(ScanLog.scanned_at).label('date'),
        func.count(ScanLog.id).label('count')
    ).filter(ScanLog.scanned_at >= thirty_days_ago)\
     .group_by(db.func.date(ScanLog.scanned_at))\
     .order_by(db.func.date(ScanLog.scanned_at))\
     .all()
    
    time_labels = [str(t[0]) for t in time_counts]
    time_counts_list = [t[1] for t in time_counts]
    
    return jsonify({
        'denomination_labels': denomination_labels,
        'denomination_counts': denomination_counts,
        'time_labels': time_labels,
        'time_counts': time_counts_list
    })

@app.route('/admin/users')
@login_required
@role_required('admin', 'superadmin')
def admin_users():
    """Get users list."""
    role_filter = request.args.get('role')
    
    query = User.query
    
    if current_user.role == 'admin':
        # Admins can only see regular users
        query = query.filter_by(role='user')
    elif role_filter:
        query = query.filter_by(role=role_filter)
    
    users = query.order_by(User.created_at.desc()).all()
    
    return jsonify([{
        'id': user.id,
        'username': user.username,
        'email': user.get_email(),
        'first_name': user.get_first_name(),
        'last_name': user.get_last_name(),
        'role': user.role,
        'is_verified': user.is_verified,
        'created_at': user.created_at.isoformat(),
        'last_login': user.last_login.isoformat() if user.last_login else None
    } for user in users])

@app.route('/admin/logs')
@login_required
@role_required('admin', 'superadmin')
def admin_logs():
    """Get scan logs or audit logs."""
    log_type = request.args.get('type', 'scan')
    
    if log_type == 'audit':
        query = AuditLog.query
        
        if current_user.role == 'admin':
            # Admins can only see user-generated events
            user_ids = [u.id for u in User.query.filter_by(role='user').all()]
            query = query.filter(AuditLog.user_id.in_(user_ids))
        
        logs = query.order_by(AuditLog.created_at.desc()).limit(100).all()
        
        return jsonify([{
            'id': log.id,
            'username': log.user.username if log.user else None,
            'event_type': log.event_type,
            'detail': log.detail,
            'ip_address': log.ip_address,
            'created_at': log.created_at.isoformat()
        } for log in logs])
    else:
        # Scan logs
        query = ScanLog.query
        
        if current_user.role == 'admin':
            # Admins can only see user scans
            user_ids = [u.id for u in User.query.filter_by(role='user').all()]
            query = query.filter(ScanLog.user_id.in_(user_ids))
        
        logs = query.order_by(ScanLog.scanned_at.desc()).limit(100).all()
        
        return jsonify([{
            'id': log.id,
            'username': log.user.username,
            'image_filename': log.image_filename,
            'predicted_denom': log.predicted_denom,
            'confidence': log.confidence,
            'scanned_at': log.scanned_at.isoformat()
        } for log in logs])

@app.route('/admin/add-admin', methods=['POST'])
@login_required
@role_required('superadmin')
def add_admin():
    """Add new admin account."""
    data = request.get_json()
    
    username = data.get('username')
    email = data.get('email')
    first_name = data.get('first_name', '')
    last_name = data.get('last_name', '')
    password = data.get('password')
    
    # Validation
    if User.query.filter_by(username=username).first():
        return jsonify({'error': 'Username already exists'}), 400
    
    # Check email uniqueness
    all_users = User.query.all()
    for user in all_users:
        if user.get_email() == email:
            return jsonify({'error': 'Email already registered'}), 400
    
    # Hash password
    password_hash = hash_password(username, password)
    
    # Encrypt data
    email_enc = encrypt(email)
    first_name_enc = encrypt(first_name) if first_name else None
    last_name_enc = encrypt(last_name) if last_name else None
    
    # Create admin
    admin = User(
        username=username,
        email_enc=email_enc,
        password_hash=password_hash,
        first_name_enc=first_name_enc,
        last_name_enc=last_name_enc,
        role='admin',
        is_verified=True
    )
    
    db.session.add(admin)
    db.session.commit()
    
    log_event('ADMIN_CREATED', f'Admin {username} created by {current_user.username}', user_id=current_user.id)
    
    return jsonify({'success': True})

@app.route('/admin/delete-admin/<int:admin_id>', methods=['POST'])
@login_required
@role_required('superadmin')
def delete_admin(admin_id):
    """Delete admin account."""
    admin = User.query.get(admin_id)
    
    if not admin:
        return jsonify({'error': 'Admin not found'}), 404
    
    if admin.role != 'admin':
        return jsonify({'error': 'Can only delete admin accounts'}), 400
    
    if admin.id == current_user.id:
        return jsonify({'error': 'Cannot delete yourself'}), 400
    
    username = admin.username
    db.session.delete(admin)
    db.session.commit()
    
    log_event('ADMIN_DELETED', f'Admin {username} deleted by {current_user.username}', user_id=current_user.id)
    
    return jsonify({'success': True})

@app.route('/admin/delete-user/<int:user_id>', methods=['POST'])
@login_required
@role_required('admin', 'superadmin')
def delete_user(user_id):
    """Delete regular user account."""
    user = User.query.get(user_id)
    
    if not user:
        return jsonify({'error': 'User not found'}), 404
    
    if user.role != 'user':
        return jsonify({'error': 'Can only delete regular user accounts'}), 400
    
    username = user.username
    db.session.delete(user)
    db.session.commit()
    
    log_event('USER_DELETED', f'User {username} deleted by {current_user.username}', user_id=current_user.id)
    
    return jsonify({'success': True})

@app.route('/logout')
@login_required
def logout():
    """User logout."""
    log_event('LOGOUT', f'User {current_user.username} logged out', user_id=current_user.id)
    logout_user()
    flash('You have been logged out.', 'info')
    return redirect(url_for('index'))

# ─── SECTION 14: ERROR HANDLERS ──

@app.errorhandler(404)
def not_found_error(error):
    """Handle 404 errors."""
    return render_template('404.html'), 404

@app.errorhandler(500)
def internal_error(error):
    """Handle 500 errors."""
    log_event('SERVER_ERROR', str(error))
    return render_template('500.html'), 500

@app.errorhandler(413)
def request_entity_too_large(error):
    """Handle file too large errors."""
    flash('File too large. Maximum size is 5MB.', 'danger')
    return redirect(request.referrer or url_for('index'))

@app.errorhandler(403)
def forbidden_error(error):
    """Handle 403 errors."""
    return render_template('403.html'), 403

# ─── SECTION 15: APP ENTRY POINT ──
if __name__ == '__main__':
    import sys
    
    if '--generate-keys' in sys.argv:
        generate_keys()
    else:
        with app.app_context():
            db_init()
            load_model_once()
        
        app.run(debug=True, host='0.0.0.0', port=5000)
