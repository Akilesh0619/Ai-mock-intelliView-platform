-- IntelliView AI – MySQL 8+ / 9+ Database Schema
CREATE DATABASE IF NOT EXISTS intelliview_ai
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE intelliview_ai;

CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    email VARCHAR(190) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    experience_level VARCHAR(50) NOT NULL DEFAULT 'Fresher / Entry-Level',
    preferred_role VARCHAR(100) NOT NULL DEFAULT 'Python Developer',
    bio TEXT NULL,
    settings_json TEXT NULL,
    reset_token VARCHAR(128) NULL,
    reset_token_expires DATETIME NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_users_email (email),
    INDEX idx_users_reset_token (reset_token)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS resume_analysis (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    file_name VARCHAR(255) NOT NULL,
    stored_filename VARCHAR(255) NOT NULL,
    extracted_text LONGTEXT NULL,
    extracted_skills TEXT NOT NULL,
    resume_summary TEXT NOT NULL,
    analysis_result LONGTEXT NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_resume_user_id (user_id),
    CONSTRAINT fk_resume_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS interviews (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    resume_id INT NULL,
    job_role VARCHAR(100) NOT NULL,
    interview_type VARCHAR(80) NOT NULL,
    difficulty VARCHAR(50) NOT NULL,
    interview_mode VARCHAR(50) NOT NULL,
    total_questions INT NOT NULL DEFAULT 5,
    overall_score FLOAT NULL,
    status VARCHAR(40) NOT NULL DEFAULT 'created',
    question_source VARCHAR(40) NOT NULL DEFAULT 'pending',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_interviews_user_id (user_id),
    INDEX idx_interviews_status (status),
    CONSTRAINT fk_interviews_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    CONSTRAINT fk_interviews_resume FOREIGN KEY (resume_id) REFERENCES resume_analysis(id) ON DELETE SET NULL
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS questions (
    id INT AUTO_INCREMENT PRIMARY KEY,
    interview_id INT NOT NULL,
    question_text TEXT NOT NULL,
    question_type VARCHAR(80) NOT NULL,
    question_order INT NOT NULL,
    topic_tag VARCHAR(100) NULL,
    INDEX idx_questions_interview_id (interview_id),
    CONSTRAINT fk_questions_interview FOREIGN KEY (interview_id) REFERENCES interviews(id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS answers (
    id INT AUTO_INCREMENT PRIMARY KEY,
    interview_id INT NOT NULL,
    question_id INT NOT NULL UNIQUE,
    user_answer TEXT NOT NULL,
    evaluation_score FLOAT NULL,
    feedback LONGTEXT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_answers_interview_id (interview_id),
    INDEX idx_answers_question_id (question_id),
    CONSTRAINT fk_answers_interview FOREIGN KEY (interview_id) REFERENCES interviews(id) ON DELETE CASCADE,
    CONSTRAINT fk_answers_question FOREIGN KEY (question_id) REFERENCES questions(id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS performance_reports (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    interview_id INT NOT NULL UNIQUE,
    overall_score FLOAT NOT NULL DEFAULT 0,
    dimension_scores TEXT NOT NULL,
    strengths TEXT NOT NULL,
    weaknesses TEXT NOT NULL,
    recommendations LONGTEXT NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_reports_user_id (user_id),
    INDEX idx_reports_interview_id (interview_id),
    CONSTRAINT fk_reports_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    CONSTRAINT fk_reports_interview FOREIGN KEY (interview_id) REFERENCES interviews(id) ON DELETE CASCADE
) ENGINE=InnoDB;
