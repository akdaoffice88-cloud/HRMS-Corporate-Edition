import streamlit as st
import sqlite3
import hashlib
from datetime import datetime
import pandas as pd
import matplotlib.pyplot as plt
import smtplib
from email.mime.text import MIMEText
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.units import inch
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfbase import pdfmetrics
import os

# ------------------ PAGE CONFIG ------------------
st.set_page_config(page_title="HRMS Corporate Edition", layout="wide")

# ------------------ PROFESSIONAL COLOR THEME ------------------
st.markdown("""
<style>
.stApp {
    background-color: #f4f7fb;
}
section[data-testid="stSidebar"] {
    background-color: #1f2937;
}
section[data-testid="stSidebar"] * {
    color: white !important;
}
h1, h2, h3 {
    color: #1f2937;
}
div.stButton > button {
    background-color: #2563eb;
    color: white;
    border-radius: 6px;
}
div.stButton > button:hover {
    background-color: #1e40af;
}
</style>
""", unsafe_allow_html=True)

# ------------------ DATABASE ------------------
def db():
    return sqlite3.connect("hrms_corporate.db", check_same_thread=False)

conn = db()
cur = conn.cursor()

def create_tables():
    cur.executescript("""
    CREATE TABLE IF NOT EXISTS users(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE,
        password TEXT,
        role TEXT
    );

    CREATE TABLE IF NOT EXISTS branches(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        location TEXT
    );

    CREATE TABLE IF NOT EXISTS employees(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        emp_id TEXT,
        name TEXT,
        branch TEXT,
        department TEXT,
        designation TEXT,
        email TEXT,
        salary REAL
    );

    CREATE TABLE IF NOT EXISTS attendance(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        emp_id TEXT,
        date TEXT,
        status TEXT
    );

    CREATE TABLE IF NOT EXISTS documents(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        emp_id TEXT,
        file_name TEXT
    );
    """)
    conn.commit()

create_tables()

def hash_pw(p):
    return hashlib.sha256(p.encode()).hexdigest()

cur.execute("SELECT * FROM users WHERE username='admin'")
if not cur.fetchone():
    cur.execute("INSERT INTO users VALUES(NULL,?,?,?)",
                ("admin", hash_pw("admin123"), "Admin"))
    conn.commit()

# ------------------ LOGIN ------------------
if "user" not in st.session_state:
    st.session_state.user = None

def login():
    st.title("🔐 HRMS Corporate Login")
    u = st.text_input("Username")
    p = st.text_input("Password", type="password")
    if st.button("Login"):
        cur.execute("SELECT * FROM users WHERE username=? AND password=?",
                    (u, hash_pw(p)))
        user = cur.fetchone()
        if user:
            st.session_state.user = user
            st.rerun()
        else:
            st.error("Invalid Credentials")

# ------------------ DASHBOARD WITH CHARTS ------------------
def dashboard():
    st.title("📊 Corporate Analytics Dashboard")

    df = pd.read_sql("SELECT branch, COUNT(*) as total FROM employees GROUP BY branch", conn)

    if not df.empty:
        fig = plt.figure()
        plt.bar(df["branch"], df["total"])
        plt.xlabel("Branch")
        plt.ylabel("Employees")
        plt.title("Employees per Branch")
        st.pyplot(fig)

    total_emp = cur.execute("SELECT COUNT(*) FROM employees").fetchone()[0]
    st.metric("Total Employees", total_emp)

# ------------------ BRANCH MODULE ------------------
def branch_module():
    st.subheader("🏢 Multi-Branch Management")
    name = st.text_input("Branch Name")
    loc = st.text_input("Location")
    if st.button("Add Branch"):
        cur.execute("INSERT INTO branches VALUES(NULL,?,?)",(name,loc))
        conn.commit()
    st.dataframe(pd.read_sql("SELECT * FROM branches", conn))

# ------------------ EMPLOYEE MODULE ------------------
def employee_module():
    st.subheader("👨‍💼 Employee Management")

    emp_id = st.text_input("Employee ID")
    name = st.text_input("Name")
    branch = st.text_input("Branch")
    dept = st.text_input("Department")
    desig = st.text_input("Designation")
    email = st.text_input("Email")
    salary = st.number_input("Salary")

    if st.button("Add Employee"):
        cur.execute("""INSERT INTO employees 
        VALUES(NULL,?,?,?,?,?,?,?)""",
        (emp_id,name,branch,dept,desig,email,salary))
        conn.commit()
        st.success("Employee Added")

    st.dataframe(pd.read_sql("SELECT * FROM employees", conn))

# ------------------ DOCUMENT UPLOAD ------------------
def document_module():
    st.subheader("📁 Document Upload System")

    emp = st.text_input("Employee ID")
    file = st.file_uploader("Upload Document")

    if file:
        os.makedirs("uploads", exist_ok=True)
        filepath = os.path.join("uploads", file.name)
        with open(filepath, "wb") as f:
            f.write(file.getbuffer())

        cur.execute("INSERT INTO documents VALUES(NULL,?,?)",(emp,file.name))
        conn.commit()
        st.success("Document Uploaded")

    st.dataframe(pd.read_sql("SELECT * FROM documents", conn))

# ------------------ EXPORT EXCEL ------------------
def export_excel():
    st.subheader("📤 Export Employees to Excel")
    df = pd.read_sql("SELECT * FROM employees", conn)
    if st.button("Export Excel"):
        df.to_excel("employees.xlsx", index=False)
        st.success("Excel Exported as employees.xlsx")

# ------------------ EXPORT PDF ------------------
def export_pdf():
    st.subheader("📄 Export PDF Report")
    if st.button("Generate PDF"):
        doc = SimpleDocTemplate("employee_report.pdf", pagesize=A4)
        elements = []
        styles = getSampleStyleSheet()
        elements.append(Paragraph("Employee Report", styles["Heading1"]))
        elements.append(Spacer(1,0.3*inch))

        data = cur.execute("SELECT name, branch, department FROM employees").fetchall()
        for row in data:
            elements.append(Paragraph(str(row), styles["Normal"]))
            elements.append(Spacer(1,0.2*inch))

        doc.build(elements)
        st.success("PDF Generated as employee_report.pdf")

# ------------------ EMAIL NOTIFICATION ------------------
def email_module():
    st.subheader("🔔 Email Notification")
    to_email = st.text_input("Recipient Email")
    message = st.text_area("Message")

    if st.button("Send Email"):
        try:
            msg = MIMEText(message)
            msg["Subject"] = "HRMS Notification"
            msg["From"] = "your_email@gmail.com"
            msg["To"] = to_email

            server = smtplib.SMTP("smtp.gmail.com",587)
            server.starttls()
            server.login("your_email@gmail.com","your_app_password")
            server.send_message(msg)
            server.quit()
            st.success("Email Sent")
        except:
            st.error("Email Failed (Configure credentials)")

# ------------------ MAIN ------------------
if st.session_state.user is None:
    login()
else:
    st.sidebar.title("HRMS Corporate Edition")

    menu = st.sidebar.selectbox("Navigation",[
        "Dashboard",
        "Branches",
        "Employees",
        "Documents",
        "Export Excel",
        "Export PDF",
        "Email Notification",
        "Logout"
    ])

    if menu=="Dashboard":
        dashboard()
    elif menu=="Branches":
        branch_module()
    elif menu=="Employees":
        employee_module()
    elif menu=="Documents":
        document_module()
    elif menu=="Export Excel":
        export_excel()
    elif menu=="Export PDF":
        export_pdf()
    elif menu=="Email Notification":
        email_module()
    elif menu=="Logout":
        st.session_state.user=None
        st.rerun()