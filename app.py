from flask import Flask, render_template, redirect, url_for, request, flash
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from models import db, User, Pregunta, Respuesta
from dotenv import load_dotenv
from groq import Groq
import os

load_dotenv()

app = Flask(__name__)
app.config['SECRET_KEY'] = 'clave-secreta-cambiame'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///foro.db'

db.init_app(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'

cliente_ia = Groq(api_key=os.getenv('GROQ_API_KEY'))

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

@app.route('/')
@login_required
def index():
    return render_template('index.html', usuario=current_user)

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        nombre = request.form['nombre']
        email = request.form['email']
        password = request.form['password']

        if User.query.filter_by(email=email).first():
            flash('Ese email ya está registrado')
            return redirect(url_for('register'))

        nuevo_usuario = User(nombre=nombre, email=email)
        nuevo_usuario.set_password(password)
        db.session.add(nuevo_usuario)
        db.session.commit()
        return redirect(url_for('login'))

    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        usuario = User.query.filter_by(email=email).first()

        if usuario and usuario.check_password(password):
            login_user(usuario)
            return redirect(url_for('index'))
        
        flash('Email o contraseña incorrectos')
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

@app.route('/preguntas')
@login_required
def preguntas():
    todas = Pregunta.query.order_by(Pregunta.fecha.desc()).all()
    return render_template('preguntas.html', preguntas=todas)

@app.route('/preguntas/nueva', methods=['GET', 'POST'])
@login_required
def nueva_pregunta():
    if request.method == 'POST':
        titulo = request.form['titulo']
        contenido = request.form['contenido']
        pregunta = Pregunta(titulo=titulo, contenido=contenido, user_id=current_user.id)
        db.session.add(pregunta)
        db.session.commit()

        respuesta_ia = cliente_ia.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {"role": "system", "content": "Eres un asistente experto en programación. Responde de forma clara y concisa en español."},
                {"role": "user", "content": f"Pregunta: {titulo}\n\n{contenido}"}
            ]
        )
        texto_respuesta = respuesta_ia.choices[0].message.content
        respuesta = Respuesta(contenido=texto_respuesta, pregunta_id=pregunta.id, es_ia=True)
        db.session.add(respuesta)
        db.session.commit()

        return redirect(url_for('ver_pregunta', id=pregunta.id))
    return render_template('nueva_pregunta.html')

@app.route('/preguntas/<int:id>')
@login_required
def ver_pregunta(id):
    pregunta = Pregunta.query.get_or_404(id)
    return render_template('ver_pregunta.html', pregunta=pregunta)

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)