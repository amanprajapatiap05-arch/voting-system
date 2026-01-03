
from flask import Flask, render_template, request, redirect, url_for, session, flash, make_response
import sqlite3
import re
import csv
import io
import smtplib  
from email.mime.text import MIMEText  

app = Flask(__name__)
app.secret_key = 'supersecretkey'

# --- EMAIL CONFIGURATION ---
# IMPORTANT: You must generate an 'App Password' from Google Account Security settings
SMTP_SERVER = "smtp.gmail.com"
SMTP_PORT = 587
SENDER_EMAIL = "amanprajapati142003@gmail.com"   # <--- Replace with your Gmail
SENDER_PASSWORD = "dfwy dize vasq myhr"   # <--- Replace with your App Password
ADMIN_EMAIL = "amanprajapati142003@gmail.com"    # <--- Where you want to receive alerts


def send_email_notification(subject, body):
    try:
        msg = MIMEText(body)
        msg['Subject'] = subject
        msg['From'] = SENDER_EMAIL
        msg['To'] = ADMIN_EMAIL

        server = smtplib.SMTP(SMTP_SERVER, SMTP_PORT)
        server.starttls()  
        server.login(SENDER_EMAIL, SENDER_PASSWORD)
        server.sendmail(SENDER_EMAIL, ADMIN_EMAIL, msg.as_string())
        server.quit()
        print("Email sent successfully!")
    except Exception as e:
        print(f"Failed to send email: {e}")


def get_db_connection():
    conn = sqlite3.connect('voting.db')
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db_connection()
    c = conn.cursor()
    
    
    c.execute('''CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT,
                    surname TEXT,
                    dob TEXT,
                    age INTEGER,
                    address TEXT,
                    voter_id TEXT UNIQUE,
                    password TEXT,
                    role TEXT
                )''')
    
    
    c.execute('''CREATE TABLE IF NOT EXISTS votes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    voter_id TEXT UNIQUE,
                    candidate TEXT
                )''')
    
    
    try:
        c.execute("INSERT INTO users (name, surname, voter_id, password, role) VALUES (?, ?, ?, ?, ?)", 
                  ('Master Admin', 'System', 'Aman05', 'Aman@8887', 'admin'))
    except sqlite3.IntegrityError:
        pass 
        
    conn.commit()
    conn.close()

init_db()


def validate_password_voterid(text):
    pattern = r"^(?=.*[A-Z])(?=.*\d)(?=.*[@$!%*?&])[A-Za-z\d@$!%*?&]+$"
    return re.match(pattern, text)



@app.route('/')
def home():
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        user_id = request.form['voter_id']
        password = request.form['password']
        role = request.form['role']

        conn = get_db_connection()
        user = conn.execute('SELECT * FROM users WHERE voter_id = ? AND password = ? AND role = ?', 
                            (user_id, password, role)).fetchone()
        conn.close()

        if user:
            session['user_id'] = user['voter_id']
            session['role'] = user['role']
            session['name'] = user['name']
            
            if user['role'] == 'admin':
                return redirect(url_for('admin_dashboard'))
            else:
                return redirect(url_for('vote_page'))
        else:
            flash('Invalid ID, Password or Role! Only Aman05 can login as Admin.')
    
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form['name']
        surname = request.form['surname']
        dob = request.form['dob']
        age = request.form['age']
        address = request.form['address']
        voter_id = request.form['voter_id']
        password = request.form['password']

        
        if not validate_password_voterid(voter_id) or not validate_password_voterid(password):
            flash('Error: ID & Password must have 1 Uppercase, 1 Number, 1 Special Char.')
            return redirect(url_for('register'))

        conn = get_db_connection()
        try:
            
            conn.execute('''INSERT INTO users (name, surname, dob, age, address, voter_id, password, role) 
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?)''',
                         (name, surname, dob, age, address, voter_id, password, 'voter'))
            conn.commit()
            
            
            try:
                email_subject = "New Voter Registration Alert"
                email_body = f"A new user has registered.\n\nName: {name} {surname}\nVoter ID: {voter_id}\n\nPlease check the admin panel."
                send_email_notification(email_subject, email_body)
            except Exception as e:
                print(f"Email Notification Failed: {e}")
            

            flash('Account created successfully!')
            return redirect(url_for('login'))
        except sqlite3.IntegrityError:
            flash('Voter ID already exists!')
        finally:
            conn.close()

    return render_template('register.html')

@app.route('/vote', methods=['GET', 'POST'])
def vote_page():
    if 'user_id' not in session or session['role'] != 'voter':
        return redirect(url_for('login'))

    conn = get_db_connection()
    has_voted = conn.execute('SELECT * FROM votes WHERE voter_id = ?', (session['user_id'],)).fetchone()
    
    if request.method == 'POST' and not has_voted:
        candidate = request.form['candidate']
        conn.execute('INSERT INTO votes (voter_id, candidate) VALUES (?, ?)', (session['user_id'], candidate))
        conn.commit()
        
        
        try:
            email_subject = "New Vote Cast Alert"
            email_body = f"User {session['user_id']} ({session['name']}) has just voted for {candidate}.\n\nCheck Admin Dashboard for details."
            send_email_notification(email_subject, email_body)
        except Exception as e:
            print(f"Email Notification Failed: {e}")
        
        conn.close()
        flash('Vote Submitted!')
        return render_template('vote.html', voted=True)
    
    conn.close()
    return render_template('vote.html', voted=(has_voted is not None))

@app.route('/admin')
def admin_dashboard():
    
    if 'user_id' not in session or session['role'] != 'admin':
        return redirect(url_for('login'))
    
    conn = get_db_connection()
    
    
    users = conn.execute('SELECT * FROM users WHERE role != "admin"').fetchall()
    
    
    
    voting_records = conn.execute('''
        SELECT v.id, v.voter_id, v.candidate, u.name, u.password 
        FROM votes v 
        JOIN users u ON v.voter_id = u.voter_id
    ''').fetchall()
    
    
    votes_all = conn.execute('SELECT * FROM votes').fetchall()
    results = {}
    for vote in votes_all:
        cand = vote['candidate']
        results[cand] = results.get(cand, 0) + 1
        
    conn.close()
    
    
    return render_template('admin.html', users=users, voting_records=voting_records, results=results)

@app.route('/discard/<int:id>')
def discard_vote(id):
    if 'user_id' not in session or session['role'] != 'admin':
        return redirect(url_for('login'))
    conn = get_db_connection()
    conn.execute('DELETE FROM votes WHERE id = ?', (id,))
    conn.commit()
    conn.close()
    return redirect(url_for('admin_dashboard'))

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

if __name__ == '__main__':
    app.run(debug=True)