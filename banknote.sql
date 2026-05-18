-- Philippine Banknote Recognition System Database Schema
-- MySQL Database Schema with Seed Data

CREATE DATABASE IF NOT EXISTS banknote_db;
USE banknote_db;

-- Users Table
CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(80) NOT NULL UNIQUE,
    email_enc TEXT NOT NULL,
    password_hash VARCHAR(128) NOT NULL,
    full_name_enc TEXT,
    role VARCHAR(20) NOT NULL DEFAULT 'user',
    is_verified TINYINT(1) NOT NULL DEFAULT 0,
    otp_code VARCHAR(6),
    otp_expires DATETIME,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    last_login DATETIME,
    INDEX idx_username (username),
    INDEX idx_role (role)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Scan Logs Table
CREATE TABLE IF NOT EXISTS scan_logs (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    image_filename_enc TEXT NOT NULL,
    predicted_denom_enc TEXT NOT NULL,
    confidence_enc TEXT NOT NULL,
    audio_filename_enc TEXT,
    scanned_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    INDEX idx_user_id (user_id),
    INDEX idx_scanned_at (scanned_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Audit Logs Table
CREATE TABLE IF NOT EXISTS audit_logs (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT,
    event_type_enc TEXT NOT NULL,
    detail_enc TEXT,
    ip_address_enc TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL,
    INDEX idx_user_id (user_id),
    INDEX idx_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Seed Data: Default Superadmin Account
-- SHA-512 hash generated with: hashlib.sha512(("admin" + "Admin@12345").encode()).hexdigest()
-- Hash value: 8c6976e5b5410415bde908bd4dee15dfb167a9c873fc4bb8a81f6f2ab448a918
-- Note: email_enc and full_name_enc should be encrypted using AES-256-CBC at runtime
-- This INSERT will be handled by app.py's db_init() function with proper encryption
