# AI Study Planner Pro 🎓

A professional AI-powered study planning web application built with Flask.

## Quick Start

```bash
# 1. Install dependencies
pip install flask werkzeug

# 2. Run the app
python app.py

# 3. Open in browser
http://127.0.0.1:5000
```

## Features
- User authentication (signup/login/logout)
- Smart dashboard with stats, quotes, and daily tasks
- Subject management with topic tracking
- AI timetable generator (7-day weekly plan)
- Progress analytics with charts
- Weak subject detection
- Notes with reminders
- Search & filter subjects

## Project Structure
```
ai_study_planner/
├── app.py              ← Main Flask application
├── database.db         ← SQLite database (auto-created)
├── requirements.txt
├── templates/
│   ├── base.html       ← Base layout + navbar
│   ├── home.html       ← Landing page
│   ├── login.html
│   ├── signup.html
│   ├── dashboard.html  ← Main dashboard
│   ├── subjects.html   ← Subject management
│   ├── edit_subject.html
│   ├── planner.html    ← AI timetable
│   ├── progress.html   ← Analytics
│   └── notes.html      ← Notes & reminders
```

## AI Priority Formula
```
Priority Score = Difficulty Weight + Exam Urgency + (100 - Progress) / 20
```
- **Difficulty**: Easy=1, Medium=2, Hard=3
- **Urgency**: 0–10 based on days remaining
- **Progress**: Low completion increases priority
