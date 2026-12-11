import os
import secrets
from collections import Counter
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
    rol = db.Column(db.String(80), nullable=False, default='usuario')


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
    departamento = db.Column(db.String(100), nullable=True)
    comentario_admin = db.Column(db.Text, nullable=True)
    motivo_rechazo = db.Column(db.String(120), nullable=True)
    comentario_rechazo = db.Column(db.Text, nullable=True)
    fecha = db.Column(db.TIMESTAMP, server_default=db.func.current_timestamp())


class SeguimientoDenuncia(db.Model):
    __tablename__ = 'seguimiento_denuncias'
    id = db.Column(db.Integer, primary_key=True)
    denuncia_id = db.Column(db.Integer, db.ForeignKey('denuncias.id'), nullable=False)
    admin_id = db.Column(db.Integer, db.ForeignKey('usuarios.id'), nullable=True)
    accion = db.Column(db.String(50), nullable=False)
    departamento = db.Column(db.String(100), nullable=True)
    motivo = db.Column(db.String(120), nullable=True)
    comentario = db.Column(db.Text, nullable=True)
    estado_resultante = db.Column(db.String(50), nullable=True)
    fecha = db.Column(db.TIMESTAMP, server_default=db.func.current_timestamp())


AREAS_MUNICIPALES = (
    "Delegación Contravencional Municipal",
    "Unidad de Medio Ambiente",
    "Cuerpo de Agentes Municipales (CAM)",
    "Unidad de Desarrollo Urbano y Catastro",
    "Gerencia de Servicios Municipales / Mantenimiento",
)

ROLES_VALIDOS = (
    "usuario",
    "admin",
    "Delegación Contravencional Municipal",
    "Unidad de Medio Ambiente",
    "Cuerpo de Agentes Municipales (CAM)",
    "Unidad de Desarrollo Urbano y Catastro",
    "Gerencia de Servicios Municipales / Mantenimiento",
)

ROLES_INSTITUCIONALES_PENDIENTES = AREAS_MUNICIPALES


def es_admin_sistema():
    if session.get("admin_rol"):
        return (session.get("admin_rol") or "").strip().lower() == "admin"
    admin_id = session.get("admin_id")
    if not admin_id:
        return False
    admin_obj = db.session.get(Usuario, admin_id)
    if not admin_obj:
        return False
    session["admin_rol"] = admin_obj.rol
    return (admin_obj.rol or "").strip().lower() == "admin"


def asegurar_estructura_bd():
    db.create_all()

    try:
        resultado = db.session.execute(text("SHOW COLUMNS FROM usuarios LIKE 'rol'")).fetchone()
        if not resultado:
            db.session.execute(text("ALTER TABLE usuarios ADD COLUMN rol VARCHAR(80) NOT NULL DEFAULT 'usuario'"))
            db.session.commit()
        else:
            db.session.execute(text("ALTER TABLE usuarios MODIFY COLUMN rol VARCHAR(80) NOT NULL DEFAULT 'usuario'"))
            db.session.commit()
    except Exception:
        db.session.rollback()

    columnas_denuncias = {
        "departamento": "ALTER TABLE denuncias ADD COLUMN departamento VARCHAR(100) NULL",
        "comentario_admin": "ALTER TABLE denuncias ADD COLUMN comentario_admin TEXT NULL",
        "motivo_rechazo": "ALTER TABLE denuncias ADD COLUMN motivo_rechazo VARCHAR(120) NULL",
        "comentario_rechazo": "ALTER TABLE denuncias ADD COLUMN comentario_rechazo TEXT NULL",
    }
    for columna, sql_alter in columnas_denuncias.items():
        try:
            existe = db.session.execute(text(f"SHOW COLUMNS FROM denuncias LIKE '{columna}'")).fetchone()
            if not existe:
                db.session.execute(text(sql_alter))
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
    asegurar_estructura_bd()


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
            if usuario.rol in ROLES_INSTITUCIONALES_PENDIENTES:
                flash("Tu rol institucional está registrado, pero su módulo aún no está habilitado.", "error")
                return redirect(url_for('login'))
            session.clear()
            if usuario.rol == 'admin':
                session['admin_id'] = usuario.id
                session['admin_nombre'] = usuario.username
                session['admin_rol'] = usuario.rol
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
        historial = SeguimientoDenuncia.query.filter_by(denuncia_id=denuncia.id).order_by(
            SeguimientoDenuncia.fecha.desc()
        ).all()
        return render_template(
            'admin/ver_denuncia.html',
            denuncia=denuncia,
            d=denuncia,
            historial=historial,
            areas_municipales=AREAS_MUNICIPALES
        )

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

        usuario = Usuario.query.filter_by(email=email).first()
        if usuario and check_password_hash(usuario.password, password):
            if usuario.rol == 'admin':
                session.clear()
                session['admin_id'] = usuario.id
                session['admin_nombre'] = usuario.username
                session['admin_rol'] = usuario.rol
                return redirect(url_for('admin_dashboard'))
            if usuario.rol in ROLES_INSTITUCIONALES_PENDIENTES:
                flash("Tu rol institucional está registrado, pero su módulo aún no está habilitado.", "error")
                return redirect(url_for('admin_login'))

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
    todas = Denuncia.query.order_by(Denuncia.fecha.asc()).all()

    total_denuncias = len(todas)
    recientes = sum(1 for d in todas if d.estado == 'Reciente')
    en_proceso = sum(1 for d in todas if d.estado == 'En Proceso')
    cerradas = sum(1 for d in todas if d.estado == 'Cerrada')
    max_denuncia_id = max((d.id for d in todas), default=0)

    meses_es = {
        1: 'ene', 2: 'feb', 3: 'mar', 4: 'abr', 5: 'may', 6: 'jun',
        7: 'jul', 8: 'ago', 9: 'sep', 10: 'oct', 11: 'nov', 12: 'dic'
    }

    if todas:
        conteo_fechas = Counter()
        for d in todas:
            if d.fecha:
                etiqueta = f"{d.fecha.day:02d} {meses_es.get(d.fecha.month, '')}"
                conteo_fechas[etiqueta] += 1
        ultimas_fechas = list(conteo_fechas.items())[-7:]
        datos_fecha = [{"label": k, "count": v} for k, v in ultimas_fechas]
        max_fecha = max((item["count"] for item in datos_fecha), default=1)

        conteo_cat = Counter(d.categoria or "General" for d in todas)
        datos_tipo = [
            {
                "categoria": cat,
                "count": cant,
                "pct": round((cant / total_denuncias) * 100, 1)
            }
            for cat, cant in conteo_cat.most_common()
        ]
        es_ejemplo = False
        subtitulo_estadisticas = f"Datos en tiempo real · {total_denuncias} denuncias registradas"
    else:
        datos_fecha = [
            {"label": "01 nov", "count": 0},
            {"label": "02 nov", "count": 1},
            {"label": "03 nov", "count": 0},
            {"label": "04 nov", "count": 1},
            {"label": "05 nov", "count": 0},
            {"label": "06 nov", "count": 0},
            {"label": "07 nov", "count": 1},
        ]
        max_fecha = 1
        datos_tipo = [
            {"categoria": "Alumbrado público", "count": 1, "pct": 33.3},
            {"categoria": "Mantenimiento vial", "count": 1, "pct": 33.3},
            {"categoria": "Vandalismo", "count": 1, "pct": 33.3},
        ]
        es_ejemplo = True
        subtitulo_estadisticas = "Datos de ejemplo - Del 01 al 07 de noviembre de 2026"

    puede_gestionar_usuarios = es_admin_sistema()
    usuarios = Usuario.query.order_by(Usuario.id.asc()).all() if puede_gestionar_usuarios else []

    return render_template(
        'admin/dashboard.html',
        admin_nombre=session.get('admin_nombre', 'Administrador'),
        denuncias=denuncias,
        estado_filtro=estado_filtro,
        total_denuncias=total_denuncias,
        recientes=recientes,
        en_proceso=en_proceso,
        cerradas=cerradas,
        max_denuncia_id=max_denuncia_id,
        datos_fecha=datos_fecha,
        max_fecha=max_fecha,
        datos_tipo=datos_tipo,
        es_ejemplo=es_ejemplo,
        subtitulo_estadisticas=subtitulo_estadisticas,
        puede_gestionar_usuarios=puede_gestionar_usuarios,
        usuarios=usuarios,
        areas_municipales=AREAS_MUNICIPALES
    )


@app.route('/admin/usuarios/crear', methods=['POST'])
def admin_crear_usuario():
    if 'admin_id' not in session:
        return redirect(url_for('admin_login'))
    if not es_admin_sistema():
        flash("Solo el administrador de sistema puede crear usuarios.", "error")
        return redirect(url_for('admin_dashboard'))

    username = request.form.get('username', '').strip()
    email = request.form.get('email', '').strip().lower()
    password = request.form.get('password', '')
    rol = request.form.get('rol', 'usuario').strip()

    if rol not in ROLES_VALIDOS:
        rol = 'usuario'

    if not username or not email or not password:
        flash("Completa nombre, correo y contraseña para crear el usuario.", "error")
        return redirect(url_for('admin_dashboard', tab='usuarios'))

    if len(password) < 4:
        flash("La contraseña debe tener al menos 4 caracteres.", "error")
        return redirect(url_for('admin_dashboard', tab='usuarios'))

    if Usuario.query.filter_by(email=email).first():
        flash("Ya existe un usuario registrado con ese correo electrónico.", "error")
        return redirect(url_for('admin_dashboard', tab='usuarios'))

    nuevo_usuario = Usuario(
        username=username,
        email=email,
        password=generate_password_hash(password, method='pbkdf2:sha256'),
        rol=rol
    )
    try:
        db.session.add(nuevo_usuario)
        db.session.commit()
        flash(f"Usuario '{username}' creado con rol '{rol}'.", "success")
    except Exception as e:
        db.session.rollback()
        flash(f"Error al crear usuario: {str(e)}", "error")

    return redirect(url_for('admin_dashboard', tab='usuarios'))


@app.route('/admin/usuarios/<int:id>/actualizar', methods=['POST'])
def admin_actualizar_usuario(id):
    if 'admin_id' not in session:
        return redirect(url_for('admin_login'))
    if not es_admin_sistema():
        flash("Solo el administrador de sistema puede editar usuarios.", "error")
        return redirect(url_for('admin_dashboard'))

    usuario = Usuario.query.get_or_404(id)
    username = request.form.get('username', '').strip()
    email = request.form.get('email', '').strip().lower()
    rol = request.form.get('rol', usuario.rol).strip()
    nueva_password = request.form.get('password', '').strip()

    if not username or not email:
        flash("El nombre y el correo no pueden quedar vacíos.", "error")
        return redirect(url_for('admin_dashboard', tab='usuarios'))

    duplicado = Usuario.query.filter(Usuario.email == email, Usuario.id != usuario.id).first()
    if duplicado:
        flash("Ese correo electrónico ya está en uso por otra cuenta.", "error")
        return redirect(url_for('admin_dashboard', tab='usuarios'))

    if rol not in ROLES_VALIDOS:
        rol = usuario.rol

    if nueva_password:
        if len(nueva_password) < 4:
            flash("La nueva contraseña debe tener al menos 4 caracteres.", "error")
            return redirect(url_for('admin_dashboard', tab='usuarios'))
        usuario.password = generate_password_hash(nueva_password, method='pbkdf2:sha256')

    usuario.username = username
    usuario.email = email
    usuario.rol = rol

    try:
        db.session.commit()
        if session.get('admin_id') == usuario.id:
            session['admin_nombre'] = usuario.username
            session['admin_rol'] = usuario.rol
        flash(f"Datos de '{usuario.username}' actualizados correctamente.", "success")
    except Exception as e:
        db.session.rollback()
        flash(f"Error al actualizar usuario: {str(e)}", "error")

    return redirect(url_for('admin_dashboard', tab='usuarios'))


@app.route('/admin/usuarios/<int:id>/rol', methods=['POST'])
def admin_cambiar_rol_usuario(id):
    if 'admin_id' not in session:
        return redirect(url_for('admin_login'))
    if not es_admin_sistema():
        flash("Solo el administrador de sistema puede cambiar roles.", "error")
        return redirect(url_for('admin_dashboard'))

    usuario = Usuario.query.get_or_404(id)
    rol = request.form.get('rol', 'usuario').strip()
    if rol in ROLES_VALIDOS:
        usuario.rol = rol
        db.session.commit()
        flash(f"Rol de '{usuario.username}' actualizado a '{rol}'.", "success")
    return redirect(url_for('admin_dashboard', tab='usuarios'))


@app.route('/admin/perfil')
def admin_perfil():
    if 'admin_id' not in session:
        return redirect(url_for('admin_login'))
    admin = db.session.get(Usuario, session['admin_id'])
    nombre = admin.username if admin else session.get('admin_nombre', 'Administrador')
    return render_template('admin/perfil.html', admin_nombre=nombre)


@app.route('/admin/ver-perfil')
def admin_ver_perfil():
    if 'admin_id' not in session:
        return redirect(url_for('admin_login'))
    admin = db.session.get(Usuario, session['admin_id'])
    return render_template('admin/perfil.html', admin_nombre=admin.username if admin else 'Administrador')


@app.route('/admin/configuracion')
def admin_configuracion():
    if 'admin_id' not in session:
        return redirect(url_for('admin_login'))
    return render_template('admin/configuracion.html')


@app.route('/admin/terminos')
def admin_terminos():
    if 'admin_id' not in session:
        return redirect(url_for('admin_login'))
    return render_template(
        vista_usuario('terminos.html'),
        es_admin=True,
        volver_url=url_for('admin_dashboard', tab='configuracion')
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

    registro = SeguimientoDenuncia(
        denuncia_id=denuncia.id,
        admin_id=session.get('admin_id'),
        accion='cambio_estado',
        estado_resultante=nuevo_estado
    )

    try:
        db.session.add(registro)
        db.session.commit()
        flash(f"Denuncia #{denuncia.id:03d} actualizada a '{nuevo_estado}'.", "success")
    except Exception as e:
        db.session.rollback()
        flash(f"Error al actualizar la denuncia: {str(e)}", "error")
    return redirect(url_for('admin_dashboard'))


@app.route('/admin/denuncia/<int:id>/enviar-departamento', methods=['POST'])
def admin_enviar_departamento(id):
    if 'admin_id' not in session:
        return redirect(url_for('admin_login'))

    denuncia = Denuncia.query.get_or_404(id)
    departamento = request.form.get('departamento', '').strip()
    detalles = request.form.get('detalles_departamento', '').strip()

    if not departamento or departamento not in AREAS_MUNICIPALES:
        flash("Selecciona un área municipal válida.", "error")
        return redirect(url_for('ver_denuncia', id=denuncia.id))

    denuncia.departamento = departamento
    denuncia.comentario_admin = detalles or None
    denuncia.estado = 'En Proceso'

    registro = SeguimientoDenuncia(
        denuncia_id=denuncia.id,
        admin_id=session.get('admin_id'),
        accion='envio_departamento',
        departamento=departamento,
        comentario=detalles or None,
        estado_resultante='En Proceso'
    )

    try:
        db.session.add(registro)
        db.session.commit()
        return render_template('admin/exito_departamento.html', departamento=departamento, denuncia=denuncia)
    except Exception as e:
        db.session.rollback()
        flash(f"Error al enviar a departamento: {str(e)}", "error")
        return redirect(url_for('ver_denuncia', id=denuncia.id))


@app.route('/admin/denuncia/<int:id>/rechazar', methods=['POST'])
def admin_rechazar_denuncia(id):
    if 'admin_id' not in session:
        return redirect(url_for('admin_login'))

    denuncia = Denuncia.query.get_or_404(id)
    motivo = request.form.get('motivo_rechazo', '').strip()
    detalles = request.form.get('detalles_rechazo', '').strip()

    if not motivo:
        flash("Selecciona un motivo de rechazo.", "error")
        return redirect(url_for('ver_denuncia', id=denuncia.id))

    denuncia.motivo_rechazo = motivo
    denuncia.comentario_rechazo = detalles or None
    denuncia.estado = 'Cerrada'

    registro = SeguimientoDenuncia(
        denuncia_id=denuncia.id,
        admin_id=session.get('admin_id'),
        accion='rechazo',
        motivo=motivo,
        comentario=detalles or None,
        estado_resultante='Cerrada'
    )

    try:
        db.session.add(registro)
        db.session.commit()
        return render_template('admin/rechazo_enviado.html', motivo=motivo, denuncia=denuncia)
    except Exception as e:
        db.session.rollback()
        flash(f"Error al rechazar la denuncia: {str(e)}", "error")
        return redirect(url_for('ver_denuncia', id=denuncia.id))


@app.route('/admin/logout')
def admin_logout():
    session.pop('admin_id', None)
    session.pop('admin_nombre', None)
    session.pop('admin_rol', None)
    return redirect(url_for('admin_main'))


if __name__ == '__main__':
    app.run(debug=True)