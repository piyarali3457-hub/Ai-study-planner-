"""
AI Study Planner Pro
====================
A professional AI-powered study planning system built with Flask.
Author: AI Study Planner Pro
Version: 1.0
"""

from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3
import os
from datetime import datetime, date, timedelta
import json
import random

# ─── App Configuration ────────────────────────────────────────────────────────
app = Flask(__name__)
app.secret_key = 'ai_study_planner_secret_key_2024_secure'
DATABASE = 'database.db'

# ─── Motivation Quotes ────────────────────────────────────────────────────────
MOTIVATION_QUOTES = [
    {"quote": "The secret of getting ahead is getting started.", "author": "Mark Twain"},
    {"quote": "It always seems impossible until it's done.", "author": "Nelson Mandela"},
    {"quote": "Don't watch the clock; do what it does. Keep going.", "author": "Sam Levenson"},
    {"quote": "Success is the sum of small efforts repeated day in and day out.", "author": "Robert Collier"},
    {"quote": "Education is the most powerful weapon you can use to change the world.", "author": "Nelson Mandela"},
    {"quote": "The more that you read, the more things you will know.", "author": "Dr. Seuss"},
    {"quote": "Learning never exhausts the mind.", "author": "Leonardo da Vinci"},
    {"quote": "Push yourself, because no one else is going to do it for you.", "author": "Unknown"},
    {"quote": "Great things never come from comfort zones.", "author": "Unknown"},
    {"quote": "Dream it. Wish it. Do it.", "author": "Unknown"},
]

PRODUCTIVITY_TIPS = [
    "Use the Pomodoro Technique: 25 mins study, 5 mins break.",
    "Review your notes within 24 hours to boost retention by 60%.",
    "Teach concepts to yourself out loud — it reveals gaps instantly.",
    "Start with your hardest subject when your energy is highest.",
    "Avoid multitasking — single-focus sessions are 40% more effective.",
    "Drink water regularly; hydration boosts cognitive performance.",
    "Sleep 7–9 hours — memory consolidation happens during sleep.",
    "Use active recall instead of re-reading for better retention.",
    "Create mind maps to visualize complex topics.",
    "Set a specific goal for each study session before you start.",
]

# ─── Database Helper ──────────────────────────────────────────────────────────
def get_db():
    """Get a database connection."""
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """Initialize the database with all required tables."""
    conn = get_db()
    c = conn.cursor()

    # Users table
    c.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # Subjects table
    c.execute('''
        CREATE TABLE IF NOT EXISTS subjects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            topics TEXT DEFAULT '[]',
            difficulty TEXT DEFAULT 'Medium',
            estimated_hours REAL DEFAULT 10,
            exam_date TEXT,
            progress REAL DEFAULT 0,
            color TEXT DEFAULT '#4f46e5',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    ''')

    # Topics table
    c.execute('''
        CREATE TABLE IF NOT EXISTS topics (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            subject_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            completed INTEGER DEFAULT 0,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (subject_id) REFERENCES subjects(id)
        )
    ''')

    # Notes table
    c.execute('''
        CREATE TABLE IF NOT EXISTS notes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            subject_id INTEGER,
            title TEXT NOT NULL,
            content TEXT,
            reminder_date TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id),
            FOREIGN KEY (subject_id) REFERENCES subjects(id)
        )
    ''')

    # Study sessions (for analytics)
    c.execute('''
        CREATE TABLE IF NOT EXISTS study_sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            subject_id INTEGER,
            hours REAL DEFAULT 0,
            session_date TEXT DEFAULT CURRENT_DATE,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    ''')

    conn.commit()
    conn.close()

# ─── AI Logic Helpers ──────────────────────────────────────────────────────────
def calculate_priority_score(subject):
    """
    AI Priority Score = Difficulty Weight + Exam Urgency + Low Progress Penalty

    Higher score = higher priority for study allocation.
    """
    # Difficulty weight
    difficulty_map = {'Easy': 1, 'Medium': 2, 'Hard': 3}
    difficulty_score = difficulty_map.get(subject['difficulty'], 2)

    # Exam urgency (days remaining)
    urgency_score = 0
    if subject['exam_date']:
        try:
            exam_dt = datetime.strptime(subject['exam_date'], '%Y-%m-%d').date()
            days_left = (exam_dt - date.today()).days
            if days_left < 0:
                urgency_score = 0  # Past exam
            elif days_left == 0:
                urgency_score = 10
            elif days_left <= 3:
                urgency_score = 8
            elif days_left <= 7:
                urgency_score = 6
            elif days_left <= 14:
                urgency_score = 4
            elif days_left <= 30:
                urgency_score = 2
            else:
                urgency_score = 1
        except:
            urgency_score = 1

    # Low progress penalty (low progress = higher need)
    progress = subject['progress'] or 0
    progress_score = max(0, (100 - progress) / 20)  # 0–5 scale

    total = difficulty_score + urgency_score + progress_score
    return round(total, 2)

def get_days_remaining(exam_date_str):
    """Calculate days remaining until exam."""
    if not exam_date_str:
        return None
    try:
        exam_dt = datetime.strptime(exam_date_str, '%Y-%m-%d').date()
        return (exam_dt - date.today()).days
    except:
        return None

def generate_ai_timetable(subjects, daily_hours=6):
    """
    AI Timetable Generator
    ----------------------
    Allocates study hours intelligently based on:
    - Priority score (difficulty + urgency + low progress)
    - Ensures revision days for near-exam subjects
    - Balances daily load
    - Adds break reminders
    """
    if not subjects:
        return []

    # Calculate priority scores
    scored = []
    for s in subjects:
        score = calculate_priority_score(s)
        days_left = get_days_remaining(s['exam_date'])
        scored.append({**dict(s), 'priority_score': score, 'days_left': days_left})

    # Sort by priority (highest first)
    scored.sort(key=lambda x: x['priority_score'], reverse=True)

    total_score = sum(s['priority_score'] for s in scored) or 1

    # Generate 7-day plan
    timetable = []
    for day_offset in range(7):
        current_date = date.today() + timedelta(days=day_offset)
        day_name = current_date.strftime('%A')
        day_str = current_date.strftime('%d %b')
        sessions = []
        hours_allocated = 0

        for subject in scored:
            if hours_allocated >= daily_hours:
                break

            days_left = subject['days_left']

            # Skip if exam has passed
            if days_left is not None and days_left < 0:
                continue

            # Allocate proportional hours
            proportion = subject['priority_score'] / total_score
            subject_hours = round(proportion * daily_hours, 1)
            subject_hours = max(0.5, min(subject_hours, 3.0))  # cap 0.5 – 3 hrs

            # Determine session type
            session_type = 'Study'
            if days_left is not None:
                if days_left <= 2:
                    session_type = '🔴 Final Revision'
                elif days_left <= 5:
                    session_type = '🟠 Revision'
                elif days_left <= 10:
                    session_type = '🟡 Intensive'

            sessions.append({
                'subject': subject['name'],
                'hours': subject_hours,
                'type': session_type,
                'difficulty': subject['difficulty'],
                'priority': subject['priority_score'],
                'color': subject.get('color', '#4f46e5'),
            })
            hours_allocated += subject_hours

        # Add break reminder
        break_tip = random.choice(PRODUCTIVITY_TIPS)

        timetable.append({
            'day': day_name,
            'date': day_str,
            'sessions': sessions,
            'total_hours': round(hours_allocated, 1),
            'break_tip': break_tip,
            'is_today': day_offset == 0,
        })

    return timetable

def get_subject_color(index):
    """Assign a unique color per subject."""
    colors = [
        '#4f46e5', '#0ea5e9', '#10b981', '#f59e0b',
        '#ef4444', '#8b5cf6', '#ec4899', '#14b8a6',
        '#f97316', '#6366f1'
    ]
    return colors[index % len(colors)]

def calculate_readiness(progress, days_left, difficulty):
    """Predict subject readiness score (0–100)."""
    diff_penalty = {'Easy': 0, 'Medium': 10, 'Hard': 20}.get(difficulty, 10)
    base = progress - diff_penalty
    if days_left is not None and days_left > 0:
        time_bonus = min(20, days_left // 2)
        base += time_bonus
    return max(0, min(100, round(base)))

# ─── Auth Routes ───────────────────────────────────────────────────────────────
@app.route('/')
def home():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return render_template('home.html')

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        confirm = request.form.get('confirm_password', '')

        if not all([name, email, password, confirm]):
            flash('All fields are required.', 'error')
            return render_template('signup.html')
        if password != confirm:
            flash('Passwords do not match.', 'error')
            return render_template('signup.html')
        if len(password) < 6:
            flash('Password must be at least 6 characters.', 'error')
            return render_template('signup.html')

        hashed = generate_password_hash(password)
        try:
            conn = get_db()
            conn.execute('INSERT INTO users (name, email, password) VALUES (?, ?, ?)',
                         (name, email, hashed))
            conn.commit()
            conn.close()
            flash('Account created! Please log in.', 'success')
            return redirect(url_for('login'))
        except sqlite3.IntegrityError:
            flash('Email already registered.', 'error')
    return render_template('signup.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        conn = get_db()
        user = conn.execute('SELECT * FROM users WHERE email = ?', (email,)).fetchone()
        conn.close()
        if user and check_password_hash(user['password'], password):
            session['user_id'] = user['id']
            session['user_name'] = user['name']
            flash(f'Welcome back, {user["name"]}! 🎉', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid email or password.', 'error')
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('Logged out successfully.', 'success')
    return redirect(url_for('login'))

# ─── Dashboard ─────────────────────────────────────────────────────────────────
@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    uid = session['user_id']
    conn = get_db()

    subjects = conn.execute('SELECT * FROM subjects WHERE user_id = ?', (uid,)).fetchall()
    topics = conn.execute('SELECT * FROM topics WHERE user_id = ?', (uid,)).fetchall()

    total_subjects = len(subjects)
    total_topics = len(topics)
    completed_topics = sum(1 for t in topics if t['completed'])
    pending_topics = total_topics - completed_topics

    # Upcoming exams (next 14 days)
    upcoming_exams = []
    weak_subjects = []
    for s in subjects:
        days = get_days_remaining(s['exam_date'])
        if days is not None and 0 <= days <= 14:
            upcoming_exams.append({**dict(s), 'days_left': days})
        if (s['progress'] or 0) < 40:
            weak_subjects.append(dict(s))

    upcoming_exams.sort(key=lambda x: x['days_left'])

    # Daily recommendation — today's priority subjects
    scored_subjects = []
    for i, s in enumerate(subjects):
        score = calculate_priority_score(s)
        days = get_days_remaining(s['exam_date'])
        scored_subjects.append({**dict(s), 'priority_score': score, 'days_left': days, 'color': get_subject_color(i)})
    scored_subjects.sort(key=lambda x: x['priority_score'], reverse=True)
    today_tasks = scored_subjects[:3]

    quote = random.choice(MOTIVATION_QUOTES)
    tip = random.choice(PRODUCTIVITY_TIPS)

    # Notes count
    notes_count = conn.execute('SELECT COUNT(*) FROM notes WHERE user_id = ?', (uid,)).fetchone()[0]

    conn.close()

    return render_template('dashboard.html',
        total_subjects=total_subjects,
        total_topics=total_topics,
        completed_topics=completed_topics,
        pending_topics=pending_topics,
        upcoming_exams=upcoming_exams,
        weak_subjects=weak_subjects,
        today_tasks=today_tasks,
        quote=quote,
        tip=tip,
        notes_count=notes_count,
        user_name=session.get('user_name', 'Student')
    )

# ─── Subjects ──────────────────────────────────────────────────────────────────
@app.route('/subjects', methods=['GET', 'POST'])
def subjects():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    uid = session['user_id']
    conn = get_db()

    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        difficulty = request.form.get('difficulty', 'Medium')
        estimated_hours = float(request.form.get('estimated_hours', 10))
        exam_date = request.form.get('exam_date', '') or None

        if not name:
            flash('Subject name is required.', 'error')
        else:
            # Count existing subjects to assign color
            count = conn.execute('SELECT COUNT(*) FROM subjects WHERE user_id = ?', (uid,)).fetchone()[0]
            color = get_subject_color(count)
            conn.execute('''
                INSERT INTO subjects (user_id, name, difficulty, estimated_hours, exam_date, color)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (uid, name, difficulty, estimated_hours, exam_date, color))
            conn.commit()
            flash(f'Subject "{name}" added successfully! 📚', 'success')
        conn.close()
        return redirect(url_for('subjects'))

    # Search & filter
    search = request.args.get('search', '').strip()
    filter_type = request.args.get('filter', 'all')

    query = 'SELECT * FROM subjects WHERE user_id = ?'
    params = [uid]
    if search:
        query += ' AND name LIKE ?'
        params.append(f'%{search}%')

    all_subjects = conn.execute(query, params).fetchall()

    # Build enriched list
    result = []
    for i, s in enumerate(all_subjects):
        days = get_days_remaining(s['exam_date'])
        score = calculate_priority_score(s)
        topics = conn.execute('SELECT * FROM topics WHERE subject_id = ?', (s['id'],)).fetchall()
        completed = sum(1 for t in topics if t['completed'])
        result.append({
            **dict(s),
            'days_left': days,
            'priority_score': score,
            'topics_list': topics,
            'completed_count': completed,
            'total_topics': len(topics),
        })

    # Apply filter
    if filter_type == 'upcoming':
        result = [s for s in result if s['days_left'] is not None and 0 <= s['days_left'] <= 14]
    elif filter_type == 'weak':
        result = [s for s in result if (s['progress'] or 0) < 40]
    elif filter_type == 'completed':
        result = [s for s in result if (s['progress'] or 0) >= 80]

    # Sort by priority
    result.sort(key=lambda x: x['priority_score'], reverse=True)

    conn.close()
    return render_template('subjects.html', subjects=result, search=search, filter_type=filter_type)

@app.route('/subject/edit/<int:subject_id>', methods=['GET', 'POST'])
def edit_subject(subject_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))
    uid = session['user_id']
    conn = get_db()
    subject = conn.execute('SELECT * FROM subjects WHERE id = ? AND user_id = ?', (subject_id, uid)).fetchone()
    if not subject:
        conn.close()
        flash('Subject not found.', 'error')
        return redirect(url_for('subjects'))

    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        difficulty = request.form.get('difficulty', 'Medium')
        estimated_hours = float(request.form.get('estimated_hours', 10))
        exam_date = request.form.get('exam_date', '') or None
        conn.execute('''
            UPDATE subjects SET name=?, difficulty=?, estimated_hours=?, exam_date=?
            WHERE id=? AND user_id=?
        ''', (name, difficulty, estimated_hours, exam_date, subject_id, uid))
        conn.commit()
        conn.close()
        flash(f'Subject updated successfully! ✏️', 'success')
        return redirect(url_for('subjects'))

    conn.close()
    return render_template('edit_subject.html', subject=subject)

@app.route('/subject/delete/<int:subject_id>', methods=['POST'])
def delete_subject(subject_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))
    uid = session['user_id']
    conn = get_db()
    conn.execute('DELETE FROM topics WHERE subject_id = ?', (subject_id,))
    conn.execute('DELETE FROM subjects WHERE id = ? AND user_id = ?', (subject_id, uid))
    conn.commit()
    conn.close()
    flash('Subject deleted.', 'success')
    return redirect(url_for('subjects'))

# ─── Topics ────────────────────────────────────────────────────────────────────
@app.route('/topic/add/<int:subject_id>', methods=['POST'])
def add_topic(subject_id):
    if 'user_id' not in session:
        return redirect(url_for('subjects'))
    uid = session['user_id']
    topic_name = request.form.get('topic_name', '').strip()
    if topic_name:
        conn = get_db()
        conn.execute('INSERT INTO topics (subject_id, user_id, name) VALUES (?, ?, ?)',
                     (subject_id, uid, topic_name))
        # Update subject progress
        _update_progress(conn, subject_id)
        conn.commit()
        conn.close()
        flash(f'Topic "{topic_name}" added! 📝', 'success')
    return redirect(url_for('subjects'))

@app.route('/topic/toggle/<int:topic_id>', methods=['POST'])
def toggle_topic(topic_id):
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    uid = session['user_id']
    conn = get_db()
    topic = conn.execute('SELECT * FROM topics WHERE id = ? AND user_id = ?', (topic_id, uid)).fetchone()
    if topic:
        new_status = 1 - (topic['completed'] or 0)
        conn.execute('UPDATE topics SET completed = ? WHERE id = ?', (new_status, topic_id))
        _update_progress(conn, topic['subject_id'])
        conn.commit()
        progress = conn.execute('SELECT progress FROM subjects WHERE id = ?', (topic['subject_id'],)).fetchone()
        conn.close()
        return jsonify({'status': new_status, 'progress': progress['progress'] if progress else 0})
    conn.close()
    return jsonify({'error': 'Not found'}), 404

@app.route('/topic/delete/<int:topic_id>', methods=['POST'])
def delete_topic(topic_id):
    if 'user_id' not in session:
        return redirect(url_for('subjects'))
    uid = session['user_id']
    conn = get_db()
    topic = conn.execute('SELECT * FROM topics WHERE id = ? AND user_id = ?', (topic_id, uid)).fetchone()
    if topic:
        conn.execute('DELETE FROM topics WHERE id = ?', (topic_id,))
        _update_progress(conn, topic['subject_id'])
        conn.commit()
    conn.close()
    flash('Topic removed.', 'success')
    return redirect(url_for('subjects'))

def _update_progress(conn, subject_id):
    """Recalculate and update subject progress percentage."""
    topics = conn.execute('SELECT * FROM topics WHERE subject_id = ?', (subject_id,)).fetchall()
    if not topics:
        progress = 0
    else:
        completed = sum(1 for t in topics if t['completed'])
        progress = round((completed / len(topics)) * 100, 1)
    conn.execute('UPDATE subjects SET progress = ? WHERE id = ?', (progress, subject_id))

# ─── AI Planner ────────────────────────────────────────────────────────────────
@app.route('/planner')
def planner():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    uid = session['user_id']
    conn = get_db()
    subjects = conn.execute('SELECT * FROM subjects WHERE user_id = ?', (uid,)).fetchall()
    conn.close()

    daily_hours = int(request.args.get('hours', 6))
    timetable = generate_ai_timetable(subjects, daily_hours)

    return render_template('planner.html', timetable=timetable, daily_hours=daily_hours,
                           subjects=subjects)

# ─── Progress ──────────────────────────────────────────────────────────────────
@app.route('/progress')
def progress():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    uid = session['user_id']
    conn = get_db()
    subjects = conn.execute('SELECT * FROM subjects WHERE user_id = ?', (uid,)).fetchall()

    subject_data = []
    for i, s in enumerate(subjects):
        topics = conn.execute('SELECT * FROM topics WHERE subject_id = ?', (s['id'],)).fetchall()
        completed = sum(1 for t in topics if t['completed'])
        days = get_days_remaining(s['exam_date'])
        readiness = calculate_readiness(s['progress'] or 0, days, s['difficulty'])
        subject_data.append({
            **dict(s),
            'topics_list': topics,
            'completed_count': completed,
            'total_topics': len(topics),
            'days_left': days,
            'readiness_score': readiness,
            'color': get_subject_color(i),
        })

    # Analytics data for charts
    labels = [s['name'] for s in subject_data]
    progress_vals = [s['progress'] or 0 for s in subject_data]
    readiness_vals = [s['readiness_score'] for s in subject_data]
    colors = [s['color'] for s in subject_data]

    # Weak detection
    weak = [s for s in subject_data if (s['progress'] or 0) < 40]
    strong = [s for s in subject_data if (s['progress'] or 0) >= 75]

    conn.close()
    return render_template('progress.html',
        subjects=subject_data,
        labels=json.dumps(labels),
        progress_vals=json.dumps(progress_vals),
        readiness_vals=json.dumps(readiness_vals),
        colors=json.dumps(colors),
        weak_subjects=weak,
        strong_subjects=strong,
    )

# ─── Notes ─────────────────────────────────────────────────────────────────────
@app.route('/notes', methods=['GET', 'POST'])
def notes():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    uid = session['user_id']
    conn = get_db()

    if request.method == 'POST':
        title = request.form.get('title', '').strip()
        content = request.form.get('content', '').strip()
        subject_id = request.form.get('subject_id') or None
        reminder_date = request.form.get('reminder_date') or None
        if title:
            conn.execute('''
                INSERT INTO notes (user_id, subject_id, title, content, reminder_date)
                VALUES (?, ?, ?, ?, ?)
            ''', (uid, subject_id, title, content, reminder_date))
            conn.commit()
            flash('Note saved! 📌', 'success')
        conn.close()
        return redirect(url_for('notes'))

    all_notes = conn.execute('''
        SELECT n.*, s.name as subject_name
        FROM notes n
        LEFT JOIN subjects s ON n.subject_id = s.id
        WHERE n.user_id = ?
        ORDER BY n.created_at DESC
    ''', (uid,)).fetchall()
    subjects = conn.execute('SELECT * FROM subjects WHERE user_id = ?', (uid,)).fetchall()
    conn.close()
    return render_template('notes.html', notes=all_notes, subjects=subjects)

@app.route('/notes/delete/<int:note_id>', methods=['POST'])
def delete_note(note_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))
    conn = get_db()
    conn.execute('DELETE FROM notes WHERE id = ? AND user_id = ?', (note_id, session['user_id']))
    conn.commit()
    conn.close()
    flash('Note deleted.', 'success')
    return redirect(url_for('notes'))

# ─── API Endpoints ─────────────────────────────────────────────────────────────
@app.route('/api/subject_progress/<int:subject_id>')
def api_subject_progress(subject_id):
    """Return live progress for a subject."""
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    conn = get_db()
    subject = conn.execute('SELECT progress FROM subjects WHERE id = ? AND user_id = ?',
                           (subject_id, session['user_id'])).fetchone()
    conn.close()
    if subject:
        return jsonify({'progress': subject['progress'] or 0})
    return jsonify({'error': 'Not found'}), 404

# ─── Entry Point ───────────────────────────────────────────────────────────────
if __name__ == '__main__':
    if not os.path.exists(DATABASE):
        init_db()
    else:
        init_db()  # Ensure tables exist even if DB exists
    app.run(debug=True, port=5000)
