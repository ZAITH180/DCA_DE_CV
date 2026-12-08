import os
import secrets
from flask import Flask, render_template, request, redirect, url_for, flash, session
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import text
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import pymysql
import random
import smtplib
import ssl
from email.mime.text import MIMEText
from email.header import Header
import json
import urllib.request
import urllib.error

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(BASE_DIR, ".."))


def resolver_carpetas_frontend():
    template_dir = None
    static_dir = None

    for root, dirs, files in os.walk(PROJECT_ROOT):
        if os.path.basename(root) == "templates":
            template_dir = root
            padre = os.path.dirname(root)
            posible_static = os.path.join(padre, "static")
            if os.path.isdir(posible_static):
                static_dir = posible_static
            elif os.path.basename(padre).startswith("frontend"):
                static_dir = padre
            break

    if not template_dir:
        for root, dirs, files in os.walk(PROJECT_ROOT):
            if "index.html" in files:
                if os.path.basename(root) in ("usuario", "admin") and os.path.basename(os.path.dirname(root)) == "templates":
                    template_dir = os.path.dirname(root)
                else:
                    template_dir = root
                padre = os.path.dirname(template_dir)
                posible_static = os.path.join(padre, "static")
                if os.path.isdir(posible_static):
                    static_dir = posible_static
                elif os.path.basename(padre).startswith("frontend"):
                    static_dir = padre
                break

    if not template_dir:
        template_dir = os.path.join(PROJECT_ROOT, "frontend", "templates")
    if not static_dir:
        static_dir = os.path.join(PROJECT_ROOT, "frontend", "static")

    return template_dir, static_dir


TEMPLATE_DIR, STATIC_DIR = resolver_carpetas_frontend()


def vista_usuario(nombre_archivo):
    ruta_usuario = os.path.join(TEMPLATE_DIR, "usuario", nombre_archivo)
    if os.path.isfile(ruta_usuario):
        return f"usuario/{nombre_archivo}"
    return nombre_archivo


app = Flask(
    __name__,
    template_folder=TEMPLATE_DIR,
    static_folder=STATIC_DIR,
)
app.secret_key = 'super_secret_key_dca'

# --- CONFIGURACIÓN DE SUBIDA DE ARCHIVOS ---
UPLOAD_FOLDER = os.path.join(STATIC_DIR, 'uploads')
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# --- CONFIGURACIÓN DE LA BASE DE DATOS ---
app.config['SQLALCHEMY_DATABASE_URI'] = 'mysql+pymysql://root:@localhost/dca_db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)


# --- MODELOS ---
class Usuario(db.Model):
    __tablename__ = 'usuarios'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)
    rol = db.Column(db.String(20), nullable=False, default='usuario')


class Denuncia(db.Model):
    __tablename__ = 'denuncias'
    id = db.Column(db.Integer, primary_key=True)
    usuario_id = db.Column(db.Integer, db.ForeignKey('usuarios.id'), nullable=True)
    token = db.Column(db.String(32), unique=True, nullable=True)
    categoria = db.Column(db.String(100), nullable=False)
    descripcion = db.Column(db.Text, nullable=False)
    ruta_imagen = db.Column(db.String(255), nullable=True)
    latitud = db.Column(db.String(50), nullable=True)
    longitud = db.Column(db.String(50), nullable=True)
    estado = db.Column(db.String(50), default='Reciente')
    fecha = db.Column(db.TIMESTAMP, server_default=db.func.current_timestamp())


def asegurar_columna_rol_y_admin():
    db.create_all()

    try:
        resultado = db.session.execute(text("SHOW COLUMNS FROM usuarios LIKE 'rol'")).fetchone()
        if not resultado:
            db.session.execute(text("ALTER TABLE usuarios ADD COLUMN rol VARCHAR(20) NOT NULL DEFAULT 'usuario'"))
            db.session.commit()
    except Exception:
        db.session.rollback()

    admin_email = "admin@dcadesv.com"
    admin_existente = Usuario.query.filter_by(email=admin_email).first()
    if not admin_existente:
        admin_nuevo = Usuario(
            username="Administrador D.C.A",
            email=admin_email,
            password=generate_password_hash("AdminDCA2026!", method="pbkdf2:sha256"),
            rol="admin"
        )
        db.session.add(admin_nuevo)
        db.session.commit()
    elif admin_existente.rol != "admin":
        admin_existente.rol = "admin"
        db.session.commit()


with app.app_context():
    asegurar_columna_rol_y_admin()


def generar_token_unico():
    while True:
        codigo = secrets.token_hex(4).upper()
        if not Denuncia.query.filter_by(token=codigo).first():
            return codigo


# --- FUNCIÓN DE ENVÍO DE CORREO ---
def enviar_codigo_correo(destinatario, codigo):
    api_key = os.environ.get("BREVO_API_KEY", "").strip()
    remitente = os.environ.get("MAIL_USERNAME", "jsuegca21@gmail.com").strip()
    password_app = os.environ.get("MAIL_PASSWORD", "uodywkkokctoxnqv").replace(" ", "").strip()

    asunto = "Codigo de recuperacion - D.C.A DE S.V"
    cuerpo = (
        f"Hola,\n\n"
        f"Solicitaste restablecer tu contraseña en D.C.A DE S.V.\n"
        f"Tu codigo de verificacion es: {codigo}\n\n"
        f"Si no solicitaste este cambio, ignora este mensaje."
    )

    if api_key:
        url = "https://api.brevo.com/v3/smtp/email"
        payload = {
            "sender": {"name": "D.C.A DE S.V", "email": remitente},
            "to": [{"email": destinatario}],
            "subject": asunto,
            "textContent": cuerpo,
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "accept": "application/json",
                "api-key": api_key,
                "content-type": "application/json",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            if resp.status in (200, 201, 202):
                return True
        return False

    context = ssl.create_default_context()
    mensaje = MIMEText(cuerpo, "plain", "utf-8")
    mensaje["Subject"] = Header(asunto, "utf-8")
    mensaje["From"] = remitente
    mensaje["To"] = destinatario

    with smtplib.SMTP_SSL("smtp.gmail.com", 465, context=context, timeout=15) as server:
        server.login(remitente, password_app)
        server.sendmail(remitente, destinatario, mensaje.as_string())
    return True


# --- RUTAS DE USUARIO ---

@app.route('/')
def index():
    return render_template(vista_usuario('index.html'))


@app.route('/anonimo')
def anonimo():
    session.clear()
    session['anonimo'] = True
    return redirect(url_for('denuncia'))


@app.route('/salir_anonimo')
def salir_anonimo():
    session.clear()
    return redirect(url_for('index'))


@app.route('/muro_anonimo')
def muro_anonimo():
    return redirect(url_for('index'))


@app.route('/muro')
def muro():
    if 'usuario_id' not in session:
        return redirect(url_for('login'))
    filtro = request.args.get('filtro', 'Todos')
    query = Denuncia.query.filter_by(usuario_id=session['usuario_id'])
    if filtro == 'Recientes':
        query = query.filter_by(estado='Reciente')
    elif filtro == 'En Proceso':
        query = query.filter_by(estado='En Proceso')
    elif filtro == 'Cerradas':
        query = query.filter_by(estado='Cerrada')
    denuncias_usuario = query.order_by(Denuncia.fecha.desc()).all()
    cantidad_notificaciones = Denuncia.query.filter(
        Denuncia.usuario_id == session['usuario_id'],
        Denuncia.estado != 'Reciente'
    ).count()
    return render_template(
        vista_usuario('muro.html'),
        nombre=session['usuario_nombre'],
        denuncias=denuncias_usuario,
        filtro_activo=filtro,
        cantidad_notificaciones=cantidad_notificaciones
    )


@app.route('/denuncia')
def denuncia():
    if 'usuario_id' not in session and not session.get('anonimo'):
        return redirect(url_for('index'))
    return render_template(vista_usuario('denuncia.html'))


@app.route('/publicar_denuncia', methods=['POST'])
def publicar_denuncia():
    if 'usuario_id' not in session and not session.get('anonimo'):
        return redirect(url_for('index'))

    categoria = request.form.get('categoria')
    descripcion = request.form.get('descripcion')
    latitud = request.form.get('latitud')
    longitud = request.form.get('longitud')
    foto = request.files.get('foto')

    if not categoria or not descripcion:
        flash("Por favor, llene los campos de texto.", "error")
        return redirect(url_for('denuncia'))

    ruta_guardada = None
    if foto and foto.filename != '':
        filename = secure_filename(foto.filename)
        foto.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
        ruta_guardada = filename

    id_usuario = session.get('usuario_id', None)
    token_generado = generar_token_unico() if id_usuario is None else None

    nueva_denuncia = Denuncia(
        usuario_id=id_usuario,
        token=token_generado,
        categoria=categoria,
        descripcion=descripcion,
        ruta_imagen=ruta_guardada,
        latitud=latitud,
        longitud=longitud,
        estado='Reciente'
    )

    try:
        db.session.add(nueva_denuncia)
        db.session.commit()
        if token_generado:
            session['ultimo_token'] = token_generado
        return redirect(url_for('exito'))
    except Exception as e:
        db.session.rollback()
        flash(f"Error al publicar: {str(e)}", "error")
        return redirect(url_for('denuncia'))


@app.route('/exito')
def exito():
    if 'usuario_id' not in session and not session.get('anonimo'):
        return redirect(url_for('index'))
    token = session.pop('ultimo_token', None)
    return render_template(vista_usuario('exito.html'), token=token)


@app.route('/consultar_token', methods=['GET', 'POST'])
def consultar_token():
    if request.method == 'POST':
        token_ingresado = request.form.get('token', '').strip().upper()
        if not token_ingresado:
            flash("Por favor, ingresa un token válido.", "error")
            return redirect(url_for('consultar_token'))

        denuncia_encontrada = Denuncia.query.filter_by(token=token_ingresado).first()
        if not denuncia_encontrada:
            flash("No se encontró ninguna denuncia con ese token.", "error")
            return redirect(url_for('consultar_token'))

        session.clear()
        session['denuncia_autorizada_id'] = denuncia_encontrada.id
        return redirect(url_for('ver_denuncia', id=denuncia_encontrada.id))

    return render_template(vista_usuario('token_denuncia.html'))


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')
        if password != confirm_password:
            flash("Las contraseñas no coinciden.", "error")
            return redirect(url_for('register'))
        usuario_existente = Usuario.query.filter_by(email=email).first()
        if usuario_existente:
            flash("Este correo ya está registrado.", "error")
            return redirect(url_for('login'))
        hashed_password = generate_password_hash(password, method='pbkdf2:sha256')
        nuevo_usuario = Usuario(username=username, email=email, password=hashed_password, rol='usuario')
        try:
            db.session.add(nuevo_usuario)
            db.session.commit()
            session.clear()
            session['usuario_id'] = nuevo_usuario.id
            session['usuario_nombre'] = nuevo_usuario.username
            return redirect(url_for('denuncia'))
        except Exception as e:
            db.session.rollback()
            flash(f"Error al registrar: {str(e)}", "error")
            return redirect(url_for('register'))
    return render_template(vista_usuario('register.html'))


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        usuario = Usuario.query.filter_by(email=email).first()
        if usuario and check_password_hash(usuario.password, password):
            session.clear()
            if usuario.rol == 'admin':
                session['admin_id'] = usuario.id
                session['admin_nombre'] = usuario.username
                return redirect(url_for('admin_dashboard'))
            session['usuario_id'] = usuario.id
            session['usuario_nombre'] = usuario.username
            return redirect(url_for('muro'))
        else:
            flash("Correo o contraseña incorrectos.", "error")
            return redirect(url_for('login'))
    return render_template(vista_usuario('login.html'))


@app.route('/recuperar', methods=['GET', 'POST'])
def recuperar():
    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        usuario = Usuario.query.filter_by(email=email).first()

        if not usuario:
            flash("No existe una cuenta registrada con ese correo electrónico.", "error")
            return redirect(url_for('recuperar'))

        codigo = str(random.randint(100000, 999999))
        session['recuperacion_email'] = usuario.email
        session['recuperacion_codigo'] = codigo

        try:
            enviar_codigo_correo(usuario.email, codigo)
            flash("Te enviamos un código de 6 dígitos a tu correo electrónico.", "success")
            return redirect(url_for('verificar_codigo'))
        except Exception:
            flash(f"Red local sin salida SMTP directa. Código de respaldo: {codigo}", "error")
            return redirect(url_for('verificar_codigo'))

    return render_template(vista_usuario('recuperar_pass.html'))


@app.route('/verificar-codigo', methods=['GET', 'POST'])
def verificar_codigo():
    correo = session.get('recuperacion_email')
    codigo_guardado = session.get('recuperacion_codigo')

    if not correo or not codigo_guardado:
        flash("Primero ingresa tu correo electrónico.", "error")
        return redirect(url_for('recuperar'))

    if request.method == 'POST':
        codigo_ingresado = request.form.get('codigo', '').strip()

        if codigo_ingresado != codigo_guardado:
            flash("El código ingresado es incorrecto.", "error")
            return redirect(url_for('verificar_codigo'))

        session['codigo_verificado'] = True
        return redirect(url_for('nueva_password'))

    return render_template(vista_usuario('verificar_codigo.html'), correo=correo)


@app.route('/nueva-password', methods=['GET', 'POST'])
def nueva_password():
    correo = session.get('recuperacion_email')
    verificado = session.get('codigo_verificado')

    if not correo or not verificado:
        flash("Primero debes verificar el código.", "error")
        return redirect(url_for('recuperar'))

    if request.method == 'POST':
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')

        if len(password) < 4:
            flash("La contraseña debe tener al menos 4 caracteres.", "error")
            return redirect(url_for('nueva_password'))

        if password != confirm_password:
            flash("Las contraseñas no coinciden.", "error")
            return redirect(url_for('nueva_password'))

        usuario = Usuario.query.filter_by(email=correo).first()
        if not usuario:
            session.pop('recuperacion_email', None)
            session.pop('recuperacion_codigo', None)
            session.pop('codigo_verificado', None)
            flash("Usuario no encontrado.", "error")
            return redirect(url_for('recuperar'))

        try:
            usuario.password = generate_password_hash(password, method='pbkdf2:sha256')
            db.session.commit()
            session.pop('recuperacion_email', None)
            session.pop('recuperacion_codigo', None)
            session.pop('codigo_verificado', None)
            flash("¡Contraseña restablecida con éxito! Ya puedes iniciar sesión.", "success")
            return redirect(url_for('login'))
        except Exception as e:
            db.session.rollback()
            flash(f"Error al guardar la contraseña: {str(e)}", "error")
            return redirect(url_for('nueva_password'))

    return render_template(vista_usuario('nueva_password.html'), correo=correo)


@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))


@app.route('/notificaciones')
def notificaciones():
    if 'usuario_id' not in session:
        return redirect(url_for('login'))
    denuncias_actualizadas = Denuncia.query.filter(
        Denuncia.usuario_id == session['usuario_id'],
        Denuncia.estado != 'Reciente'
    ).order_by(Denuncia.fecha.desc()).all()
    return render_template(vista_usuario('notificaciones.html'), notificaciones=denuncias_actualizadas)


@app.route('/perfil')
def perfil():
    if 'usuario_id' in session:
        usuario = db.session.get(Usuario, session['usuario_id'])
        if not usuario:
            session.clear()
            return redirect(url_for('login'))
        denuncias_usuario = Denuncia.query.filter_by(usuario_id=usuario.id).order_by(Denuncia.fecha.desc()).all()
        return render_template(
            vista_usuario('perfil.html'),
            usuario=usuario,
            denuncias=denuncias_usuario,
            es_anonimo=False
        )

    denuncia_id = session.get('denuncia_autorizada_id')
    if denuncia_id:
        denuncia_item = db.session.get(Denuncia, denuncia_id)
        if denuncia_item:
            return render_template(
                vista_usuario('perfil.html'),
                usuario=None,
                denuncias=[denuncia_item],
                es_anonimo=True,
                codigo_anonimo=denuncia_item.token or denuncia_item.id
            )

    return redirect(url_for('login'))


@app.route('/ver-perfil')
def ver_perfil():
    if 'usuario_id' in session:
        usuario = Usuario.query.get_or_404(session['usuario_id'])
        denuncias_usuario = Denuncia.query.filter_by(usuario_id=usuario.id).order_by(Denuncia.fecha.desc()).all()
        notificaciones_count = Denuncia.query.filter(
            Denuncia.usuario_id == usuario.id,
            Denuncia.estado != 'Reciente'
        ).count()
        return render_template(
            vista_usuario('ver_perfil.html'),
            nombre_perfil=usuario.username,
            denuncias=denuncias_usuario,
            notificaciones_count=notificaciones_count,
            es_anonimo=False
        )

    if session.get('anonimo') or session.get('denuncia_autorizada_id'):
        denuncias_anon = []
        codigo_anon = "123"
        denuncia_id = session.get('denuncia_autorizada_id')
        if denuncia_id:
            d_encontrada = db.session.get(Denuncia, denuncia_id)
            if d_encontrada:
                denuncias_anon = [d_encontrada]
                codigo_anon = d_encontrada.token or str(d_encontrada.id)
        return render_template(
            vista_usuario('ver_perfil.html'),
            nombre_perfil=f"Anonimo #{codigo_anon}",
            denuncias=denuncias_anon,
            notificaciones_count=0,
            es_anonimo=True
        )

    return redirect(url_for('login'))


@app.route('/terminos')
def terminos():
    return render_template(vista_usuario('terminos.html'))


@app.route('/configuracion')
def configuracion():
    if 'usuario_id' not in session:
        return redirect(url_for('login'))
    return render_template(vista_usuario('configuracion.html'))


@app.route('/denuncia/<int:id>')
def ver_denuncia(id):
    denuncia = Denuncia.query.get_or_404(id)

    if 'admin_id' in session:
        return render_template(vista_usuario('detalle_denuncia.html'), d=denuncia)

    if 'usuario_id' in session:
        if denuncia.usuario_id != session['usuario_id']:
            return redirect(url_for('muro'))
        return render_template(vista_usuario('detalle_denuncia.html'), d=denuncia)

    if session.get('denuncia_autorizada_id') == denuncia.id:
        return render_template(vista_usuario('detalle_denuncia.html'), d=denuncia)

    return redirect(url_for('index'))


# --- RUTAS DE ADMINISTRADOR (EN COMPUTADORA DE ADMINISTRACIÓN) ---

@app.route('/admin')
def admin_main():
    if 'admin_id' in session:
        return redirect(url_for('admin_dashboard'))
    return render_template('admin/main.html')


@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if 'admin_id' in session:
        return redirect(url_for('admin_dashboard'))

    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')

        admin = Usuario.query.filter_by(email=email, rol='admin').first()
        if admin and check_password_hash(admin.password, password):
            session.clear()
            session['admin_id'] = admin.id
            session['admin_nombre'] = admin.username
            return redirect(url_for('admin_dashboard'))

        flash("Credenciales de administrador incorrectas.", "error")
        return redirect(url_for('admin_login'))

    return render_template('admin/login.html')


@app.route('/admin/dashboard')
def admin_dashboard():
    if 'admin_id' not in session:
        return redirect(url_for('admin_login'))

    estado_filtro = request.args.get('estado', 'Todos')
    query = Denuncia.query.order_by(Denuncia.fecha.desc())
    if estado_filtro in ('Reciente', 'En Proceso', 'Cerrada'):
        query = query.filter_by(estado=estado_filtro)

    denuncias = query.all()
    total_denuncias = Denuncia.query.count()
    recientes = Denuncia.query.filter_by(estado='Reciente').count()
    en_proceso = Denuncia.query.filter_by(estado='En Proceso').count()
    cerradas = Denuncia.query.filter_by(estado='Cerrada').count()

    return render_template(
        'admin/dashboard.html',
        admin_nombre=session.get('admin_nombre', 'Administrador'),
        denuncias=denuncias,
        estado_filtro=estado_filtro,
        total_denuncias=total_denuncias,
        recientes=recientes,
        en_proceso=en_proceso,
        cerradas=cerradas
    )


@app.route('/admin/denuncia/<int:id>/estado', methods=['POST'])
def admin_cambiar_estado(id):
    if 'admin_id' not in session:
        return redirect(url_for('admin_login'))

    nuevo_estado = request.form.get('estado', '').strip()
    if nuevo_estado not in ('Reciente', 'En Proceso', 'Cerrada'):
        flash("Estado no válido.", "error")
        return redirect(url_for('admin_dashboard'))

    denuncia = Denuncia.query.get_or_404(id)
    denuncia.estado = nuevo_estado
    db.session.commit()
    flash(f"Denuncia #{denuncia.id} actualizada a '{nuevo_estado}'.", "success")
    return redirect(url_for('admin_dashboard'))


@app.route('/admin/logout')
def admin_logout():
    session.pop('admin_id', None)
    session.pop('admin_nombre', None)
    return redirect(url_for('admin_main'))


if __name__ == '__main__':
    app.run(debug=True)