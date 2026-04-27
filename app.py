from flask import Flask, render_template, request, redirect, session
import boto3
import uuid
import os
from dotenv import load_dotenv

load_dotenv()

AWS_REGION = os.getenv("AWS_REGION")
SNS_TOPIC_ARN = os.getenv("SNS_TOPIC_ARN")

AWS_ACCESS_KEY = os.getenv("AWS_ACCESS_KEY_ID")
AWS_SECRET_KEY = os.getenv("AWS_SECRET_ACCESS_KEY")

app = Flask(__name__)
app.secret_key = "secretkey"

sns = boto3.client(
    'sns',
    region_name=AWS_REGION,
    aws_access_key_id=AWS_ACCESS_KEY,
    aws_secret_access_key=AWS_SECRET_KEY
)

dynamodb = boto3.resource(
    'dynamodb',
    region_name=AWS_REGION,
    aws_access_key_id=AWS_ACCESS_KEY,
    aws_secret_access_key=AWS_SECRET_KEY
)
users_table = dynamodb.Table('user')
alerts_table = dynamodb.Table('alerts')


# ---------------- STATIC DATA ----------------
LOCATIONS = [
    "Hyderabad",
    "Mumbai",
    "Delhi",
    "Bangalore",
    "Chennai"
]

# ---------------- HOME ----------------
@app.route('/')
def home():
    return render_template('index.html')

# ---------------- USER LOGIN ----------------
@app.route('/user_login', methods=['GET', 'POST'])
def user_login():
    if request.method == 'POST':
        phone = request.form.get('phone')
        password = request.form.get('password')

        response = users_table.get_item(Key={"phone": phone})
        user = response.get("Item")

        if user and user["password"] == password:
            session["user"] = user
            return redirect('/user_dashboard')

        return "Invalid credentials"

    return render_template('user_auth.html', locations=LOCATIONS)

# ---------------- REGISTER ----------------
@app.route('/register', methods=['POST'])
def register():
    phone = request.form.get('phone')
    location = request.form.get('location')
    password = request.form.get('password')

    users_table.put_item(
        Item={
            "phone": phone,
            "location": location,
            "password": password
        }
    )

    session["user"] = {
        "phone": phone,
        "location": location
    }

    return redirect('/user_dashboard')

# ---------------- ADMIN LOGIN ----------------
@app.route('/admin_login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        if request.form.get('username') == "admin" and request.form.get('password') == "admin123":
            session["admin"] = True
            return redirect('/admin_dashboard')

        return "Invalid admin credentials"

    return render_template('admin_login.html')

# ---------------- ADMIN DASHBOARD ----------------

@app.route('/admin_dashboard', methods=['GET', 'POST'])
def admin_dashboard():
    if "admin" not in session:
        return redirect('/admin_login')

    if request.method == 'POST':
        disaster = {
            "alertID": str(uuid.uuid4()),
            "type": request.form.get('type'),
            "location": request.form.get('location'),
            "date": request.form.get('date'),
            "time": request.form.get('time'),
            "severity": request.form.get('severity')
        }

        # ✅ Save to DynamoDB
        alerts_table.put_item(Item=disaster)

        # 🔔 SEND SMS USING SNS TOPIC (BEST WAY)
        try:
            message = f"""
🚨 DISASTER ALERT 🚨
Type: {disaster['type']}
Location: {disaster['location']}
Severity: {disaster['severity']}
Date: {disaster['date']} {disaster['time']}

Stay Safe!
"""

            sns.publish(
                TopicArn=SNS_TOPIC_ARN,
                Message=message
                )

        except Exception as e:
            print("SNS Error:", e)

    # ✅ Fetch all alerts
    response = alerts_table.scan()
    alerts = response.get('Items', [])

    # ✅ Sort latest first
    alerts = sorted(alerts, key=lambda x: x.get("date", ""), reverse=True)

    return render_template(
        'admin_dashboard.html',
        alerts=alerts,
        locations=LOCATIONS
    )

# ---------------- USER DASHBOARD ----------------
@app.route('/user_dashboard')
def user_dashboard():
    if "user" not in session:
        return redirect('/user_login')

    user = session["user"]
    city = user.get("location")

    # ✅ Fetch alerts from DynamoDB
    response = alerts_table.scan()
    alerts = response.get('Items', [])

    # 🔥 Filter by location
    local_alerts = [
        a for a in alerts if a["location"] == city
    ]

    return render_template(
        'user_dashboard.html',
        alerts=alerts,
        local_alerts=local_alerts,
        location=city
    )


# ---------------- PROFILE ----------------
@app.route('/profile')
def profile():
    if "user" not in session:
        return redirect('/user_login')

    return render_template('profile.html', user=session["user"])

# ---------------- LOGOUT ----------------
@app.route('/logout')
def logout():
    session.pop("user", None)
    session.pop("admin", None)
    return redirect('/')

# ---------------- RUN ----------------
if __name__ == "__main__":
    app.run(host='0.0.0.0', port=80, debug=True)

print("REGION:", AWS_REGION)
print("KEY:", AWS_ACCESS_KEY[:4] if AWS_ACCESS_KEY else None)