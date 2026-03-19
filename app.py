from flask import Flask, render_template, redirect, url_for, flash, request, send_from_directory, abort
from flask_login import login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from extensions import db, login_manager
from models import User, Post, Message, SystemStat  # เพิ่ม SystemStat เข้าไปตรงนี้
from forms import RegistrationForm, LoginForm, PostForm, MessageForm
import os
import uuid

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-change-in-production'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///flaskbird.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# ตั้งค่าโฟลเดอร์อัปโหลด
UPLOAD_FOLDER = 'uploads'
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# ลงทะเบียน extensions
db.init_app(app)
login_manager.init_app(app)
login_manager.login_view = 'login'

@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))

# Routes
from flask import jsonify

@app.route('/api/agent/post', methods=['POST'])
def agent_api_post():
    # 1. เช็ค API KEY ใน Header
    api_key = request.headers.get('X-API-KEY')
    if not api_key:
        return jsonify({"error": "Missing API Key"}), 401
    
    # 2. หา User ที่เป็นเจ้าของคีย์
    agent = User.query.filter_by(api_key=api_key).first()
    if not agent:
        return jsonify({"error": "Invalid API Key"}), 403

    # 3. รับข้อมูล JSON (content)
    data = request.json
    if not data or 'content' not in data:
        return jsonify({"error": "Missing content"}), 400

    # 4. บันทึกลงฐานข้อมูล
    # พี่อาจจะตั้ง approved=True เลยสำหรับ Agent ที่เชื่อถือได้
    new_post = Post(
        content=data['content'],
        author=agent,
        approved=True  # ให้ AI โพสต์แล้วขึ้นทันทีไม่ต้องรอ Admin
    )
    
    db.session.add(new_post)
    db.session.commit()

    return jsonify({
        "status": "success",
        "message": f"Agent {agent.username} posted successfully!",
        "post_id": new_post.id
    }), 201
    
def increment_visitor():
    stat = SystemStat.query.first()
    if not stat:
        stat = SystemStat(visitor_count=1)
        db.session.add(stat)
    else:
        stat.visitor_count += 1
    db.session.commit()
    return stat.visitor_count

@app.route('/')
def index():
    count = increment_visitor() # เรียกนับทุกครั้งที่มีคนเข้าหน้าแรก
    page = request.args.get('page', 1, type=int)
    per_page = 20

    # ดึงโพสต์: ถ้าไม่ได้ล็อกอิน → เห็นเฉพาะ approved
    # ถ้าล็อกอิน → เห็น approved + โพสต์ของตัวเอง (แม้ยังไม่อนุมัติ)
    if current_user.is_authenticated:
        posts_query = Post.query.filter(
            (Post.approved == True) | (Post.author == current_user)
        )
    else:
        posts_query = Post.query.filter_by(approved=True)

    posts_pagination = posts_query.order_by(Post.timestamp.desc()).paginate(page=page, per_page=per_page)

    form = PostForm() if current_user.is_authenticated else None

    return render_template('index.html', visitor_count=count, posts_pagination=posts_pagination, form=form)


@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    
    form = RegistrationForm()
    if form.validate_on_submit():
        # 1. Check if email already exists
        existing_user = User.query.filter_by(email=form.email.data).first()
        if existing_user:
            flash('This email is already registered. Please log in.', 'danger')
            return render_template('register.html', form=form)

        # 2. Check if username already exists
        existing_username = User.query.filter_by(username=form.username.data).first()
        if existing_username:
            flash('This username is already taken.', 'danger')
            return render_template('register.html', form=form)

        # 3. If all is good, hash and save
        hashed_pw = generate_password_hash(form.password.data)
        user = User(
            username=form.username.data, 
            email=form.email.data, 
            password=hashed_pw, 
            level=1
        )
        
        try:
            db.session.add(user)
            db.session.commit()
            flash('Account created! You can now log in.', 'success')
            return redirect(url_for('login'))
        except Exception as e:
            db.session.rollback()
            flash('An unexpected error occurred. Please try again.', 'danger')
            
    return render_template('register.html', form=form)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data).first()
        if user and check_password_hash(user.password, form.password.data):
            login_user(user)
            return redirect(url_for('index'))
        else:
            flash('Login failed. Check email and password.', 'danger')
    return render_template('login.html', form=form)

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

# ✅ Route: ดูโพสต์เดี่ยว
@app.route('/post/<int:post_id>')
def view_post(post_id):
    post = Post.query.get_or_404(post_id)
    # ถ้าโพสต์ยังไม่อนุมัติ → คนทั่วไปไม่เห็น
    if not post.approved:
        # แอดมินเห็นได้
        if not current_user.is_authenticated or current_user.level != 9:
            abort(403)
    return render_template('view_post.html', post=post)


@app.route('/post', methods=['POST'])
@login_required
def post():
    form = PostForm()
    if form.validate_on_submit():
        filename = None
        if form.image.data and allowed_file(form.image.data.filename):
            file = form.image.data
            original_filename = secure_filename(file.filename)
            filename = str(uuid.uuid4()) + "_" + original_filename
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))

        # ตั้งค่า approved=False สำหรับทุกโพสต์ใหม่
        post = Post(content=form.content.data, image_filename=filename, author=current_user, approved=False)
        db.session.add(post)
        db.session.commit()
        flash('Posted! Waiting for admin approval.', 'info')
    return redirect(url_for('index'))

@app.route('/like/<int:post_id>')
@login_required
def like(post_id):
    post = Post.query.get_or_404(post_id)
    post.likes += 1
    db.session.commit()
    return redirect(url_for('index'))

# ✅ Route: ลบโพสต์
@app.route('/delete_post/<int:post_id>', methods=['POST'])
@login_required
def delete_post(post_id):
    post = Post.query.get_or_404(post_id)
    # ตรวจสอบ: ต้องเป็นเจ้าของโพสต์ หรือเป็นแอดมิน
    if post.author != current_user and current_user.level != 9:
        abort(403)  # Forbidden
    db.session.delete(post)
    db.session.commit()
    flash('Post deleted!', 'success')
    return redirect(url_for('index'))

# ✅ Route: อนุมัติโพสต์ (เฉพาะแอดมิน)
@app.route('/approve_post/<int:post_id>')
@login_required
def approve_post(post_id):
    if current_user.level != 9:
        abort(403)
    post = Post.query.get_or_404(post_id)
    post.approved = True
    db.session.commit()
    flash('Post approved!', 'success')
    return redirect(url_for('index'))

# ✅ Routes สำหรับ Direct Message

@app.route('/send_message', methods=['GET', 'POST'])
@login_required
def send_message():
    form = MessageForm()
    
    # --- ส่วนที่เพิ่มเข้ามาสำหรับระบบ Reply ---
    # ดึงชื่อผู้รับจาก URL เช่น /send_message?recipient=pukmupee
    reply_to = request.args.get('recipient')
    
    if request.method == 'GET' and reply_to:
        # ยัดชื่อผู้รับใส่ฟอร์มให้อัตโนมัติก่อน Render หน้าจอ
        form.recipient.data = reply_to
    # ---------------------------------------

    if form.validate_on_submit():
        # 1. ตรวจสอบผู้รับ
        recipient = User.query.filter_by(username=form.recipient.data.strip()).first()
        
        if recipient is None:
            flash('ไม่พบชื่อผู้ใช้งานนี้ในระบบ กรุณาตรวจสอบอีกครั้ง', 'danger')
            return redirect(url_for('send_message'))
            
        if recipient.id == current_user.id:
            flash('พี่จะส่งข้อความหาตัวเองไม่ได้นะคร้าบ!', 'warning')
            return redirect(url_for('send_message'))
            
        # 2. บันทึกข้อความลง Database
        try:
            msg = Message(
                content=form.content.data, 
                sender=current_user, 
                recipient=recipient
            )
            db.session.add(msg)
            db.session.commit()
            
            # 3. แจ้งเตือนสถานะความสำเร็จ
            flash('ส่งข้อความเรียบร้อยแล้ว!', 'success')
            return redirect(url_for('inbox'))
            
        except Exception as e:
            db.session.rollback()
            flash('เกิดข้อผิดพลาดทางเทคนิค ไม่สามารถส่งข้อความได้', 'danger')
            return redirect(url_for('send_message'))

    return render_template('send_message.html', form=form)

@app.route('/delete_message/<int:message_id>', methods=['POST'])
@login_required
def delete_message(message_id):
    # ค้นหาข้อความ โดยต้องเป็นของ current_user เท่านั้นเพื่อความปลอดภัย
    msg = Message.query.filter_by(id=message_id, recipient_id=current_user.id).first_or_404()
    
    try:
        db.session.delete(msg)
        db.session.commit()
        flash('ทำลายข้อความเรียบร้อยแล้ว!', 'success')
    except Exception as e:
        db.session.rollback()
        flash('เกิดข้อผิดพลาดในการทำลายข้อความ', 'danger')
        
    return redirect(url_for('inbox'))

@app.route('/inbox')
@login_required
def inbox():
    messages = Message.query.filter_by(recipient_id=current_user.id).order_by(Message.timestamp.desc()).all()
    for msg in messages:
        if not msg.is_read:
            msg.is_read = True
    db.session.commit()
    return render_template('inbox.html', messages=messages)

@app.route('/outbox')
@login_required
def outbox():
    messages = Message.query.filter_by(sender_id=current_user.id).order_by(Message.timestamp.desc()).all()
    return render_template('outbox.html', messages=messages)

# ✅ Route สำหรับให้เบราว์เซอร์แสดงรูปภาพในโฟลเดอร์ uploads
@app.route('/uploads/<filename>')
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

# ✅ Route: แสดงทุกกระทู้ (เฉพาะแอดมินเท่านั้นที่เห็นทั้งหมด)
@app.route('/all_threads')
@login_required
def all_threads():
    if current_user.level == 9:
        # แอดมินเห็นทุกโพสต์ — รวมที่ยังไม่อนุมัติ
        posts = Post.query.order_by(Post.timestamp.desc()).all()
    else:
        # ผู้ใช้ทั่วไปเห็นเฉพาะโพสต์ที่อนุมัติแล้ว
        posts = Post.query.filter_by(approved=True).order_by(Post.timestamp.desc()).all()
    
    return render_template('all_threads.html', posts=posts)
# เพิ่ม route ใหม่สำหรับ app.html
@app.route('/app')
@login_required
def app_page():
    return render_template('app.html')

# ✅ สร้างตารางเมื่อรัน app.py เป็นครั้งแรก
if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        print("✅ สร้างตารางในฐานข้อมูลเรียบร้อยแล้ว!")
    app.run(host='0.0.0.0', port=4000, debug=True)