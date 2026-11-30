from flask import Flask, render_template, send_from_directory, request

app = Flask(__name__)

@app.route('/js/<path:filename>')
def serve_js(filename):
    return send_from_directory('js', filename)

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/login')
def login():
    return render_template('login.html')

@app.route('/register')
def register():
    return render_template('register.html')

@app.route('/denuncia')
def denuncia():
    return render_template('denuncia.html')

@app.route('/exito', methods=['GET', 'POST'])
def exito():
    return render_template('exito.html')

@app.route('/muro')
def muro():
    return render_template('muro.html')

@app.route('/perfil')
def perfil():
    return render_template('perfil.html')

@app.route('/notificaciones')
def notificaciones():
    return render_template('notificaciones.html')

# Nuevas rutas para el flujo de recuperación de contraseña
@app.route('/recuperar')
def recuperar():
    return render_template('recuperar_pass.html')

@app.route('/verificar-codigo')
def verificar_codigo():
    return render_template('verificar_codigo.html')

@app.route('/cambiar-pass')
def cambiar_pass():
    return render_template('cambiar_pass.html')

# Ruta de Configuración
@app.route('/configuracion')
def configuracion():
    return render_template('configuracion.html')

# Ruta de Tu Perfil
@app.route('/tu-perfil')
def tu_perfil():
    return render_template('tu_perfil.html')

# Ruta de Términos y Condiciones
@app.route('/terminos')
def terminos():
    return render_template('terminos.html')

# --- RUTAS DEL PANEL DE ADMINISTRACIÓN ---
@app.route('/admin/denuncias')
def admin_denuncias():
    return render_template('admin_denuncias.html')

@app.route('/admin/estadisticas')
def admin_estadisticas():
    return render_template('admin_estadisticas.html')

@app.route('/admin/cuenta')
def admin_cuenta():
    return render_template('admin_cuenta.html')

@app.route('/admin/configuracion')
def admin_configuracion():
    return render_template('admin_configuracion.html')

@app.route('/admin/terminos')
def admin_terminos():
    return render_template('admin_terminos.html')

@app.route('/admin/seguimiento-exito')
def admin_seguimiento_exito():
    return render_template('admin_seguimiento_exito.html')

@app.route('/admin/reporte-enviado')
def admin_reporte_enviado():
    return render_template('admin_reporte_enviado.html')

@app.route('/admin/reporte-rechazado')
def admin_reporte_rechazado():
    return render_template('admin_reporte_rechazado.html')

# --- RUTAS DEL PANEL DE AES EL SALVADOR ---
@app.route('/admin/aes/denuncias')
def admin_aes_denuncias():
    return render_template('admin_aes_denuncias.html')

@app.route('/admin/aes/estadisticas')
def admin_aes_estadisticas():
    return render_template('admin_aes_estadisticas.html')

@app.route('/admin/aes/cuenta')
def admin_aes_cuenta():
    return render_template('admin_aes_cuenta.html')

@app.route('/admin/aes/configuracion')
def admin_aes_configuracion():
    return render_template('admin_aes_configuracion.html')

@app.route('/admin/aes/terminos')
def admin_aes_terminos():
    return render_template('admin_aes_terminos.html')

@app.route('/admin/aes/reporte-enviado')
def admin_aes_reporte_enviado():
    return render_template('admin_aes_reporte_enviado.html')

if __name__ == '__main__':
    app.run(debug=True)