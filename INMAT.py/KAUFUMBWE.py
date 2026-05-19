import os
import sqlite3
from flask import Flask, request, redirect, session, send_file
import datetime
import json

app = Flask(__name__)
app.secret_key = 'kafumbwe_secret_key_123'

# ==========================================
# DATABASE CONNECTION AND UTILITY FUNCTIONS
# ==========================================

DATABASE_URL = os.environ.get("DATABASE_URL")

def get_db_connection():
    if DATABASE_URL:
        import psycopg2
        url = DATABASE_URL
        if url.startswith("postgres://"):
            url = url.replace("postgres://", "postgresql://", 1)
        return psycopg2.connect(url)
    else:
        current_dir = os.path.dirname(os.path.abspath(__file__))
        db_path = os.path.join(current_dir, "gradesystem.db")
        return sqlite3.connect(db_path)

def execute_query(query, params=None, fetch=None, executemany=False):
    """
    Helper function to run queries against SQLite or PostgreSQL dynamically.
    :param query: SQL query using '?' as placeholders.
    :param params: Parameter tuple or list of tuples.
    :param fetch: 'all', 'one', or None.
    :param executemany: Boolean indicating if cursor.executemany should be used.
    """
    is_postgres = (DATABASE_URL is not None)
    
    if is_postgres:
        adapted_query = query.replace("?", "%s")
    else:
        adapted_query = query
        
    conn = get_db_connection()
    cursor = conn.cursor()
    result = None
    try:
        if params is not None:
            if executemany:
                cursor.executemany(adapted_query, params)
            else:
                cursor.execute(adapted_query, params)
        else:
            cursor.execute(adapted_query)
            
        if fetch == 'all':
            result = cursor.fetchall()
        elif fetch == 'one':
            result = cursor.fetchone()
            
        conn.commit()
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        cursor.close()
        conn.close()
        
    return result

# ==========================================
# DATABASE INITIALIZATION AND SEEDING
# ==========================================

def init_db():
    """
    Initializes the database with extended schema 
    and comprehensive sample data if it's not already present.
    Supports both PostgreSQL and SQLite.
    """
    is_postgres = (DATABASE_URL is not None)
    conn = get_db_connection()
    cursor = conn.cursor()

    if is_postgres:
        # PostgreSQL schema creation
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS Teachers (
            UserID SERIAL PRIMARY KEY,
            Username VARCHAR(100) UNIQUE NOT NULL,
            Password VARCHAR(100) NOT NULL,
            FullName VARCHAR(200),
            Role VARCHAR(50) DEFAULT 'teacher'
        );
        """)
        
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS Class (
            ClassID SERIAL PRIMARY KEY,
            ClassName VARCHAR(100) UNIQUE NOT NULL
        );
        """)
        
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS Student (
            StudentID SERIAL PRIMARY KEY,
            ExamNumber VARCHAR(100) UNIQUE NOT NULL,
            Name VARCHAR(200) NOT NULL,
            ClassID INTEGER REFERENCES Class(ClassID) ON DELETE SET NULL
        );
        """)
        
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS Results (
            ResultID SERIAL PRIMARY KEY,
            StudentID INTEGER NOT NULL REFERENCES Student(StudentID) ON DELETE CASCADE,
            Subject VARCHAR(150) NOT NULL,
            Score INTEGER CHECK(Score >= 0 AND Score <= 100),
            Term VARCHAR(50) NOT NULL,
            Year INTEGER DEFAULT 2026,
            TeacherID INTEGER REFERENCES Teachers(UserID) ON DELETE SET NULL,
            DateAdded TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        """)
    else:
        # SQLite schema creation
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS Teachers (
            UserID INTEGER PRIMARY KEY AUTOINCREMENT,
            Username TEXT UNIQUE NOT NULL,
            Password TEXT NOT NULL,
            FullName TEXT,
            Role TEXT DEFAULT 'teacher' -- 'teacher' or 'pupil'
        );
        """)

        cursor.execute("""
        CREATE TABLE IF NOT EXISTS Class (
            ClassID INTEGER PRIMARY KEY AUTOINCREMENT,
            ClassName TEXT UNIQUE NOT NULL
        );
        """)

        cursor.execute("""
        CREATE TABLE IF NOT EXISTS Student (
            StudentID INTEGER PRIMARY KEY AUTOINCREMENT,
            ExamNumber TEXT UNIQUE NOT NULL,
            Name TEXT NOT NULL,
            ClassID INTEGER,
            FOREIGN KEY (ClassID) REFERENCES Class(ClassID) ON DELETE SET NULL
        );
        """)

        cursor.execute("""
        CREATE TABLE IF NOT EXISTS Results (
            ResultID INTEGER PRIMARY KEY AUTOINCREMENT,
            StudentID INTEGER NOT NULL,
            Subject TEXT NOT NULL,
            Score INTEGER CHECK(Score >= 0 AND Score <= 100),
            Term TEXT NOT NULL,
            Year INTEGER DEFAULT 2026,
            TeacherID INTEGER,
            DateAdded DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (StudentID) REFERENCES Student(StudentID) ON DELETE CASCADE,
            FOREIGN KEY (TeacherID) REFERENCES Teachers(UserID) ON DELETE SET NULL
        );
        """)

        # Check for existing column Year in Results (for upgrading existing database files)
        cursor.execute("PRAGMA table_info(Results)")
        columns = [row[1] for row in cursor.fetchall()]
        if "Year" not in columns:
            cursor.execute("ALTER TABLE Results ADD COLUMN Year INTEGER DEFAULT 2026")

    # --- INSERT SAMPLE DATA ONLY IF TABLES ARE EMPTY ---
    
    # Check if Teachers table is empty
    cursor.execute("SELECT COUNT(*) FROM Teachers")
    if cursor.fetchone()[0] == 0:
        staff = [
            ('Ms Mpongwe', 'pass123', 'Ms. Martha Mpongwe', 'teacher'),
            ('Mr Zulu', 'M.zulu', 'Mr. Brighton Zulu', 'teacher'),
            ('Madam Kalenga', 'M.kay', 'Madam S. Kalenga', 'teacher'),
            ('Mr Sakala', 'pass123', 'Mr. James Sakala', 'teacher'),
            ('admin', 'admin123', 'System Administrator', 'teacher'),
            ('pupil1', 'pass123', 'Student Account 1', 'pupil')
        ]
        placeholder = "%s" if is_postgres else "?"
        cursor.executemany(f"INSERT INTO Teachers (Username, Password, FullName, Role) VALUES ({placeholder}, {placeholder}, {placeholder}, {placeholder})", staff)

    # Check if Class table is empty
    cursor.execute("SELECT COUNT(*) FROM Class")
    if cursor.fetchone()[0] == 0:
        grades = [('Form 1',), ('Form 2',), ('Form 3',), ('Form 4',), ('Form 5',)]
        placeholder = "%s" if is_postgres else "?"
        cursor.executemany(f"INSERT INTO Class (ClassName) VALUES ({placeholder})", grades)

    # Check if Student table is empty
    cursor.execute("SELECT COUNT(*) FROM Student")
    if cursor.fetchone()[0] == 0:
        pupils = [
            ('001', 'Alice Mumba', 1),
            ('2026', 'Jane Phiri', 1),
            ('002', 'Bob Chisenga', 2),
            ('2002', 'Zack Tembo', 2),
            ('1709', 'Jimmy Sakala', 3),
            ('2020', 'Charlie Sakala', 3),
            ('2023', 'James Sakala', 4),
            ('008', 'Dee Lungu', 4),
            ('2050', 'Kennedy Bwalya', 5),
            ('1999', 'Ben Kapiri', 5)
        ]
        placeholder = "%s" if is_postgres else "?"
        cursor.executemany(f"INSERT INTO Student (ExamNumber, Name, ClassID) VALUES ({placeholder}, {placeholder}, {placeholder})", pupils)

    # Check if Results table is empty
    cursor.execute("SELECT COUNT(*) FROM Results")
    if cursor.fetchone()[0] == 0:
        results_data = [
            (1, 'Mathematics', 85, 'Term 1', 2026, 1),
            (1, 'English', 78, 'Term 1', 2026, 2),
            (2, 'Mathematics', 92, 'Term 1', 2026, 1),
            (2, 'English', 88, 'Term 1', 2026, 3),
            (5, 'Science', 65, 'Term 1', 2026, 4),
            (5, 'Social Studies', 72, 'Term 1', 2026, 1)
        ]
        placeholder = "%s" if is_postgres else "?"
        cursor.executemany(f"INSERT INTO Results (StudentID, Subject, Score, Term, Year, TeacherID) VALUES ({placeholder}, {placeholder}, {placeholder}, {placeholder}, {placeholder}, {placeholder})", results_data)

    conn.commit()
    cursor.close()
    conn.close()
    print("Database check and initialization completed successfully.")

# ==========================================
# UI COMPONENTS AND STYLING
# ==========================================

def get_html_header(title="KAFUMBWE GRADE BOOK"):
    """
    Returns the CSS and Header portion of the HTML.
    This UI Kit is designed to be modern and responsive.
    """
    return f"""
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>{title}</title>
        <style>
            :root {{
                --primary: #2c3e50;
                --secondary: #34495e;
                --accent: #27ae60;
                --danger: #e74c3c;
                --light: #ecf0f1;
                --dark: #2c3e50;
                --shadow: 0 4px 15px rgba(0,0,0,0.1);
            }}

            body {{
                font-family: 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;
                background: linear-gradient(135deg, #74ebd5 0%, #ACB6E5 100%);
                margin: 0;
                padding: 0;
                color: var(--dark);
                min-height: 100vh;
            }}

            .top-nav {{
                background: var(--primary);
                color: white;
                padding: 1rem 2rem;
                display: flex;
                justify-content: space-between;
                align-items: center;
                box-shadow: var(--shadow);
            }}

            .top-nav a {{
                color: white;
                text-decoration: none;
                margin-left: 20px;
                font-weight: 500;
            }}

            .container {{
                max-width: 1100px;
                margin: 40px auto;
                background: rgba(255, 255, 255, 0.95);
                padding: 40px;
                border-radius: 15px;
                box-shadow: 0 10px 30px rgba(0,0,0,0.15);
            }}

            h1, h2, h3 {{
                color: var(--primary);
            }}

            .welcome-hero {{
                text-align: center;
                padding: 20px 0;
            }}

            .welcome-image {{
                width: 150px;
                height: 150px;
                background: #fff;
                border-radius: 50%;
                padding: 10px;
                box-shadow: var(--shadow);
                margin-bottom: 20px;
                border: 4px solid var(--accent);
            }}

            /* Dashboard Cards */
            .stats-grid {{
                display: grid;
                grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
                gap: 20px;
                margin: 30px 0;
            }}

            .card {{
                background: white;
                padding: 20px;
                border-radius: 12px;
                box-shadow: 0 4px 6px rgba(0,0,0,0.05);
                border-left: 5px solid var(--accent);
                transition: transform 0.3s ease;
            }}

            .card:hover {{ transform: translateY(-5px); }}

            .card.at-risk {{ border-left-color: var(--danger); }}

            .card h4 {{ margin: 0; color: #7f8c8d; font-size: 0.9rem; text-transform: uppercase; }}
            .card p {{ margin: 10px 0 0; font-size: 1.8rem; font-weight: bold; }}

            /* Form Elements */
            form {{
                margin-top: 20px;
            }}

            .form-group {{
                margin-bottom: 15px;
            }}

            label {{
                display: block;
                margin-bottom: 8px;
                font-weight: 600;
            }}

            input[type="text"], input[type="password"], input[type="number"], select {{
                width: 100%;
                padding: 12px;
                border: 2px solid #ddd;
                border-radius: 8px;
                box-sizing: border-box;
                font-size: 1rem;
                transition: border-color 0.3s;
            }}

            input:focus, select:focus {{
                border-color: var(--accent);
                outline: none;
            }}

            .btn {{
                padding: 12px 25px;
                border: none;
                border-radius: 8px;
                cursor: pointer;
                font-weight: 600;
                text-decoration: none;
                display: inline-block;
                transition: opacity 0.3s;
                font-size: 1rem;
            }}

            .btn:hover {{ opacity: 0.9; }}

            .btn-primary {{ background: var(--accent); color: white; }}
            .btn-secondary {{ background: var(--secondary); color: white; }}
            .btn-danger {{ background: var(--danger); color: white; }}

            /* Table Styling */
            table {{
                width: 100%;
                border-collapse: collapse;
                margin: 25px 0;
                background: white;
                border-radius: 8px;
                overflow: hidden;
            }}

            th {{
                background: var(--primary);
                color: white;
                padding: 15px;
                text-align: left;
            }}

            td {{
                padding: 15px;
                border-bottom: 1px solid #eee;
            }}

            tr:hover {{ background: #f9f9f9; }}

            /* Footer and Copyright */
            footer {{
                text-align: center;
                margin-top: 50px;
                padding: 20px;
                color: var(--primary);
                font-size: 0.9rem;
            }}

            .copyright {{
                font-weight: bold;
                margin-bottom: 5px;
            }}

            .dev-tag {{
                font-size: 0.75rem;
                opacity: 0.7;
            }}

            /* Responsive Table Wrapper */
            .table-responsive {{
                overflow-x: auto;
            }}

            /* Notification Badge */
            .badge {{
                padding: 4px 8px;
                border-radius: 4px;
                font-size: 0.8rem;
                font-weight: bold;
            }}
            .badge-pass {{ background: #d4edda; color: #155724; }}
            .badge-fail {{ background: #f8d7da; color: #721c24; }}

        </style>
    </head>
    <body>
    """

def get_html_footer():
    """
    Dynamic footer with dynamic year for the copyright notice.
    """
    year = datetime.datetime.now().year
    return f"""
        </div> <!-- End Container -->
        
        <footer>
            <div class="copyright">
                &copy; {year} KAFUMBWE GRADE BOOK SYSTEM. All Rights Reserved.
            </div>
            <div class="dev-tag">
                Official School Management Portal | Version 3.0.1
            </div>
            <div style="margin-top:10px;">
                <small>Developed for Kafumbwe Secondary School Excellence Initiatives</small>
            </div>
        </footer>
    </body>
    </html>
    """

def get_nav(session_obj):
    """
    Generates navigation based on user session.
    """
    if not session_obj or 'role' not in session_obj:
        return ""
    
    role_badge = f'<span class="badge badge-pass" style="margin-left:10px;">{session_obj["role"].upper()}</span>'
    
    nav = f"""
    <div class="top-nav">
        <div><strong>KAFUMBWE PORTAL</strong> {role_badge}</div>
        <div>
            <a href="/dashboard">Dashboard</a>
    """
    
    if session_obj['role'] == 'teacher':
        nav += """
            <a href="/teacher">Add Results</a>
            <a href="/manage_students">Students</a>
            <a href="/show_recent_results">Recent Saved Results</a>
        """
    else:
        nav += '<a href="/view_results">My Results</a>'
        
    nav += """
            <a href="/logout" style="color:#ff7675;">Logout</a>
        </div>
    </div>
    """
    return nav

# ==========================================
# FLASK SERVER REQUEST HANDLERS
# ==========================================

def send_html(content):
    full_page = get_html_header() + get_nav(session) + '<div class="container">' + content + '</div>' + get_html_footer()
    return full_page

def render_error(message):
    html = get_html_header("Error") + f"<h2>Error</h2><p>{message}</p><a href='/'>Back Home</a>" + get_html_footer()
    return html

@app.route('/')
def render_home():
    # Placeholder for School Logo
    logo_svg = """
    <svg class="welcome-image" viewBox="0 0 24 24" fill="none" stroke="#27ae60" stroke-width="2">
        <path d="M22 10v6M2 10l10-5 10 5-10 5z"/>
        <path d="M6 12v5c3 3 9 3 12 0v-5"/>
    </svg>
    """
    content = f"""
    <style>
        .container {{
            width: 100%;    /* Fill horizontally */
            max-width: none;
            margin: 0;
            padding: 0;
            border-radius: 0;
            min-height: 80vh;
            background: url('/myphoto.jpg') no-repeat center center;
            background-size: cover;
            border: none;
            position: relative;
            display: flex;
            flex-direction: column;
            justify-content: center;
            align-items: center;
            overflow: hidden;
        }}
        .container::before {{
            content: '';
            position: absolute;
            top: 0; left: 0; right: 0; bottom: 0;
            background: rgba(0, 0, 0, 0.6); /* Dark overlay for better and professional text contrast */
            z-index: 1;
            border-radius: 0; /* Matching the container border radius */
        }}
        .welcome-hero {{
            background: transparent;
            padding: 40px;
            margin: 0;
            text-align: center;
            z-index: 2; /* Ensure it stays above the overlay */
            position: relative;
            width: 100%;
        }}
        .welcome-hero h1 {{
            color: #ffffff !important;
            font-size: 2.8rem;
            letter-spacing: 2px;
            margin-bottom: 20px;
            text-shadow: 2px 2px 8px rgba(0, 0, 0, 0.8);
        }}
        .welcome-hero p {{
            color: #e0e0e0 !important;
            font-size: 1.2rem;
            font-weight: 300;
            margin-bottom: 30px;
            text-shadow: 1px 1px 5px rgba(0, 0, 0, 0.8);
        }}
        .welcome-hero small {{
            color: #cccccc !important;
            text-shadow: 1px 1px 4px rgba(0, 0, 0, 0.8);
        }}
        .action-buttons {{
            display: flex;
            justify-content: center;
            gap: 20px;
            flex-wrap: wrap;
            margin-top: 40px;
        }}
        .action-buttons .btn {{
            padding: 15px 35px;
            font-size: 1.1rem;
            border-radius: 50px; /* Pillow-shaped professional buttons */
            text-transform: uppercase;
            letter-spacing: 1px;
            box-shadow: 0 4px 15px rgba(0, 0, 0, 0.3);
            transition: transform 0.3s ease, box-shadow 0.3s ease;
        }}
        .action-buttons .btn:hover {{
            transform: translateY(-3px);
            box-shadow: 0 6px 20px rgba(0, 0, 0, 0.5);
        }}
        .separator {{
            margin-top: 50px;
            border-top: 1px solid rgba(255, 255, 255, 0.2);
            padding-top: 20px;
            width: 80%;
            margin-left: auto;
            margin-right: auto;
        }}
    </style>
    <div class="welcome-hero">
        {logo_svg}
        <h1>KAFUMBWE GRADE BOOK SYSTEM</h1>
        <p>Welcome to the official academic record management system of Kafumbwe.</p>
        <div class="action-buttons">
            <a href="/login" class="btn btn-primary">Teacher Portal Login</a>
            <a href="/view_results" class="btn btn-secondary">Check Student Results</a>
        </div>
        <div class="separator">
            <p><small style="opacity: 0.8;">Authorized personnel only. Please ensure your credentials are kept secure.</small></p>
            <p><small style="opacity: 0.9; font-weight: bold; letter-spacing: 1px;">-- JJ.SAKALA</small></p>
        </div>
    </div>
    """
    return send_html(content)

@app.route('/myphoto.jpg')
def serve_photo():
    try:
        current_dir = os.path.dirname(os.path.abspath(__file__))
        photo_path = os.path.join(current_dir, 'myphoto.jpg')
        return send_file(photo_path, mimetype='image/jpeg')
    except Exception:
        return render_error("File not found"), 404

@app.route('/login', methods=['GET', 'POST'])
def render_login():
    if request.method == 'POST':
        user = request.form.get('username', '')
        pw = request.form.get('password', '')
        
        row = execute_query("SELECT UserID, Username, Role FROM Teachers WHERE Username=? AND Password=?", (user, pw), fetch='one')
        
        if row:
            session['user_id'] = row[0]
            session['username'] = row[1]
            session['role'] = row[2]
            return redirect("/dashboard")
        else:
            return redirect("/login?error=1")

    # GET Request
    content = """
    <div style="max-width:400px; margin:0 auto;">
        <h2 style="text-align:center;">Staff Login</h2>
        <form method="post" action="/login">
            <div class="form-group">
                <label>Username</label>
                <input type="text" name="username" required placeholder="Enter username">
            </div>
            <div class="form-group">
                <label>Password</label>
                <input type="password" name="password" id="passInput" required placeholder="Enter password">
            </div>
            <div style="margin:10px 0;">
                <input type="checkbox" onclick="var x = document.getElementById('passInput'); x.type = x.type === 'password' ? 'text' : 'password';"> Show Password
            </div>
            <button type="submit" class="btn btn-primary" style="width:100%;">Sign In</button>
        </form>
        <p style="text-align:center; margin-top:20px;"><a href="/">Back to Landing Page</a></p>
    </div>
    """
    return send_html(content)

@app.route('/logout')
def logout():
    session.clear()
    return redirect("/login")

@app.route('/dashboard')
def render_dashboard():
    if not session.get('role'):
        return redirect("/login")

    # Aggregate Data
    total_students = execute_query("SELECT COUNT(*) FROM Student", fetch='one')[0]
    total_classes = execute_query("SELECT COUNT(*) FROM Class", fetch='one')[0]
    
    avg_score_row = execute_query("SELECT AVG(Score) FROM Results", fetch='one')
    avg_score = avg_score_row[0] if avg_score_row and avg_score_row[0] is not None else 0
    
    at_risk_count = execute_query("SELECT COUNT(*) FROM Results WHERE Score < 50", fetch='one')[0]

    # Detailed Stats
    subject_stats = execute_query("""
        SELECT Subject, AVG(Score) as avg_score 
        FROM Results 
        GROUP BY Subject 
        ORDER BY avg_score DESC
    """, fetch='all')

    top_performers = execute_query("""
        SELECT s.Name, AVG(r.Score) as avg_score
        FROM Student s
        JOIN Results r ON s.StudentID = r.StudentID
        GROUP BY s.StudentID, s.Name
        ORDER BY avg_score DESC
        LIMIT 3
    """, fetch='all')

    subject_html = "".join([f"<tr><td>{s[0]}</td><td>{round(s[1],1)}%</td></tr>" for s in subject_stats])
    top_html = "".join([f"<tr><td>{p[0]}</td><td>{round(p[1],1)}%</td></tr>" for p in top_performers])

    content = f"""
    <h2>Academic Overview</h2>
    <div class="stats-grid">
        <div class="card">
            <h4>Total Pupils</h4>
            <p>{total_students}</p>
        </div>
        <div class="card">
            <h4>Active Classes</h4>
            <p>{total_classes}</p>
        </div>
        <div class="card">
            <h4>System Avg</h4>
            <p>{round(avg_score, 1)}%</p>
        </div>
        <div class="card at-risk">
            <h4>Failing Records</h4>
            <p>{at_risk_count}</p>
        </div>
    </div>

    <div style="display:grid; grid-template-columns: 1fr 1fr; gap:30px;">
        <div>
            <h3>Subject Performance</h3>
            <table>
                <thead><tr><th>Subject</th><th>Average</th></tr></thead>
                <tbody>{subject_html if subject_html else "<tr><td colspan='2'>No data</td></tr>"}</tbody>
            </table>
        </div>
        <div>
            <h3>Honor Roll (Top 3)</h3>
            <table>
                <thead><tr><th>Name</th><th>Average</th></tr></thead>
                <tbody>{top_html if top_html else "<tr><td colspan='2'>No data</td></tr>"}</tbody>
            </table>
        </div>
    </div>
    """
    return send_html(content)

@app.route('/teacher')
def render_teacher_entry():
    if session.get('role') != 'teacher':
        return render_error("Access Denied"), 403

    conn = sqlite3.connect("gradesystem.db")
    classes = conn.execute("SELECT ClassID, ClassName FROM Class").fetchall()
    conn.close()

    class_options = "".join([f'<option value="{c[0]}">{c[1]}</option>' for c in classes])

    content = f"""
    <h2>New Grade Entry</h2>
    <p>Use the form below to register a student and record their academic results.</p>
    
    <form method="post" action="/teacher/add_results">
        <div style="display:grid; grid-template-columns: 1fr 1fr; gap:20px;">
            <div class="form-group">
                <label>Exam Number</label>
                <input type="text" name="exam_number" required placeholder="e.g. EX001">
            </div>
            <div class="form-group">
                <label>Student Full Name</label>
                <input type="text" name="name" required placeholder="Full Name">
            </div>
        </div>
        
        <div style="display:grid; grid-template-columns: 1fr 1fr 1fr; gap:20px;">
            <div class="form-group">
                <label>Class/Grade</label>
                <select name="class_id" required>
                    {class_options}
                </select>
            </div>
            <div class="form-group">
                <label>Academic Term</label>
                <select name="term" required>
                    <option>Term 1</option>
                    <option>Term 2</option>
                    <option>Term 3</option>
                </select>
            </div>
            <div class="form-group">
                <label>Academic Year</label>
                <input type="number" name="year" required min="2000" max="2100" value="{datetime.datetime.now().year}">
            </div>
        </div>

        <h3 style="margin-top:30px; border-bottom:1px solid #ddd; padding-bottom:10px;">Subject Scores</h3>
        <div id="score-rows">
            <div style="display:flex; gap:10px; margin-bottom:10px;">
                <input type="text" name="subject[]" placeholder="Subject Name" required style="flex:2;">
                <input type="number" name="score[]" placeholder="Score (0-100)" min="0" max="100" required style="flex:1;">
                <button type="button" onclick="this.parentElement.remove()" class="btn btn-danger">X</button>
            </div>
        </div>
        
        <button type="button" onclick="addScoreRow()" class="btn btn-secondary" style="margin-bottom:20px;">+ Add Another Subject</button>
        <hr>
        <button type="submit" class="btn btn-primary">Save All Records</button>
    </form>

    <script>
        function addScoreRow() {{
            const container = document.getElementById('score-rows');
            const div = document.createElement('div');
            div.style.display = 'flex';
            div.style.gap = '10px';
            div.style.marginBottom = '10px';
            div.innerHTML = `
                <input type="text" name="subject[]" placeholder="Subject Name" required style="flex:2;">
                <input type="number" name="score[]" placeholder="Score (0-100)" min="0" max="100" required style="flex:1;">
                <button type="button" onclick="this.parentElement.remove()" class="btn btn-danger">X</button>
            `;
            container.appendChild(div);
        }}
    </script>
    """
    return send_html(content)

@app.route('/show_recent_results')
def render_recent_results():
    if not session.get('role'): return redirect("/login")

    conn = sqlite3.connect("gradesystem.db")
    cursor = conn.cursor()

    # Fetch students for selector
    cursor.execute("SELECT StudentID, Name, ExamNumber FROM Student ORDER BY Name")
    students = cursor.fetchall()

    student_id = request.args.get('student_id', type=int)

    results_html = ""
    header_html = ""
    table_headers = ""

    if student_id:
        cursor.execute("SELECT Name, ExamNumber FROM Student WHERE StudentID = ?", (student_id,))
        srow = cursor.fetchone()
        if srow:
            sel_name, sel_exam = srow
            header_html = f"<h3 style='margin-top:20px;'>Recent Results for <strong>{sel_name}</strong> ({sel_exam})</h3>"
        
        cursor.execute("""
            SELECT r.ResultID, r.Subject, r.Score, r.Term, r.Year, t.Username, c.ClassName
            FROM Results r
            LEFT JOIN Teachers t ON r.TeacherID = t.UserID
            LEFT JOIN Student s ON r.StudentID = s.StudentID
            LEFT JOIN Class c ON s.ClassID = c.ClassID
            WHERE r.StudentID = ?
            ORDER BY r.Year DESC, r.Term DESC, r.Subject ASC
            LIMIT 50
        """, (student_id,))
        rows = cursor.fetchall()
        if rows:
            for rid, subject, score, term, year, teacher, class_name in rows:
                teacher_name = teacher if teacher else "Unknown"
                badge = "badge-pass" if score >= 50 else "badge-fail"
                year_val = year if year else 2026
                del_form = f"""
                <form method="post" action="/teacher/delete_result" style="display:inline; margin:0;" onsubmit="return confirm('Delete this result?')">
                    <input type="hidden" name="result_id" value="{rid}">
                    <button type="submit" class="btn btn-danger" style="padding:4px 8px; font-size:0.8rem; height:auto; margin:0;">Del</button>
                </form>
                """
                results_html += f"<tr><td>{subject}</td><td><span class='badge {badge}'>{score}%</span></td><td>{term}</td><td>{year_val}</td><td>{class_name}</td><td>{teacher_name}</td><td>{del_form}</td></tr>"
        else:
            results_html = "<tr><td colspan='7' style='padding:15px; text-align:center;'>No results for this pupil yet.</td></tr>"
        table_headers = "<th>Subject</th><th>Score</th><th>Term</th><th>Year</th><th>Class</th><th>Submitted By</th><th>Action</th>"

    # Build student selector
    options_html = "<option value=''>-- All Pupils --</option>"
    for sid, name, exam in students:
        sel = " selected" if student_id and sid == student_id else ""
        options_html += f"<option value='{sid}'{sel}>{name} ({exam})</option>"

    # Build pupil cards
    students_cards_html = ""
    if students:
        students_cards_html += "<div style='display:grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap:20px; margin-top:0px;'>"
        role = session.get('role')
        for sid, name, exam in students:
            students_cards_html += (
                "<div style='background:#eaf4fe; padding:20px; border-radius:8px; box-shadow:0 2px 6px rgba(0,0,0,0.06);'>"
                f"<h4 style='margin:0 0 10px 0; color:#1976d2; font-size:1.1rem;'>Check Results for {name}</h4>"
                f"<p style='margin:0 0 15px 0; color:#555;'>Exam: {exam}</p>"
                f"<a href='/show_recent_results?student_id={sid}#recent-results-table' style='display:inline-block; padding:8px 16px; background:#2196F3; color:#fff; text-decoration:none; border-radius:6px; margin-right:8px; font-weight:bold;'>View</a>"
                + (f"<a href='/teacher/edit_student?student_id={sid}#edit-student-form' style='display:inline-block; padding:8px 16px; background:#ff9800; color:#fff; text-decoration:none; border-radius:6px; font-weight:bold;'>Edit</a>" if role == 'teacher' else "")
                + "</div>"
            )
        students_cards_html += "</div>"
    
    conn.close()

    table_css = ""
    if student_id:
        table_css = f"""
        <div id="recent-results-table" style="margin-top:20px;" class="table-responsive">
            {header_html}
            <table style="width:100%; border-collapse:collapse; margin-top:10px;">
                <thead><tr style="background-color:#f2f2f2;">{table_headers}</tr></thead>
                <tbody>{results_html}</tbody>
            </table>
        </div>
        """

    content = f"""
    <div style='display:flex; justify-content:space-between; align-items:flex-start; margin-bottom: 30px; flex-wrap:wrap; gap:20px;'>
        <div style="display:flex; gap:10px;">
            <a href="/dashboard" class="btn" style="background:#2196F3; color:#fff; padding:10px 15px; font-weight:bold; border-radius:4px;">Back to Teacher Dashboard</a>
            <a href="/show_recent_results" class="btn" style="background:#9e9e9e; color:#fff; padding:10px 15px; font-weight:bold; border-radius:4px;">Show All</a>
        </div>
        <div style="background:#fff; padding:20px; border-radius:8px; box-shadow:0 2px 5px rgba(0,0,0,0.1); min-width:250px;">
            <form method='get' action='/show_recent_results' style='margin:0;'>
                <label style='font-weight:600; display:block; margin-bottom:10px; color:#555;'>Filter by Pupil:</label>
                <select name='student_id' style='padding:10px; border-radius:6px; border:1px solid #ccc; width:100%; background:#fff;' onchange='this.form.submit()'>
                    {options_html}
                </select>
                <noscript><button type="submit" class="btn btn-primary" style="margin-top:10px;">View</button></noscript>
            </form>
        </div>
    </div>
    
    {students_cards_html}

    {table_css}

    <div style="margin-top: 40px; text-align: left;">
        <a href="/logout" class="btn" style="background:#f44336; color:#fff; font-weight:bold; padding:10px 20px; border-radius:4px;">Logout</a>
    </div>
    """
    return send_html(content)

@app.route('/view_results')
def render_pupil_search():
    exam_number = request.args.get('exam_number')
    class_id = request.args.get('class_id')

    conn = sqlite3.connect("gradesystem.db")
    classes = conn.execute("SELECT ClassID, ClassName FROM Class").fetchall()
    class_options = "".join([f'<option value="{c[0]}">{c[1]}</option>' for c in classes])

    result_view = ""
    if exam_number and class_id:
        cursor = conn.cursor()
        cursor.execute("SELECT StudentID, Name FROM Student WHERE ExamNumber=? AND ClassID=?", (exam_number, class_id))
        student = cursor.fetchone()
        
        if student:
            sid, sname = student
            cursor.execute("""
                SELECT Subject, Score, Term, Year, t.FullName 
                FROM Results r
                LEFT JOIN Teachers t ON r.TeacherID = t.UserID
                WHERE StudentID = ? 
                ORDER BY Year DESC, Term ASC, Subject ASC
            """, (sid,))
            recs = cursor.fetchall()
            
            rows = ""
            total = 0
            for rec in recs:
                subj, score, term, year, instructor = rec
                total += score
                badge = "badge-pass" if score >= 50 else "badge-fail"
                year_val = year if year else 2026
                rows += f"<tr><td>{subj}</td><td><span class='badge {badge}'>{score}%</span></td><td>{term}</td><td>{year_val}</td><td>{instructor if instructor else 'Unknown'}</td></tr>"
            
            avg = total / len(recs) if recs else 0
            result_view = f"""
            <div style="background:#fff; padding:20px; border-radius:10px; margin-top:30px; border:1px solid #ddd;">
                <h3>Report for {sname}</h3>
                <table>
                    <thead><tr><th>Subject</th><th>Score</th><th>Term</th><th>Year</th><th>Instructor</th></tr></thead>
                    <tbody>{rows}</tbody>
                </table>
                <p style="font-weight:bold; font-size:1.2rem;">Cumulative Average: {round(avg, 1)}%</p>
            </div>
            """
        else:
            result_view = "<p style='color:red; margin-top:20px;'>No student found with those details.</p>"

    conn.close()

    content = f"""
    <h2>Student Result Inquiry</h2>
    <p>Enter your examination number and select your current grade to view your performance report.</p>
    <form method="get" action="/view_results">
        <div style="display:grid; grid-template-columns: 1fr 1fr; gap:20px;">
            <div class="form-group">
                <label>Examination Number</label>
                <input type="text" name="exam_number" required placeholder="e.g. 1709">
            </div>
            <div class="form-group">
                <label>Your Class</label>
                <select name="class_id" required>
                    <option value="">-- Choose --</option>
                    {class_options}
                </select>
            </div>
        </div>
        <button type="submit" class="btn btn-primary">Retrieve Results</button>
    </form>
    {result_view}
    """
    return send_html(content)

@app.route('/manage_students')
def render_manage_students():
    if session.get('role') != 'teacher': return render_error("Unauthorized"), 403
    
    conn = sqlite3.connect("gradesystem.db")
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT s.StudentID, s.Name, s.ExamNumber, c.ClassName 
        FROM Student s 
        LEFT JOIN Class c ON s.ClassID = c.ClassID
    """)
    students = cursor.fetchall()
    
    classes = cursor.execute("SELECT ClassID, ClassName FROM Class").fetchall()
    class_opts = "".join([f'<option value="{c[0]}">{c[1]}</option>' for c in classes])
    
    rows = ""
    for s in students:
        rows += f"""
        <tr>
            <td>{s[1]}</td>
            <td>{s[2]}</td>
            <td>{s[3]}</td>
            <td>
                <a href="/teacher/edit_student?student_id={s[0]}" class="btn btn-secondary" style="padding:5px 10px; font-size:0.8rem;">Edit</a>
                <form method="post" action="/admin/delete_student" style="display:inline;">
                    <input type="hidden" name="student_id" value="{s[0]}">
                    <button type="submit" class="btn btn-danger" style="padding:5px 10px; font-size:0.8rem;">Delete</button>
                </form>
            </td>
        </tr>
        """
        
    content = f"""
    <h2>Student Directory</h2>
    <div style="display:grid; grid-template-columns: 2fr 1fr; gap:30px;">
        <div>
            <table>
                <thead><tr><th>Name</th><th>Exam #</th><th>Class</th><th>Action</th></tr></thead>
                <tbody>{rows}</tbody>
            </table>
        </div>
        <div style="background:#f1f2f6; padding:20px; border-radius:10px;">
            <h3>Add New Student</h3>
            <form method="post" action="/admin/add_student">
                <div class="form-group"><label>Full Name</label><input type="text" name="name" required></div>
                <div class="form-group"><label>Exam ID</label><input type="text" name="exam_number" required></div>
                <div class="form-group"><label>Class</label><select name="class_id">{class_opts}</select></div>
                <button type="submit" class="btn btn-primary" style="width:100%;">Register Student</button>
            </form>
        </div>
    </div>
    """
    conn.close()
    return send_html(content)

@app.route('/teacher/edit_student')
def render_edit_student():
    if session.get('role') != 'teacher': return render_error("Access Denied"), 403
    
    student_id = request.args.get('student_id')
    if not student_id: return redirect("/manage_students")
    
    conn = sqlite3.connect("gradesystem.db")
    cursor = conn.cursor()
    
    cursor.execute("SELECT StudentID, Name, ExamNumber, ClassID FROM Student WHERE StudentID=?", (student_id,))
    s = cursor.fetchone()
    
    cursor.execute("SELECT ResultID, Subject, Score, Term, Year FROM Results WHERE StudentID=?", (student_id,))
    results = cursor.fetchall()
    
    res_rows = ""
    for r in results:
        rid, subject, score, term, year = r
        term_options = "".join([
            f'<option value="{t}"{" selected" if term == t else ""}>{t}</option>'
            for t in ["Term 1", "Term 2", "Term 3"]
        ])
        year_val = year if year else 2026
        
        res_rows += f"""
        <div style="display:flex; gap:15px; margin-bottom:15px; align-items:center; flex-wrap:wrap; border-bottom:1px dashed #ccc; padding-bottom:15px;">
            <input type="hidden" name="result_id[]" value="{rid}">
            
            <div style="flex:2; min-width:150px;">
                <label style="font-size:0.85rem; font-weight:600; display:block; margin-bottom:5px; color:#555;">Subject</label>
                <input type="text" name="subject[]" value="{subject}" required>
            </div>
            
            <div style="flex:1; min-width:80px;">
                <label style="font-size:0.85rem; font-weight:600; display:block; margin-bottom:5px; color:#555;">Score</label>
                <input type="number" name="score[]" value="{score}" min="0" max="100" required>
            </div>
            
            <div style="flex:1.5; min-width:120px;">
                <label style="font-size:0.85rem; font-weight:600; display:block; margin-bottom:5px; color:#555;">Term</label>
                <select name="term[]" required>
                    {term_options}
                </select>
            </div>
            
            <div style="flex:1; min-width:80px;">
                <label style="font-size:0.85rem; font-weight:600; display:block; margin-bottom:5px; color:#555;">Year</label>
                <input type="number" name="year[]" value="{year_val}" min="2000" max="2100" required>
            </div>
        </div>
        """
        
    content = f"""
    <h2>Correction Portal: {s[1]}</h2>
    <form id="edit-student-form" method="post" action="/teacher/edit_result">
        <input type="hidden" name="student_id" value="{s[0]}">
        <h3>Update Results</h3>
        {res_rows if res_rows else "<p>No results recorded for this student.</p>"}
        <hr>
        <button type="submit" class="btn btn-primary">Apply Changes</button>
        <a href="/manage_students" class="btn btn-secondary">Cancel</a>
    </form>
    """
    conn.close()
    return send_html(content)

# POST ENDPOINTS
@app.route('/teacher/add_results', methods=['POST'])
def handle_add_results():
    exam = request.form.get('exam_number', '')
    name = request.form.get('name', '')
    cid = request.form.get('class_id', '')
    term = request.form.get('term', '')
    year_val = request.form.get('year', '')
    if not year_val:
        year = datetime.datetime.now().year
    else:
        try:
            year = int(year_val)
        except ValueError:
            year = datetime.datetime.now().year

    subjects = request.form.getlist('subject[]')
    scores = request.form.getlist('score[]')
    tid = session.get('user_id')

    conn = sqlite3.connect("gradesystem.db")
    cursor = conn.cursor()
    
    # Upsert Student
    cursor.execute("SELECT StudentID FROM Student WHERE ExamNumber=?", (exam,))
    row = cursor.fetchone()
    if row:
        sid = row[0]
    else:
        cursor.execute("INSERT INTO Student (ExamNumber, Name, ClassID) VALUES (?, ?, ?)", (exam, name, cid))
        sid = cursor.lastrowid
        
    # Add Results
    for subj, score in zip(subjects, scores):
        cursor.execute("INSERT INTO Results (StudentID, Subject, Score, Term, Year, TeacherID) VALUES (?, ?, ?, ?, ?, ?)",
                       (sid, subj, score, term, year, tid))
    
    conn.commit()
    conn.close()
    return redirect("/show_recent_results")

@app.route('/teacher/edit_result', methods=['POST'])
def handle_edit_results():
    rids = request.form.getlist('result_id[]')
    subjects = request.form.getlist('subject[]')
    scores = request.form.getlist('score[]')
    terms = request.form.getlist('term[]')
    years = request.form.getlist('year[]')
    
    conn = sqlite3.connect("gradesystem.db")
    cursor = conn.cursor()
    for rid, subj, sc, tm, yr in zip(rids, subjects, scores, terms, years):
        try:
            yr_int = int(yr)
        except ValueError:
            yr_int = datetime.datetime.now().year
        cursor.execute("""
            UPDATE Results 
            SET Subject=?, Score=?, Term=?, Year=? 
            WHERE ResultID=?
        """, (subj, sc, tm, yr_int, rid))
    conn.commit()
    conn.close()
    
    student_id = request.form.get('student_id')
    if student_id:
        return redirect(f"/show_recent_results?student_id={student_id}#recent-results-table")
    return redirect("/show_recent_results")

@app.route('/admin/add_student', methods=['POST'])
def handle_add_student():
    name = request.form.get('name', '')
    exam = request.form.get('exam_number', '')
    cid = request.form.get('class_id', '')
    
    conn = sqlite3.connect("gradesystem.db")
    try:
        conn.execute("INSERT INTO Student (Name, ExamNumber, ClassID) VALUES (?, ?, ?)", (name, exam, cid))
        conn.commit()
    except:
        pass
    finally:
        conn.close()
    return redirect("/manage_students")

@app.route('/admin/delete_student', methods=['POST'])
def handle_delete_student():
    sid = request.form.get('student_id')
    if sid:
        conn = sqlite3.connect("gradesystem.db")
        conn.execute("DELETE FROM Student WHERE StudentID=?", (sid,))
        conn.commit()
        conn.close()
    return redirect("/manage_students")

@app.route('/teacher/delete_result', methods=['POST'])
def handle_delete_result():
    rid = request.form.get('result_id')
    if rid:
        conn = sqlite3.connect("gradesystem.db")
        conn.execute("DELETE FROM Results WHERE ResultID=?", (rid,))
        conn.commit()
        conn.close()
    return redirect("/show_recent_results")

# ==========================================
# MAIN EXECUTION THREAD
# ==========================================

def run_server():
    """
    Main entry point for the Grade Book System.
    """
    # Create DB if it doesn't exist or re-seed it
    init_db()
    
    PORT = int(os.environ.get("PORT", 3004))
    
    print("-" * 50)
    print("KAFUMBWE GRADE BOOK SYSTEM (FLASK)")
    print("-" * 50)
    print(f"Flask Server starting on port {PORT}...")
    print(f"Access the system via: http://localhost:{3004}")
    print("Default Login: admin / admin123")
    print("-" * 50)

    # Note: Setting debug=True works nicely for dev prototypes, but omitting to match previous exactly.
    app.run(port=PORT, host="0.0.0.0")

if __name__ == "__main__":
    run_server()