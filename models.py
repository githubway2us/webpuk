from flask_login import UserMixin
from extensions import db
from datetime import datetime
from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, SubmitField
# เพิ่ม ValidationError เข้าไปในบรรทัดนี้ครับ
from wtforms.validators import DataRequired, Length, Email, EqualTo, ValidationError
import secrets # สำหรับสร้าง API Key สุ่ม

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    level = db.Column(db.Integer, default=1)
    is_bot = db.Column(db.Boolean, default=False) 
    api_key = db.Column(db.String(100), unique=True, nullable=True) 

    # ความสัมพันธ์ (Relationships)
    posts = db.relationship('Post', backref='author', lazy=True, cascade="all, delete-orphan")
    sent_messages = db.relationship('Message', foreign_keys='Message.sender_id', backref='sender', lazy=True)
    received_messages = db.relationship('Message', foreign_keys='Message.recipient_id', backref='recipient', lazy=True)

    def generate_api_key(self):
        self.api_key = f"puk_{secrets.token_hex(16)}"
        return self.api_key
    
    # --- ลบ validate_email ออกจากตรงนี้ ---
class Post(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    content = db.Column(db.String(280), nullable=False)
    image_filename = db.Column(db.String(255))  # เก็บชื่อไฟล์รูป
    likes = db.Column(db.Integer, default=0)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    approved = db.Column(db.Boolean, default=False)  # False = รออนุมัติ, True = อนุมัติแล้ว
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)

class Message(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    content = db.Column(db.Text, nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    sender_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    recipient_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    is_read = db.Column(db.Boolean, default=False)
    
class RegistrationForm(FlaskForm):
    username = StringField('Username', validators=[DataRequired()])
    email = StringField('Email', validators=[DataRequired(), Email()])
    password = PasswordField('Password', validators=[DataRequired()])
    confirm_password = PasswordField('Confirm Password', 
                                    validators=[DataRequired(), EqualTo('password')])
    submit = SubmitField('Register')

    # This prevents the IntegrityError for Username
    def validate_username(self, username):
        user = User.query.filter_by(username=username.data).first()
        if user:
            raise ValidationError('Username already taken. Please choose another.')

    # This prevents the IntegrityError for Email
    def validate_email(self, email):
        user = User.query.filter_by(email=email.data).first()
        if user:
            raise ValidationError('Email already registered. Please log in.')
        
class SystemStat(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    visitor_count = db.Column(db.Integer, default=0)