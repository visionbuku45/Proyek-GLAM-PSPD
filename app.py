import os
from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
from models import db, Seniman, KaryaSeni, NarasiAR, Sensor, LogInteraksi, Pengunjung, User

app = Flask(__name__)
app.secret_key = 'supersecretkey' # Diperlukan untuk session
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///database.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER'] = 'static/uploads'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024 # 16MB limit

# Pastikan folder upload ada
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

db.init_app(app)

# Inisialisasi Database Otomatis
with app.app_context():
    db.create_all()

# Decorator untuk proteksi rute
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Silakan login terlebih dahulu.', 'danger')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'role' not in session or session['role'] != 'admin':
            flash('Akses ditolak. Halaman ini hanya untuk admin.', 'danger')
            return redirect(url_for('index'))
        return f(*args, **kwargs)
    return decorated_function

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        user = User.query.filter_by(username=username).first()
        
        if user and check_password_hash(user.password, password):
            session['user_id'] = user.id_user
            session['username'] = user.username
            session['role'] = user.role
            session['nama'] = user.nama_lengkap
            flash(f'Selamat datang, {user.nama_lengkap}!', 'success')
            return redirect(url_for('index'))
        else:
            flash('Username atau password salah.', 'danger')
            
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('Anda telah keluar.', 'info')
    return redirect(url_for('login'))

@app.route('/register-user', methods=['GET', 'POST'])
def register_user():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        nama = request.form['nama']
        role = request.form.get('role', 'pengunjung') # Default pengunjung
        
        # Cek apakah username sudah ada
        existing_user = User.query.filter_by(username=username).first()
        if existing_user:
            flash('Username sudah digunakan.', 'danger')
            return redirect(url_for('register_user'))
            
        hashed_password = generate_password_hash(password)
        new_user = User(username=username, password=hashed_password, nama_lengkap=nama, role=role)
        
        db.session.add(new_user)
        db.session.commit()
        
        flash('Registrasi berhasil! Silakan login.', 'success')
        return redirect(url_for('login'))
        
    return render_template('register_user.html')

@app.route('/')
def index():
    # Mengambil karya seni untuk highlight di beranda
    karya_highlights = KaryaSeni.query.all()
    return render_template('index.html', highlights=karya_highlights)

@app.route('/seniman')
def seniman():
    # Mengambil semua seniman
    daftar_seniman = Seniman.query.all()
    return render_template('seniman.html', seniman=daftar_seniman)

@app.route('/karya-seni')
def list_karya_publik():
    # Mengambil semua karya seni untuk halaman publik
    karya = KaryaSeni.query.all()
    return render_template('karya_seni.html', karya=karya)

@app.route('/narasi-ar')
def narasi_ar_view():
    # Mengambil semua karya seni beserta narasinya
    karya_list = KaryaSeni.query.all()
    return render_template('narasi_ar.html', karya=karya_list)

@app.route('/detail')
def detail():
    # Mengambil semua karya untuk dipilih di fitur AR (gimmick)
    karya_list = KaryaSeni.query.all()
    
    # Ambil status sensor dari session (gimmick hibrida)
    sensor_active = session.get('sensor_active', False)
    selected_karya_id = session.get('selected_karya_id', None)
    
    return render_template('detail.html', 
                         karya=karya_list, 
                         sensor_active=sensor_active, 
                         selected_karya_id=selected_karya_id)

@app.route('/request-sensor/<int:karya_id>')
def request_sensor(karya_id):
    # Gimmick: Simpan karya yang direquest ke session
    session['selected_karya_id'] = karya_id
    session['sensor_active'] = False # Belum aktif
    return redirect(url_for('detail'))
# --- FITUR BARU PERTEMUAN 10 ---
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        # Ekstraksi data dari form [cite: 348]
        nama_input = request.form['nama']
        kontak_input = request.form['kontak']
        asal_input = request.form['asal_daerah']
        # Simpan ke Database Fisik [cite: 287]
        baru = Pengunjung(nama=nama_input, kontak=kontak_input, asal_daerah=asal_input)
        db.session.add(baru)
        db.session.commit()
        # Redirect ke halaman AR setelah sukses
        return redirect(url_for('detail'))
    return render_template('register.html')
    # FITUR 1: Input Koleksi Karya Seni Baru
@app.route('/admin/tambah-karya', methods=['GET', 'POST'])
@admin_required
def tambah_karya():
    if request.method == 'POST':
        # 1. Ambil data Seniman
        nama_seniman = request.form['nama_seniman']
        biografi = request.form['biografi']
        
        # Cek apakah seniman sudah ada berdasarkan nama
        seniman_baru = Seniman.query.filter_by(nama_seniman=nama_seniman).first()
        
        if not seniman_baru:
            # Handle Upload Foto Seniman
            foto_seniman = request.files['foto_seniman']
            foto_path = None
            if foto_seniman:
                filename = secure_filename(foto_seniman.filename)
                foto_seniman.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
                foto_path = filename

            # Simpan Seniman Baru jika belum ada
            seniman_baru = Seniman(nama_seniman=nama_seniman, biografi=biografi, foto=foto_path)
            db.session.add(seniman_baru)
            db.session.flush() # Ambil ID seniman yang baru dibuat

        # 2. Ambil data Karya Seni
        judul_val = request.form['judul']
        desc_val = request.form['deskripsi']
        tahun_val = request.form['tahun_terbit']
        
        # Handle Upload Gambar Karya
        gambar_karya = request.files['gambar_karya']
        gambar_path = None
        if gambar_karya:
            filename = secure_filename(gambar_karya.filename)
            gambar_karya.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
            gambar_path = filename

        # Simpan Karya Seni Baru
        baru = KaryaSeni(
            judul=judul_val, 
            deskripsi=desc_val, 
            tahun_terbit=tahun_val,
            gambar=gambar_path,
            id_seniman=seniman_baru.id_seniman
        )
        db.session.add(baru)
        db.session.commit()
        return redirect(url_for('list_karya'))
    
    return render_template('tambah_karya.html')

# --- OPERASI READ (LIST KARYA) ---
@app.route('/admin/karya')
@admin_required
def list_karya():
    # Mengambil semua data karya seni dari database [cite: 351]
    karya = KaryaSeni.query.all()
    return render_template('list_karya.html', karya=karya)

# --- OPERASI UPDATE ---
@app.route('/admin/update-karya/<int:id>', methods=['GET', 'POST'])
@admin_required
def update_karya(id):
    # Mengambil data lama berdasarkan ID [cite: 352]
    karya = KaryaSeni.query.get_or_404(id)
    seniman = karya.seniman
    
    if request.method == 'POST':
        # 1. Update data Karya Seni
        karya.judul = request.form['judul']
        karya.tahun_terbit = request.form['tahun_terbit']
        karya.deskripsi = request.form['deskripsi']
        
        # Handle Upload Gambar Karya Baru
        gambar_karya = request.files.get('gambar_karya')
        if gambar_karya and gambar_karya.filename != '':
            filename = secure_filename(gambar_karya.filename)
            gambar_karya.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
            karya.gambar = filename
            
        # 2. Update data Seniman
        seniman.nama_seniman = request.form['nama_seniman']
        seniman.biografi = request.form['biografi']
        
        # Handle Upload Foto Seniman Baru
        foto_seniman = request.files.get('foto_seniman')
        if foto_seniman and foto_seniman.filename != '':
            filename = secure_filename(foto_seniman.filename)
            foto_seniman.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
            seniman.foto = filename
        
        # Komit ulang ke basis data [cite: 288]
        db.session.commit()
        return redirect(url_for('list_karya'))
    
    return render_template('update_karya.html', karya=karya)

# --- OPERASI DELETE ---
@app.route('/admin/delete-karya/<int:id>', methods=['POST'])
@admin_required
def delete_karya(id):
    # Mengambil data berdasarkan ID unik
    karya = KaryaSeni.query.get_or_404(id)
    seniman_id = karya.id_seniman
    
    # Hapus karya
    db.session.delete(karya)
    db.session.commit()

    # Opsional: Cek apakah seniman masih punya karya lain
    # Jika tidak ada, hapus juga senimannya agar data sinkron
    s = Seniman.query.get(seniman_id)
    if s and not s.karya_seni:
        db.session.delete(s)
        db.session.commit()
    
    return redirect(url_for('list_karya'))

# FITUR 2: Input Narasi AR untuk Karya Tertentu
@app.route('/admin/tambah-narasi', methods=['GET', 'POST'])
@admin_required
def tambah_narasi():
    if request.method == 'POST':
        lang = request.form['bahasa']
        file_path = request.form['file']
        karya_id = request.form['id_karya']
        narasi_baru = NarasiAR(bahasa=lang, file_konten=file_path, id_karya=karya_id)
        db.session.add(narasi_baru)
        db.session.commit()
        return redirect(url_for('detail'))
    daftar_karya = KaryaSeni.query.all()
    return render_template('tambah_narasi.html', karya=daftar_karya)
# FITUR 3: Simulasi Log Sensor (Hibrida)
@app.route('/simulasi-sensor', methods=['GET', 'POST'])
@admin_required
def simulasi_sensor():
    if request.method == 'POST':
        p_id = request.form['id_pengunjung']
        s_id = request.form['id_sensor'] # Tablet 1-5
        k_id = request.form['id_karya']
        
        # Simpan interaksi ke DB
        log_baru = LogInteraksi(id_pengunjung=p_id, id_sensor=s_id, id_karya=k_id)
        db.session.add(log_baru)
        db.session.commit()
        
        # Aktifkan sensor di session (gimmick hibrida)
        session['sensor_active'] = True
        session['selected_karya_id'] = int(k_id)
        
        return redirect(url_for('detail'))
        
    # Ambil data untuk pilihan dropdown
    p = Pengunjung.query.all()
    # Gimmick sensor list (Tablet 1-5)
    s_list = [
        {'id': 1, 'nama': 'Tablet 1'},
        {'id': 2, 'nama': 'Tablet 2'},
        {'id': 3, 'nama': 'Tablet 3'},
        {'id': 4, 'nama': 'Tablet 4'},
        {'id': 5, 'nama': 'Tablet 5'}
    ]
    k = KaryaSeni.query.all()
    return render_template('simulasi_sensor.html', pengunjung=p, sensor_list=s_list, karya=k)
if __name__ == '__main__':
    app.run(debug=True)