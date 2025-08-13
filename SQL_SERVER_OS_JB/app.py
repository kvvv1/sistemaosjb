import os
import shutil
import sqlite3
import pyodbc
from datetime import datetime, timedelta
import pytz
import base64
import logging
from logging.handlers import RotatingFileHandler
from flask import Flask, render_template, request, redirect, url_for, flash, send_from_directory, g, jsonify, abort, send_file
from flask_login import LoginManager, login_user, login_required, logout_user, current_user, UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
import hmac
from werkzeug.utils import secure_filename
from forms import LoginForm, RegisterForm, OSForm, EditOSForm, RequestResetForm, ResetPasswordForm, UpdateProfileForm
from threading import Thread
import schedule
import time
import threading
from config import Config
import ssl
import urllib3
from waitress import serve
import secrets
from flask_mail import Mail, Message
import traceback
import mimetypes
import pandas as pd

# Inicialização global do Flask-Mail
mail = Mail()

def connect_to_sql_server():
    conn_str = (
        'DRIVER={ODBC Driver 18 for SQL Server};'
        'SERVER=srvdb01;DATABASE=SistemaOS;UID=sa;PWD=jblimpeza2015;'
        'TrustServerCertificate=yes;'
    )
    try:
        connection = pyodbc.connect(conn_str)
        return connection
    except pyodbc.Error as e:
        print("Erro ao conectar ao banco de dados:", e)
        app.logger.error(f"Erro de conexão com o banco de dados: {e}")
        return None


# Ignorar a verificação de certificado SSL
ssl._create_default_https_context = ssl._create_unverified_context
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# Flag para evitar execuções simultâneas
sending_reminders = False
send_reminders_lock = threading.Lock()


# Função para obter a hora atual de Brasília
def get_current_brasilia_time():
    brasilia_tz = pytz.timezone('America/Sao_Paulo')
    now_brasilia = datetime.now(brasilia_tz)
    return now_brasilia.strftime('%Y-%m-%d %H:%M:%S')

def remover_pendencias_usuario_inativo(user_id):
    conn = connect_to_sql_server()
    c = conn.cursor()

    # Código SQL permanece o mesmo
    c.execute('''
        DELETE FROM sector 
        WHERE user_id = ? 
        AND (accepted_by IS NULL OR accepted_by = '')
    ''', (user_id,))

    conn.commit()
    conn.close()

def get_pending_os_for_user(user_id):
    conn = connect_to_sql_server()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT os.id, os.name, users.username, os.created_at, os.status, 
               (SELECT COUNT(*) FROM sector WHERE os_id = os.id AND viewed = 0) AS pending_count,
               (SELECT COUNT(*) FROM sector WHERE os_id = os.id) AS total_count,
               CASE 
                   WHEN sector.accepted_by IS NULL OR sector.accepted_by = '' THEN 'Não' 
                   ELSE 'Sim' 
               END AS aceite  -- Adicionando a coluna 'aceite'
        FROM os
        JOIN sector ON os.id = sector.os_id
        JOIN users ON sector.user_id = users.id
        WHERE sector.user_id = ? 
          AND os.status = 'PENDENTE'  -- Mantendo a condição de status
          AND (sector.accepted_by IS NULL OR sector.accepted_by = '')  -- Verifica se não foi aceito
    ''', (user_id,))
    
    pending_os = cursor.fetchall()  # Isso deve retornar uma lista de tuplas
    conn.close()
    
    return pending_os

# Função para criar a aplicação Flask
def create_app():
    app = Flask(__name__, static_folder="static", static_url_path="/static")
    
    # Configurações do Flask-Mail
    app.config['MAIL_SERVER'] = 'smtp.jbconservadora.com.br'
    app.config['MAIL_PORT'] = 587
    app.config['MAIL_USE_TLS'] = True
    app.config['MAIL_USERNAME'] = 'suporteti@jbconservadora.com.br'
    app.config['MAIL_PASSWORD'] = 'Kinghost@2023'
    app.config['MAIL_DEFAULT_SENDER'] = 'suporteti@jbconservadora.com.br'
    app.config['MAIL_MAX_EMAILS'] = None
    app.config['MAIL_ASCII_ATTACHMENTS'] = False
    app.config['MAIL_USE_SSL'] = False
    
    # Configurações adicionais para o email comercial
    app.config['COMMERCIAL_EMAIL'] = 'comercial@jbconservadora.com.br'
    app.config['COMMERCIAL_PASSWORD'] = 'Kinghost@2023'
    
    # Inicializar o Flask-Mail com a aplicação
    mail.init_app(app)
    
    app.secret_key = os.urandom(24)
    app.config['UPLOAD_FOLDER'] = os.path.abspath(os.path.join(os.getcwd(), 'static', 'uploads'))
    app.config['MAX_CONTENT_PATH'] = 16 * 1024 * 1024

    app.config.from_object(Config)

    login_manager = LoginManager()
    login_manager.init_app(app)
    login_manager.login_view = 'login'

    if not os.path.exists('logs'):
        os.mkdir('logs')
    file_handler = RotatingFileHandler('logs/app.log',
                                       maxBytes=10240,
                                       backupCount=10)
    file_handler.setFormatter(
        logging.Formatter(
            '%(asctime)s %(levelname)s: %(message)s [in %(pathname)s:%(lineno)d]'
        ))
    file_handler.setLevel(logging.INFO)
    app.logger.addHandler(file_handler)
    app.logger.setLevel(logging.INFO)
    app.logger.info('Iniciando a aplicação')


    @app.template_filter('datetimeformat')
    def datetimeformat(value, format='%d-%m-%Y %H:%M:%S'):
        try:
            # Converte a string de volta para datetime
            date_obj = datetime.strptime(value, '%Y-%m-%d %H:%M:%S')
            return date_obj.strftime(format)
        except (ValueError, TypeError):
            return value  # Retorna o valor como está se a conversão falhar
    

    
    @app.before_first_request
    def initialize_database():
        # Removida a criação e alteração de tabelas, pois agora é gerenciado diretamente no SQL Server
        app.logger.info("Verificação de inicialização completa.")

    # Função para enviar notificação por e-mail
    def send_email_notification(email, subject, message, os_id, os_name=None, attachments=None, pipedrive=False, tipo=None, motivo_cancelamento=None, motivo_errata=None, campos_alterados=None):
        try:
            # Verifica se message é um dicionário
            if isinstance(message, str):
                message = {'observation': message}  # Converte para dicionário se for string

            app.logger.info(f"Iniciando envio de email para {email}")
            app.logger.info(f"Parâmetros: subject={subject}, os_id={os_id}, os_name={os_name}, pipedrive={pipedrive}")
            
            if not email or '@' not in email:
                app.logger.error(f"Email inválido: {email}")
                return False
                
            host_url = app.config.get('HOST_URL', 'http://192.168.0.79:8080')
            current_year = datetime.utcnow().year
            
            # Credenciais e remetente
            if pipedrive:
                sender = ('JB Conservadora', app.config['COMMERCIAL_EMAIL'])
                app.config['MAIL_DEFAULT_SENDER'] = app.config['COMMERCIAL_EMAIL']
                app.config['MAIL_USERNAME'] = app.config['COMMERCIAL_EMAIL']
                app.config['MAIL_PASSWORD'] = app.config['COMMERCIAL_PASSWORD']
            else:
                sender = ('JB Conservadora', 'suporteti@jbconservadora.com.br')
                app.config['MAIL_DEFAULT_SENDER'] = 'suporteti@jbconservadora.com.br'
                app.config['MAIL_USERNAME'] = 'suporteti@jbconservadora.com.br'
                app.config['MAIL_PASSWORD'] = 'Kinghost@2023'
            
            # Renderiza template HTML com os dados certos
            template_name = 'email_template_pipedrive.html' if pipedrive else 'email_template.html'
            try:
                html_content = render_template(
                    template_name,
                    username=message.get('username'),
                    observation=message.get('observation'),
                    setor_nome=message.get('setor_nome'),
                    os_id=os_id,
                    os_name=os_name,
                    host_url=host_url,
                    current_year=current_year,
                    tipo=tipo,
                    motivo_cancelamento=motivo_cancelamento,
                    motivo_errata=motivo_errata,
                    campos_alterados=campos_alterados
                )

                app.logger.info("Template HTML renderizado com sucesso")
            except Exception as e:
                app.logger.error(f"Erro ao renderizar template: {str(e)}")
                return False
                
            # Criação da mensagem
            try:
                msg = Message(
                    subject=subject,
                    sender=sender,
                    recipients=[email],
                    html=html_content
                )
                app.logger.info("Objeto Message criado com sucesso")
            except Exception as e:
                app.logger.error(f"Erro ao criar objeto Message: {str(e)}")
                return False
                
            # Adicionar logo embutida com cid:logoemail
            try:
                logo_path = os.path.join(app.root_path, 'static', 'images', 'logo.png')  # ajuste se estiver em outro lugar
                if os.path.exists(logo_path):
                    with open(logo_path, 'rb') as f:
                        logo_data = f.read()
                        msg.attach(
                            filename="logo.png",
                            content_type="image/png",
                            data=logo_data,
                            disposition="inline",
                            headers=[("Content-ID", "<logoemail>")]
                        )
                    app.logger.info("Logo adicionada ao e-mail com sucesso.")
                else:
                    app.logger.warning(f"Logo não encontrada em: {logo_path}")
            except Exception as e:
                app.logger.error(f"Erro ao anexar a logo: {str(e)}")
    
            # Adição de anexos
            if attachments:
                for file_path in attachments:
                    try:
                        if not os.path.exists(file_path):
                            app.logger.error(f"Arquivo não encontrado: {file_path}")
                            continue
                            
                        with open(file_path, 'rb') as f:
                            file_content = f.read()
                            file_name = os.path.basename(file_path)
                            msg.attach(
                                filename=file_name,
                                content_type=mimetypes.guess_type(file_path)[0] or 'application/octet-stream',
                                data=file_content
                            )
                        app.logger.info(f"Anexo adicionado com sucesso: {file_name}")
                    except Exception as e:
                        app.logger.error(f"Erro ao adicionar anexo {file_path}: {str(e)}")
                        
            # Enviar email
            app.logger.info("Tentando enviar email via Flask-Mail...")
            try:
                with app.app_context():
                    mail.send(msg)
                app.logger.info("Email enviado com sucesso")
                return True
                    
            except Exception as e:
                app.logger.error(f"Erro ao enviar email via Flask-Mail: {str(e)}")
                app.logger.error(f"Stack trace: {traceback.format_exc()}")
                return False
                
        except Exception as e:
            app.logger.error(f"Erro ao enviar email: {str(e)}")
            app.logger.error(f"Stack trace: {traceback.format_exc()}")
            return False



    # Função para enviar lembretes
    def send_reminders():
        global sending_reminders
        with send_reminders_lock:
            if sending_reminders:
                app.logger.info(
                    "Tarefa de envio de lembretes já está em execução. Ignorando nova execução."
                )
                return

            sending_reminders = True

        with app.app_context():
            try:
                app.logger.info("Iniciando a tarefa de envio de lembretes.")
                conn = connect_to_sql_server()  # Usando a função de conexão com SQL Server
                c = conn.cursor()
                c.execute('''
                    SELECT os.id, os.name, users.email, users.username, sector.id AS sector_id, sector.ultima_notificacao
                    FROM os
                    JOIN sector ON os.id = sector.os_id
                    JOIN users ON sector.user_id = users.id
                    WHERE os.status != 'FINALIZADO' AND sector.viewed = 0
                ''')
                pending_orders = c.fetchall()
                app.logger.info(
                    f"Encontradas {len(pending_orders)} ordens de serviço pendentes."
                )

                now = datetime.utcnow()

                for order in pending_orders:
                    os_id, os_name, email, username, sector_id, ultima_notificacao = order

                    if not ultima_notificacao or (now - datetime.strptime(
                            ultima_notificacao,
                            '%Y-%m-%d %H:%M:%S')).days >= 1:
                        send_app_notification(
                            username,
                            f"Lembrete: A ordem de serviço {os_name} ainda não foi aceita.",
                            os_id)
                        app.logger.info(
                            f"Notificação enviada para o usuário {username} no aplicativo."
                        )

                        subject = "Lembrete: Ordem de Serviço Pendente"
                        message = "Lembrete: A ordem de serviço ainda não foi aceita. Por favor, tome as medidas necessárias."
                        status_code, response_body, response_headers = send_email_notification(
                            email, username, subject, message, os_id, os_name)

                        if status_code:
                            app.logger.info(
                                f"Email enviado para {email} com status {status_code}."
                            )
                            c.execute(
                                'UPDATE sector SET ultima_notificacao = ? WHERE id = ?',
                                (now.strftime('%Y-%m-%d %H:%M:%S'), sector_id))
                            conn.commit()
                        else:
                            app.logger.error(
                                f"Falha ao enviar email para {email}.")

                conn.close()
                app.logger.info("Tarefa de envio de lembretes concluída.")
            except Exception as e:
                app.logger.error(f"Erro ao enviar lembretes: {e}")
            finally:
                with send_reminders_lock:
                    sending_reminders = False

    def send_app_notification(user_id, message, os_id):
        conn = connect_to_sql_server()  # Conecta ao SQL Server
        cursor = conn.cursor()
        created_at = datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')

        try:
            cursor.execute('''
                INSERT INTO notifications (user_id, message, created_at, os_id, is_read)
                VALUES (?, ?, ?, ?, ?)
            ''', (user_id, message, created_at, os_id, 0))  # Define is_read como 0
            conn.commit()
            app.logger.info(f"Notificação criada para o usuário {user_id} com status não lido.")
        except Exception as e:
            app.logger.error(f"Erro ao criar notificação: {e}")
        finally:
            conn.close()




    # Função para carregar usuário pelo ID
    @login_manager.user_loader
    def load_user(user_id):
        conn = connect_to_sql_server()  # Usando a função de conexão com SQL Server
        if not conn:
            app.logger.error("Falha ao conectar ao banco de dados na função load_user.")
            return None  # Retorna None para indicar falha ao carregar o usuário
    
        c = conn.cursor()
        c.execute('SELECT * FROM users WHERE id = ?', (user_id,))
        user = c.fetchone()
        conn.close()
        if user:
            user_obj = UserMixin()
            user_obj.id = user[0]
            user_obj.username = user[1]
            user_obj.password = user[2]
            user_obj.email = user[3]
            user_obj.phone = user[4]
            user_obj.sector = user[5]
            user_obj.is_viewer = user[6]
            return user_obj
        return None


    # Função para ações antes de cada request
    @app.before_request
    def before_request():
        if current_user.is_authenticated:
            conn = connect_to_sql_server()  # Função de conexão com SQL Server
            cursor = conn.cursor()
            cursor.execute('SELECT COUNT(*) FROM notifications WHERE user_id = ? AND is_read = 0', (current_user.id,))
            g.unread_notifications_count = cursor.fetchone()[0]
            conn.close()
        else:
            g.unread_notifications_count = 0


    @app.template_filter('dateformat')
    def dateformat(value, format='%d-%m-%Y'):
        from datetime import datetime
        try:
            # Converte a string para datetime e formata como desejado
            date_obj = datetime.strptime(value, '%Y-%m-%d %H:%M:%S')
            return date_obj.strftime(format)
        except (ValueError, TypeError):
            return value  # Retorna o valor original se não puder formatar


    @app.route('/')
    @login_required
    def index():
        conn = connect_to_sql_server()  # Usando a função de conexão com SQL Server
        c = conn.cursor()

        # Modificação da consulta SQL para SQL Server 2008
        c.execute(
            '''
            SELECT os.id, os.file_path, os.materiais_path, os.additional_file_path, os.created_at, os.name, os.creator_id, users.username,
                   os.status,
                   STUFF((SELECT DISTINCT ',' + sector.name
                          FROM sector
                          WHERE sector.os_id = os.id
                          FOR XML PATH(''), TYPE).value('.', 'NVARCHAR(MAX)'), 1, 1, '') AS sectors,
                   (SELECT COUNT(*) 
                    FROM sector 
                    WHERE sector.os_id = os.id AND (sector.viewed = 0 OR sector.accepted_by IS NULL)) AS pending_count,
                   (SELECT COUNT(*) 
                    FROM sector 
                    WHERE sector.os_id = os.id) AS total_count,
                   (SELECT TOP 1 CASE WHEN sector.viewed = 1 AND sector.accepted_by IS NOT NULL THEN 'ACEITA' ELSE 'PENDENTE' END
                    FROM sector 
                    WHERE sector.os_id = os.id AND sector.user_id = ?
                    ORDER BY sector.viewed DESC) AS user_status
            FROM os
            JOIN users ON os.creator_id = users.id
            WHERE os.status = 'PENDENTE'
              AND (EXISTS (SELECT 1 
                           FROM sector 
                           WHERE sector.os_id = os.id AND sector.user_id = ?)
                   OR EXISTS (SELECT 1 
                              FROM users 
                              WHERE users.id = ? AND users.is_viewer = 1 AND 
                                    EXISTS (SELECT 1 
                                            FROM sector 
                                            WHERE sector.os_id = os.id AND sector.name = users.sector)))
              AND os.canceled = 0
            GROUP BY os.id, os.file_path, os.materiais_path, os.additional_file_path, os.created_at, os.name, os.creator_id, users.username, os.status
            ORDER BY os.created_at DESC
            ''', (current_user.id, current_user.id, current_user.id)
        )

        orders = c.fetchall()

        c.execute(
            'SELECT COUNT(*) FROM notifications WHERE user_id = ? AND is_read = 0',
            (current_user.id,)
        )
        unread_notifications_count = c.fetchone()[0]

        conn.close()

        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return render_template('partials/_orders.html', orders=orders)

        return render_template(
            'index.html',
            orders=orders,
            unread_notifications_count=unread_notifications_count)






    # Função para verificar se o arquivo é permitido (PDF)
    def allowed_file(filename):
        return '.' in filename and filename.rsplit('.',
                                                   1)[1].lower() in {'pdf'}

    # Rota para a página de registro de usuários
    @app.route('/register', methods=['GET', 'POST'])
    @login_required
    def register():
        if current_user.sector != 'ADMIN':
            flash('Apenas o administrador pode registrar novos usuários.')
            return redirect(url_for('index'))
        form = RegisterForm()
        if form.validate_on_submit():
            hashed_password = generate_password_hash(form.password.data, method='sha256')
            is_viewer = 1 if 'is_viewer' in request.form else 0
            conn = connect_to_sql_server()  # Usando a função de conexão com SQL Server
            c = conn.cursor()
            c.execute(
                '''
                INSERT INTO users (username, password, email, phone, sector, is_viewer)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (form.username.data, hashed_password, form.email.data,
                  form.phone.data, form.sector.data, is_viewer))
            conn.commit()
            conn.close()
            flash('Usuário registrado com sucesso!')
            return redirect(url_for('index'))
        return render_template('register.html', form=form)

    
    
    
    # Rota para logout
    @app.route('/logout')
    @login_required
    def logout():
        logout_user()
        resp = redirect(url_for('login'))
        resp.delete_cookie(
            'remember_token')  # Certifique-se de deletar o cookie
        return resp

    # Rota para a página de login
    @app.route('/login', methods=['GET', 'POST'])
    def login():
        form = LoginForm()
        if form.validate_on_submit():
            conn = connect_to_sql_server()
            c = conn.cursor()
            c.execute('SELECT * FROM users WHERE username = ?', (form.username.data,))
            user = c.fetchone()
            conn.close()
            if user and check_password_hash(user[2], form.password.data):
                if user[7] == 1:  # Verifica se o campo 'ativo' é 1 (inativo)
                    flash('Seu acesso foi desativado. Entre em contato com o administrador.')
                    return redirect(url_for('login'))
                user_obj = UserMixin()
                user_obj.id = user[0]
                user_obj.username = user[1]
                user_obj.password = user[2]
                user_obj.email = user[3]
                user_obj.phone = user[4]
                user_obj.sector = user[5]
                user_obj.is_viewer = user[6]
                login_user(user_obj, remember=form.remember_me.data)
                return redirect(url_for('index'))
            flash('Login inválido. Verifique seu usuário e senha.')
        return render_template('login.html', form=form)

    @app.route('/reset_password_request', methods=['GET', 'POST'])
    def reset_password_request():
        if current_user.is_authenticated:
            return redirect(url_for('index'))
        form = RequestResetForm()
        if form.validate_on_submit():
            conn = connect_to_sql_server()
            cursor = conn.cursor()
            cursor.execute('SELECT id, email FROM users WHERE email = ?', (form.email.data,))
            user = cursor.fetchone()
            if user:
                # Gerar token
                token = secrets.token_urlsafe(32)
                expires_at = datetime.utcnow() + timedelta(hours=1)
                
                # Salvar token no banco
                cursor.execute('''
                    INSERT INTO password_reset_tokens (user_id, token, expires_at)
                    VALUES (?, ?, ?)
                ''', (user[0], token, expires_at))
                conn.commit()
                
                # Configurar o e-mail
                app.config['MAIL_SERVER'] = 'smtp.jbconservadora.com.br'
                app.config['MAIL_PORT'] = 587
                app.config['MAIL_USE_TLS'] = True
                app.config['MAIL_USERNAME'] = 'suporteti@jbconservadora.com.br'
                app.config['MAIL_PASSWORD'] = 'Kinghost@2023'
                app.config['MAIL_DEFAULT_SENDER'] = 'suporteti@jbconservadora.com.br'
                app.config['MAIL_MAX_EMAILS'] = None
                app.config['MAIL_ASCII_ATTACHMENTS'] = False
                app.config['MAIL_USE_SSL'] = False
                
                # Enviar e-mail
                reset_url = url_for('reset_password', token=token, _external=True)
                msg = Message('Redefinição de Senha - JB Conservadora',
                            sender=('JB Conservadora', 'suporteti@jbconservadora.com.br'),
                            recipients=[form.email.data])  # Enviar para o e-mail que fez a requisição
                msg.body = f'''Prezado(a) usuário(a),

Você solicitou a redefinição de senha do seu acesso ao sistema JB Conservadora.

Para redefinir sua senha, acesse o seguinte link:
{reset_url}

Este link expira em 1 hora.

Se você não solicitou esta redefinição de senha, ignore este e-mail.

Atenciosamente,
Equipe JB Conservadora
'''
                try:
                    app.logger.info(f"Tentando enviar email para {form.email.data}")
                    app.logger.info(f"Configurações do email: Server={app.config['MAIL_SERVER']}, Port={app.config['MAIL_PORT']}, Username={app.config['MAIL_USERNAME']}")
                    app.logger.info(f"Configurações TLS: MAIL_USE_TLS={app.config['MAIL_USE_TLS']}, MAIL_USE_SSL={app.config['MAIL_USE_SSL']}")
                    mail.send(msg)
                    app.logger.info(f"Email enviado com sucesso para {form.email.data}")
                    flash('Um e-mail com instruções para redefinir sua senha foi enviado.', 'info')
                except Exception as e:
                    app.logger.error(f"Erro ao enviar email: {str(e)}")
                    app.logger.error(f"Detalhes do erro: {type(e).__name__}")
                    app.logger.error(f"Stack trace: {traceback.format_exc()}")
                    flash('Erro ao enviar o e-mail. Por favor, tente novamente mais tarde.', 'error')
                    print(f"Erro ao enviar e-mail: {str(e)}")
            else:
                flash('E-mail não encontrado.', 'error')
            cursor.close()
            conn.close()
            return redirect(url_for('login'))
        return render_template('reset_password_request.html', title='Redefinir Senha', form=form)

    @app.route('/reset_password/<token>', methods=['GET', 'POST'])
    def reset_password(token):
        if current_user.is_authenticated:
            return redirect(url_for('index'))
        
        conn = connect_to_sql_server()
        c = conn.cursor()
        c.execute('''
            SELECT user_id, expires_at 
            FROM password_reset_tokens 
            WHERE token = ? AND used = 0
        ''', (token,))
        result = c.fetchone()
        
        if not result or datetime.utcnow() > result[1]:
            conn.close()
            flash('Link de redefinição de senha inválido ou expirado.')
            return redirect(url_for('reset_password_request'))
        
        form = ResetPasswordForm()
        if form.validate_on_submit():
            # Atualizar senha
            hashed_password = generate_password_hash(form.password.data, method='sha256')
            c.execute('UPDATE users SET password = ? WHERE id = ?', (hashed_password, result[0]))
            
            # Marcar token como usado
            c.execute('UPDATE password_reset_tokens SET used = 1 WHERE token = ?', (token,))
            conn.commit()
            conn.close()
            
            flash('Sua senha foi atualizada com sucesso.')
            return redirect(url_for('login'))
        
        conn.close()
        return render_template('reset_password.html', form=form)

    @app.route('/create', methods=['GET', 'POST'])
    @login_required
    def create_os():
        form = OSForm()
        if form.validate_on_submit():
            file = form.file.data
            materiais_file = form.materiais_file.data
            additional_file = form.additional_file.data
            pipedrive_link = form.pipedrive_link.data
            data_implantacao = form.data_implantacao.data
            numero_contrato = form.numero_contrato.data  # Captura o número do contrato

            # Gera o ID da OS antes de qualquer operação
            id_os = f'OS-{datetime.now().strftime("%Y%m%d%H%M%S")}'
            
            # Verifica se já existe uma OS com este ID
            conn = connect_to_sql_server()
            c = conn.cursor()
            c.execute('SELECT id FROM os WHERE id_os = ?', (id_os,))
            existing_os = c.fetchone()
            
            if existing_os:
                conn.close()
                flash('Erro: Uma OS já foi criada neste momento. Por favor, tente novamente.')
                return render_template('create_os.html', form=form)

            if file and allowed_file(file.filename):
                try:
                    filename = secure_filename(file.filename)
                    file_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                    file.save(file_path)

                    if materiais_file and allowed_file(materiais_file.filename):
                        materiais_filename = secure_filename(materiais_file.filename)
                        materiais_file_path = os.path.join(app.config['UPLOAD_FOLDER'], materiais_filename)
                        materiais_file.save(materiais_file_path)
                    else:
                        materiais_file_path = None
                        materiais_filename = None

                    if additional_file and allowed_file(additional_file.filename):
                        additional_filename = secure_filename(additional_file.filename)
                        additional_file_path = os.path.join(app.config['UPLOAD_FOLDER'], additional_filename)
                        additional_file.save(additional_file_path)
                        additional_file_name = form.additional_file_title.data
                    else:
                        additional_file_path = None
                        additional_filename = None
                        additional_file_name = None

                    relative_file_path = filename
                    relative_materiais_file_path = materiais_filename
                    relative_additional_file_path = additional_filename
                    created_at = get_current_brasilia_time()

                    # Usar uma transação para garantir consistência
                    conn.autocommit = False
                    try:
                        # Inserir a nova OS na tabela 'os'
                        c.execute('''
                            INSERT INTO os (file_path, materiais_path, additional_file_path, additional_file_name, created_at, name, creator_id, id_os, numero_contrato, vale_transporte, material, equipamento, cartao_produtividade, cesta_basica, cartao_combustivel, plano_saude, contratar_funcionario_proprio, pipedrive_link, empresa_simples, retencao_issqn, administradora, administradora_nome, email_faturamento, responsavel_financeiro, telefone_financeiro, data_implantacao, canceled, status)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        ''', (
                            relative_file_path, relative_materiais_file_path, relative_additional_file_path, additional_file_name, created_at, form.name.data, current_user.id, id_os, numero_contrato, form.vale_transporte.data or '', form.material.data or '',
                            form.equipamento.data or '', form.cartao_produtividade.data or '', form.cesta_basica.data or '', form.cartao_combustivel.data or '', form.plano_saude.data or '', form.contratar_funcionario_proprio.data or '', pipedrive_link, form.empresa_simples.data or '',
                            form.retencao_issqn.data or '', form.administradora.data or '', form.administradora_nome.data or '', form.email_faturamento.data or '', form.responsavel_financeiro.data or '', form.telefone_financeiro.data or '', data_implantacao, 0, 'PENDENTE'
                        ))

                        # Obter o ID gerado da OS
                        os_id = c.execute('SELECT @@IDENTITY').fetchone()[0]

                        # Inserir a primeira versão na tabela 'os_versions'
                        c.execute('''
                            INSERT INTO os_versions (os_id, file_path, created_at, version_number, materiais_path, additional_file_path, additional_file_name)
                            VALUES (?, ?, ?, ?, ?, ?, ?)
                        ''', (os_id, relative_file_path, created_at, 1, relative_materiais_file_path, relative_additional_file_path, additional_file_name))

                        # Adicionar setores responsáveis
                        sectors = []
                        if form.rh.data:
                            sectors.append('RH')
                        if form.semst.data:
                            sectors.append('SEMST')
                        if form.comercial.data:
                            sectors.append('COMERCIAL')
                        if form.financeiro.data:
                            sectors.append('FINANCEIRO')
                        if form.suprimentos.data:
                            sectors.append('SUPRIMENTOS')
                        if form.operacional.data:
                            sectors.append('OPERACIONAL')
                        if form.dp.data:
                            sectors.append('DP')
                        if form.ti.data:
                            sectors.append('TI')
                        if form.contabilidade.data:
                            sectors.append('CONTABILIDADE')

                        for sector_name in sectors:
                            c.execute('SELECT id, username FROM users WHERE sector = ? AND is_viewer = 0 AND ativo = 0', (sector_name,))
                            users = c.fetchall()
                            for user in users:
                                c.execute('''
                                    INSERT INTO sector (name, os_id, user_id, viewed)
                                    VALUES (?, ?, ?, ?)
                                ''', (sector_name, os_id, user[0], 0))

                            # Enviar notificações para os usuários responsáveis
                            for user in users:
                                c.execute('SELECT email, username FROM users WHERE id = ?', (user[0],))
                                chief_email, chief_name = c.fetchone()
                                message = {
                                    'username': chief_name,
                                    'observation': f'A OS <strong>{form.name.data}</strong> foi criada. Verifique os detalhes abaixo.',
                                    'setor_nome': sector_name
                                }
                                
                                # Configurar o e-mail
                                app.config['MAIL_SERVER'] = 'smtp.jbconservadora.com.br'
                                app.config['MAIL_PORT'] = 587
                                app.config['MAIL_USE_TLS'] = True
                                app.config['MAIL_USERNAME'] = 'suporteti@jbconservadora.com.br'
                                app.config['MAIL_PASSWORD'] = 'Kinghost@2023'
                                app.config['MAIL_DEFAULT_SENDER'] = 'suporteti@jbconservadora.com.br'
                                app.config['MAIL_MAX_EMAILS'] = None
                                app.config['MAIL_ASCII_ATTACHMENTS'] = False
                                app.config['MAIL_USE_SSL'] = False
                                
                                try:
                                    app.logger.info(f"Tentando enviar email para {chief_email}")
                                    app.logger.info(f"Configurações do email: Server={app.config['MAIL_SERVER']}, Port={app.config['MAIL_PORT']}, Username={app.config['MAIL_USERNAME']}")
                                    app.logger.info(f"Configurações TLS: MAIL_USE_TLS={app.config['MAIL_USE_TLS']}, MAIL_USE_SSL={app.config['MAIL_USE_SSL']}")
                                    
                                    send_email_notification(
                                        email=chief_email,
                                        subject='Nova OS Criada - JB Conservadora',
                                        message={
                                            'username': chief_name,
                                            'setor_nome': sector_name
                                        },
                                        os_id=os_id,
                                        os_name=form.name.data,
                                        attachments=None,
                                        pipedrive=False,
                                        tipo='criada'
                                    )


                                    app.logger.info(f"Email enviado com sucesso para {chief_email}")
                                except Exception as e:
                                    app.logger.error(f"Erro ao enviar email: {str(e)}")
                                    app.logger.error(f"Detalhes do erro: {type(e).__name__}")
                                    app.logger.error(f"Stack trace: {traceback.format_exc()}")
                                    print(f"Erro ao enviar e-mail: {str(e)}")
                                
                                c.execute('''
                                    INSERT INTO notifications (user_id, message, created_at, os_id)
                                    VALUES (?, ?, ?, ?)
                                ''', (user[0], f'Nova OS criada: {form.name.data}', created_at, os_id))

                        # Commit da transação
                        conn.commit()

                        if pipedrive_link:
                            # Enviar email para Pipedrive
                            subject = 'Documentos da Ordem de Serviço'
                            message = 'Segue em anexo os documentos relacionados à ordem de serviço.'
                            attachments = [os.path.join(app.config['UPLOAD_FOLDER'], relative_file_path)]
                            if relative_materiais_file_path:
                                attachments.append(os.path.join(app.config['UPLOAD_FOLDER'], relative_materiais_file_path))
                            if relative_additional_file_path:
                                attachments.append(os.path.join(app.config['UPLOAD_FOLDER'], relative_additional_file_path))
                            
                            send_email_notification(
                                email=pipedrive_link,
                                subject=subject,
                                message=message,
                                os_id=os_id,
                                os_name=form.name.data,
                                attachments=attachments,
                                pipedrive=True
                            )


                        flash('Ordem de serviço criada com sucesso!')
                        return jsonify({'redirect': url_for('view_os', id=os_id)})

                    except Exception as e:
                        conn.rollback()
                        app.logger.error(f"Erro ao criar OS: {str(e)}")
                        flash('Erro ao criar a OS. Por favor, tente novamente.')
                        return render_template('create_os.html', form=form)
                    finally:
                        conn.close()

                except Exception as e:
                    app.logger.error(f"Erro ao salvar arquivos: {str(e)}")
                    flash('Erro ao salvar os arquivos. Por favor, tente novamente.')
                    return render_template('create_os.html', form=form)

        return render_template('create_os.html', form=form)



    # Função para formatar as datas no formato DD/MM/YYYY
    def format_date(date_str):
        if not date_str:
            return ''
        try:
            return datetime.strptime(date_str, '%Y-%m-%d').strftime('%d/%m/%Y')
        except ValueError:
            try:
                return datetime.strptime(date_str, '%Y-%m-%d %H:%M:%S').strftime('%d/%m/%Y')
            except ValueError:
                return date_str  # Se não conseguir formatar, retorna o valor original

    @app.route('/view/<int:id>', methods=['GET', 'POST'])
    def view_os(id):
        conn = connect_to_sql_server()
        conn.autocommit = True
        cursor = conn.cursor()

        # Buscar os detalhes da ordem de serviço
        cursor.execute('''
            SELECT os.*, users.username AS creator_username, 
                   CAST(os.created_at AS VARCHAR) AS created_at_str
            FROM os
            LEFT JOIN users ON os.creator_id = users.id
            WHERE os.id = ?
        ''', (id,))
        order = cursor.fetchone()

        if not order:
            flash('Ordem de serviço não encontrada.')
            return redirect(url_for('index'))

        # Converter o resultado para um dicionário
        order = dict(zip([column[0] for column in cursor.description], order))

        # Verificar se o usuário está autenticado
        if current_user.is_authenticated:
            # O usuário está logado, você pode acessar current_user.id
            cursor.execute('SELECT id FROM notifications WHERE user_id = ? AND os_id = ? AND is_read = 0', (current_user.id, id))
            notification_id = cursor.fetchone()
            if notification_id:
                notification_id = dict(zip([column[0] for column in cursor.description], notification_id))
                cursor.execute('UPDATE notifications SET is_read = 1 WHERE id = ?', (notification_id['id'],))
                conn.commit()
        else:
            # O usuário não está logado, redirecione para a página de login ou exiba uma mensagem
            flash('Você precisa estar logado para acessar esta funcionalidade.')
            return redirect(url_for('login'))  # Redireciona para a página de login

        # Verificar e formatar caminho de arquivo
        for path_key in ['file_path', 'materiais_path', 'additional_file_path']:
            if order.get(path_key):
                order[path_key] = os.path.basename(order[path_key])  # Mantém apenas o nome do arquivo

        # Formatar a data de criação (created_at) para o formato DD/MM/YYYY
        created_at = order.get('created_at_str')
        if created_at:
            try:
                created_at_dt = datetime.strptime(created_at, '%Y-%m-%d %H:%M:%S')
                order['created_at'] = created_at_dt.strftime('%d/%m/%Y')
            except ValueError:
                order['created_at'] = created_at.split(' ')[0]  # Usa apenas a parte da data se a conversão falhar
        else:
            order['created_at'] = 'N/A'

        # Buscar as versões relacionadas a essa OS na tabela os_versions
        cursor.execute('''
            SELECT version_number, file_path, created_at, materiais_path, additional_file_path, additional_file_name, id
            FROM os_versions
            WHERE os_id = ?
            ORDER BY version_number DESC
        ''', (id,))
        versions = cursor.fetchall()
        versions = [dict(zip([column[0] for column in cursor.description], version)) for version in versions]

        # Buscar os setores envolvidos na OS
        cursor.execute('SELECT DISTINCT name FROM sector WHERE os_id = ?', (id,))
        sectors_result = cursor.fetchall()
        sectors = [dict(zip([column[0] for column in cursor.description], row))['name'] for row in sectors_result]

        sector_data = []
        for sector_name in sectors:
            cursor.execute('''
                SELECT users.username, sector.viewed, sector.accepted_at, users.id AS user_id, sector.id AS sector_id 
                FROM users 
                JOIN sector ON users.id = sector.user_id 
                WHERE sector.os_id = ? AND sector.name = ? AND users.is_viewer = 0
            ''', (id, sector_name))
            users = cursor.fetchall()
            sector_data.append({
                'name': sector_name,
                'users': [dict(zip([column[0] for column in cursor.description], user)) for user in users]
            })

        # Verificar se os dados estão corretos
        if not sector_data:
            flash('Nenhum setor responsável foi encontrado.')

        # Buscar observações relacionadas à OS
        cursor.execute('SELECT id, os_id, sector, observation, responsible, created_at FROM observations WHERE os_id = ?', (id,))
        observations = cursor.fetchall()
        observations = [dict(zip([column[0] for column in cursor.description], observation)) for observation in observations]

        # Formatar datas adicionais se necessário
        order['data_implantacao'] = format_date(order.get('data_implantacao'))

        # Renderizar a página com as datas formatadas
        return render_template(
            'view_os.html',
            order=order,
            versions=versions,  # Passa as versões para o template
            sectors=sector_data,
            creator={'username': order.get('creator_username') or 'Desconhecido'},
            observations=observations,
            is_creator=current_user.id == order['creator_id']
        )

    @app.route('/uploads/<path:filename>')
    @login_required
    def uploaded_file(filename):
        upload_folder = os.path.abspath(app.config['UPLOAD_FOLDER'])
        full_path = os.path.normpath(os.path.join(upload_folder, filename))
        app.logger.info(f"Tentando acessar: {full_path}")

        if not os.path.isfile(full_path):
            app.logger.warning(f"Arquivo não encontrado: {full_path}")
            abort(404, description="Arquivo não encontrado.")

        return send_from_directory(upload_folder, filename)

    # Rota para download de arquivo
    @app.route('/download/<int:id>')
    @login_required
    def download_file(id):
        conn = connect_to_sql_server()
        cursor = conn.cursor()
        cursor.execute("SELECT file_path FROM os WHERE id = ?", (id,))
        result = cursor.fetchone()
        conn.close()

        if not result:
            flash('Arquivo não encontrado.')
            return redirect(url_for('index'))

        file_path = result[0]
        filename = os.path.basename(file_path)

        return send_from_directory(app.config['UPLOAD_FOLDER'],
                                   filename,
                                   as_attachment=True)


    # Rota para marcar visualização de setor
    @app.route('/mark_viewed/<int:sector_id>')
    @login_required
    def mark_viewed(sector_id):
        viewed_at = get_current_brasilia_time()
        conn = connect_to_sql_server()
        cursor = conn.cursor()

        # Atualizar o setor para marcar como visualizado
        cursor.execute('UPDATE sector SET viewed = 1, viewed_at = ? WHERE id = ?', (viewed_at, sector_id))
        conn.commit()

        # Buscar o ID da ordem de serviço associada
        cursor.execute('SELECT os_id FROM sector WHERE id = ?', (sector_id,))
        result = cursor.fetchone()
        if not result:
            conn.close()
            flash('Setor não encontrado.')
            return redirect(url_for('index'))

        os_id = result[0]

        # Verificar quantos setores pendentes restam
        cursor.execute('SELECT COUNT(*) FROM sector WHERE os_id = ? AND (viewed = 0 OR accepted_by IS NULL)', (os_id,))
        pending_count = cursor.fetchone()[0]

        if pending_count == 0:
            # Atualizar o status da OS para 'FINALIZADO'
            cursor.execute('UPDATE os SET status = ? WHERE id = ?', ('FINALIZADO', os_id))
            conn.commit()
            send_finalized_notification(os_id)
        else:
            # Atualizar o status da OS para 'PENDENTE'
            cursor.execute('UPDATE os SET status = ? WHERE id = ?', ('PENDENTE', os_id))

        conn.commit()
        conn.close()

        return redirect(url_for('view_os', id=os_id))


    # Função para enviar notificação quando a OS for finalizada
    def send_finalized_notification(os_id):
        conn = connect_to_sql_server()
        cursor = conn.cursor()

        # Buscar o nome da OS
        cursor.execute('SELECT name FROM os WHERE id = ?', (os_id,))
        result = cursor.fetchone()
        if not result:
            conn.close()
            flash('Ordem de serviço não encontrada.')
            return
        os_name = result[0]

        # Enviar notificação para o setor comercial
        cursor.execute('SELECT id, email, username FROM users WHERE sector = ? AND is_viewer = 0', ('COMERCIAL',))
        commercial_users = cursor.fetchall()

        message = f"A ordem de serviço {os_name} foi finalizada por todos os setores."
        for user in commercial_users:
            send_email_notification(user[1], user[2], "OS Finalizada", message, os_id, os_name)
            send_app_notification(user[0], message, os_id)

        conn.close()

    # Rota para a página de gerenciamento de usuários
    @app.route('/manage', methods=['GET', 'POST'])
    @login_required
    def manage():
        if current_user.sector != 'ADMIN':
            flash('Acesso negado.')
            return redirect(url_for('index'))

        conn = connect_to_sql_server()
        cursor = conn.cursor()

        if request.method == 'POST':
            username = request.form.get('username')
            password = request.form.get('password')
            email = request.form.get('email')
            phone = request.form.get('phone')
            sector = request.form.get('sector')
            is_viewer = 1 if 'is_viewer' in request.form else 0

            hashed_password = generate_password_hash(password, method='sha256')
            cursor.execute(
                '''
                INSERT INTO users (username, password, email, phone, sector, is_viewer)
                VALUES (?, ?, ?, ?, ?, ?)
                ''', (username, hashed_password, email, phone, sector, is_viewer))
            conn.commit()
            flash('Usuário adicionado com sucesso!')

        cursor.execute('SELECT * FROM users')
        users = cursor.fetchall()

        cursor.execute('SELECT DISTINCT sector FROM users')
        sectors = cursor.fetchall()
        sector_data = []
        for sector in sectors:
            cursor.execute('SELECT username, is_viewer FROM users WHERE sector = ?', (sector[0],))
            sector_users = cursor.fetchall()
            sector_data.append({
                'name': sector[0],
                'users': [{'username': user[0], 'is_viewer': user[1]} for user in sector_users]
            })

        conn.close()
        return render_template('manage.html', users=users, sectors=sector_data)


    # Rota para editar um usuário
    @app.route('/edit_user/<int:user_id>', methods=['GET', 'POST'])
    @login_required
    def edit_user(user_id):
        if current_user.sector != 'ADMIN':
            flash('Acesso negado.')
            return redirect(url_for('index'))

        # Conectando ao SQL Server usando a função de conexão criada
        conn = connect_to_sql_server()
        cursor = conn.cursor()

        if request.method == 'POST':
            username = request.form.get('username')
            email = request.form.get('email')
            phone = request.form.get('phone')
            sector = request.form.get('sector')
            password = request.form.get('password')
            is_viewer = 1 if 'is_viewer' in request.form else 0
            ativo = 0 if 'ativo' in request.form else 1  # 0 = ativo, 1 = inativo

            if password:
                hashed_password = generate_password_hash(password, method='sha256')
                cursor.execute('''
                    UPDATE users
                    SET username = ?, email = ?, phone = ?, sector = ?, password = ?, is_viewer = ?, ativo = ?
                    WHERE id = ?
                ''', (username, email, phone, sector, hashed_password, is_viewer, ativo, user_id))
            else:
                cursor.execute('''
                    UPDATE users
                    SET username = ?, email = ?, phone = ?, sector = ?, is_viewer = ?, ativo = ?
                    WHERE id = ?
                ''', (username, email, phone, sector, is_viewer, ativo, user_id))

            conn.commit()

            # Se o usuário foi marcado como inativo, remover pendências
            if ativo == 1:
                remover_pendencias_usuario_inativo(user_id)

            conn.close()
            flash('Informações do usuário atualizadas com sucesso.')
            return redirect(url_for('manage'))

        cursor.execute('SELECT * FROM users WHERE id = ?', (user_id,))
        user = cursor.fetchone()
        conn.close()

        if not user:
            flash('Usuário não encontrado.')
            return redirect(url_for('manage'))

        return render_template('edit_user.html', user=user)

   
    # Rota para limpar ordens de serviço
    @app.route('/clear_os', methods=['POST'])
    @login_required
    def clear_os():
        if current_user.sector != 'ADMIN':
            flash('Acesso negado.')
            return redirect(url_for('index'))

        # Conectando ao SQL Server usando a função de conexão criada
        conn = connect_to_sql_server()
        cursor = conn.cursor()
        cursor.execute('DELETE FROM os')
        cursor.execute('DELETE FROM sector')
        conn.commit()
        conn.close()

        flash('Todas as ordens de serviço foram removidas com sucesso.')
        return redirect(url_for('manage'))


    # Rota para deletar um usuário
    @app.route('/delete_user/<int:user_id>', methods=['POST'])
    @login_required
    def delete_user(user_id):
        if current_user.sector != 'ADMIN':
            flash('Acesso negado.')
            return redirect(url_for('index'))

        conn = connect_to_sql_server()
        cursor = conn.cursor()
        cursor.execute('DELETE FROM users WHERE id = ?', (user_id,))
        conn.commit()
        conn.close()
        flash('Usuário removido com sucesso.')
        return redirect(url_for('manage'))


    # Rota para retornar uma OS com observação
    @app.route('/return/<int:sector_id>', methods=['POST'])
    @login_required
    def return_os(sector_id):
        observation = request.form.get('observation')
        responsible = current_user.username
        created_at = get_current_brasilia_time()

        conn = connect_to_sql_server()
        cursor = conn.cursor()

        try:
            cursor.execute('SELECT os_id, name FROM sector WHERE id = ?', (sector_id,))
            result = cursor.fetchone()
            if not result:
                flash('Setor não encontrado.')
                return redirect(url_for('index'))

            os_id, sector_name = result

            cursor.execute(
                '''
                INSERT INTO observations (os_id, sector, observation, responsible, created_at)
                VALUES (?, ?, ?, ?, ?)
                ''', (os_id, sector_name, 'Recusa: ' + observation, responsible, created_at))

            cursor.execute(
                '''
                UPDATE sector 
                SET status = 'RECUSADO', viewed = 0, accepted_by = ?, accepted_at = ? 
                WHERE id = ?
                ''', (responsible, created_at, sector_id))

            cursor.execute('SELECT creator_id FROM os WHERE id = ?', (os_id,))
            creator_id = cursor.fetchone()[0]
            cursor.execute('SELECT email, username FROM users WHERE id = ?', (creator_id,))
            creator_email, creator_name = cursor.fetchone()
            cursor.execute('SELECT name FROM os WHERE id = ?', (os_id,))
            os_name = cursor.fetchone()[0]

            cursor.execute('UPDATE os SET status = ? WHERE id = ?', ('PENDENTE', os_id))

            conn.commit()

            subject = 'Retorno sobre a OS'
            message = f'A Ordem de Serviço foi retornada pelo setor {sector_name} com a seguinte observação: {observation}.'
            send_email_notification(creator_email, creator_name, subject, message, os_id, os_name)

            cursor.execute(
                '''
                INSERT INTO notifications (user_id, message, created_at, os_id)
                VALUES (?, ?, ?, ?)
                ''', (creator_id, f'Retorno sobre a OS {os_name}: {observation}', created_at, os_id))
            conn.commit()

            conn.close()

        except Exception as e:
            print(f"Error: {e}")
            flash('Ocorreu um erro ao processar a recusa. Tente novamente.')
            conn.close()

        flash('Observação enviada ao criador da OS.')
        return redirect(url_for('view_os', id=os_id))


    # Rota para adicionar observação a uma OS
    @app.route('/add_observation/<int:id>', methods=['POST'])
    @login_required
    def add_observation(id):
        observation = request.form.get('observation')
        sector = current_user.sector
        responsible = current_user.username
        created_at = get_current_brasilia_time()

        conn = connect_to_sql_server()  # Função de conexão com o SQL Server
        cursor = conn.cursor()

        try:
            # Inserir a observação
            cursor.execute(
                '''
                INSERT INTO observations (os_id, sector, observation, responsible, created_at)
                VALUES (?, ?, ?, ?, ?)
                ''', (id, sector, observation, responsible, created_at)
            )

            # Buscar o criador da OS
            cursor.execute('SELECT creator_id FROM os WHERE id = ?', (id,))
            creator_id = cursor.fetchone()[0]
            cursor.execute('SELECT email, username FROM users WHERE id = ?', (creator_id,))
            creator_email, creator_name = cursor.fetchone()
            cursor.execute('SELECT name FROM os WHERE id = ?', (id,))
            os_name = cursor.fetchone()[0]

            conn.commit()

            # Enviar notificação ao criador
            subject = 'Nova Observação na OS'
            
            # Preparar dados para o template de e-mail
            message = {
                'username': creator_name,
                'observation': observation,
                'setor_nome': sector
            }
            
            send_email_notification(
                email=creator_email,
                subject=subject,
                message=message,
                os_id=id,
                os_name=os_name,
                attachments=None,
                pipedrive=False,
                tipo='observacao'  # Define o tipo como 'observacao' para formatação correta
            )

            cursor.execute(
                '''
                INSERT INTO notifications (user_id, message, created_at, os_id)
                VALUES (?, ?, ?, ?)
                ''',
                (creator_id, f'Nova observação na OS {os_name}: {observation}', created_at, id)
            )
            conn.commit()

            # Notificar usuários do setor
            if current_user.id == creator_id:
                cursor.execute('SELECT DISTINCT user_id FROM sector WHERE os_id = ?', (id,))
                users = cursor.fetchall()
                for user in users:
                    cursor.execute('SELECT email, username FROM users WHERE id = ?', (user[0],))
                    sector_email, sector_name = cursor.fetchone()
                    
                    # Preparar dados para o template de e-mail
                    message = {
                        'username': sector_name,
                        'observation': observation,
                        'setor_nome': sector
                    }
                    
                    send_email_notification(
                        email=sector_email,
                        subject=subject,
                        message=message,
                        os_id=id,
                        os_name=os_name,
                        attachments=None,
                        pipedrive=False,
                        tipo='observacao'  # Define o tipo como 'observacao' para formatação correta
                    )
                    
                    cursor.execute(
                        '''
                        INSERT INTO notifications (user_id, message, created_at, os_id)
                        VALUES (?, ?, ?, ?)
                        ''', (user[0], f'Nova observação na OS {os_name}: {observation}', created_at, id))
                conn.commit()

            # Notificar setor comercial, se necessário
            if sector == 'COMERCIAL':
                cursor.execute(
                    'SELECT email, username, id FROM users WHERE sector = ? AND is_viewer = 0',
                    (sector,)
                )
                commercial_users = cursor.fetchall()
                for user in commercial_users:
                    # Preparar dados para o template de e-mail
                    message = {
                        'username': user[1],
                        'observation': observation,
                        'setor_nome': sector
                    }
                    
                    send_email_notification(
                        email=user[0],
                        subject=subject,
                        message=message,
                        os_id=id,
                        os_name=os_name,
                        attachments=None,
                        pipedrive=False,
                        tipo='observacao'  # Define o tipo como 'observacao' para formatação correta
                    )
                    
                    cursor.execute(
                        '''
                        INSERT INTO notifications (user_id, message, created_at, os_id)
                        VALUES (?, ?, ?, ?)
                        ''', (user[2], f'Nova observação na OS {os_name}: {observation}', created_at, id))
                conn.commit()

            conn.close()

        except Exception as e:
            print(f"Error: {e}")
            flash('Ocorreu um erro ao adicionar a observação. Tente novamente.')
            conn.close()

        flash('Observação adicionada com sucesso.')
        return redirect(url_for('view_os', id=id))

    @app.route('/edit_observation_ajax', methods=['POST'])
    @login_required
    def edit_observation_ajax():
        obs_id = request.form.get('obs_id')
        new_obs = request.form.get('observation')
        conn = connect_to_sql_server()
        cursor = conn.cursor()
        
        # Selecionar a observação e convertê-la para dicionário
        cursor.execute("SELECT id, os_id, sector, observation, responsible, created_at FROM observations WHERE id = ?", (obs_id,))
        row = cursor.fetchone()
        
        if not row:
            conn.close()
            return jsonify({'success': False, 'message': 'Observação não encontrada.'})
            
        # Convertendo resultado para dicionário
        obs = dict(zip([column[0] for column in cursor.description], row))
        
        # Verificar permissão: só o responsável ou admin pode editar
        if current_user.username != obs['responsible'] and current_user.sector != 'ADMIN':
            conn.close()
            return jsonify({'success': False, 'message': 'Sem permissão para editar esta observação.'})
            
        # Atualizar a observação
        cursor.execute("UPDATE observations SET observation = ? WHERE id = ?", (new_obs, obs_id))
        conn.commit()
        conn.close()
        
        return jsonify({'success': True})


    @app.route('/delete_observation_ajax', methods=['POST'])
    @login_required
    def delete_observation_ajax():
        obs_id = request.form.get('obs_id')
        conn = connect_to_sql_server()
        cursor = conn.cursor()
        
        # Selecionar a observação e convertê-la para dicionário
        cursor.execute("SELECT id, os_id, sector, observation, responsible, created_at FROM observations WHERE id = ?", (obs_id,))
        row = cursor.fetchone()
        
        if not row:
            conn.close()
            return jsonify({'success': False, 'message': 'Observação não encontrada.'})
            
        # Convertendo resultado para dicionário
        obs = dict(zip([column[0] for column in cursor.description], row))
        
        # Verificar permissão: só o responsável ou admin pode excluir
        if current_user.username != obs['responsible'] and current_user.sector != 'ADMIN':
            conn.close()
            return jsonify({'success': False, 'message': 'Sem permissão para excluir esta observação.'})
            
        # Excluir a observação
        cursor.execute("DELETE FROM observations WHERE id = ?", (obs_id,))
        conn.commit()
        conn.close()
        
        return jsonify({'success': True})



    # Rota para visualizar notificações
    @app.route('/notifications')
    @login_required
    def notifications():
        try:
            conn = connect_to_sql_server()  # Função de conexão com SQL Server 2008
            cursor = conn.cursor()
    
            cursor.execute(
                '''
                SELECT id, message, is_read, os_id 
                FROM notifications 
                WHERE user_id = ? 
                ORDER BY created_at DESC
                ''', (current_user.id,)
            )
            notifications = cursor.fetchall()
            app.logger.info(f"Notificações carregadas para o usuário {current_user.id}: {len(notifications)} notificações encontradas.")
            conn.close()
    
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return render_template('partials/_notifications.html',
                                       notifications=notifications)
    
            return render_template('notifications.html',
                                   notifications=notifications)
        except Exception as e:
            app.logger.error(f"Erro ao carregar notificações: {e}")
            flash('Ocorreu um erro ao carregar as notificações.')
            return redirect(url_for('index'))


    @app.route('/notifications/mark_as_read/<int:notification_id>')
    @login_required
    def mark_as_read(notification_id):
        conn = connect_to_sql_server()
        cursor = conn.cursor()
        try:
            # Atualiza a notificação para lida
            cursor.execute(
                'UPDATE notifications SET is_read = 1 WHERE id = ? AND user_id = ?',
                (notification_id, current_user.id)
            )
            conn.commit()

            # Fecha a conexão e redireciona para a página de notificações
            conn.close()
            return redirect(url_for('notifications'))
        except Exception as e:
            conn.close()
            app.logger.error(f"Erro ao marcar notificação como lida: {e}")
            flash('Erro ao marcar a notificação como lida.')
            return redirect(url_for('notifications'))






    # Rota para marcar todas as notificações como lidas
    @app.route('/notifications/mark_all_as_read')
    @login_required
    def mark_all_as_read():
        conn = connect_to_sql_server()  # Função de conexão com SQL Server 2008
        cursor = conn.cursor()

        try:
            cursor.execute('UPDATE notifications SET is_read = 1 WHERE user_id = ?', (current_user.id,))
            conn.commit()
            app.logger.info(f"Todas as notificações do usuário {current_user.id} marcadas como lidas.")
        except Exception as e:
            app.logger.error(f"Erro ao marcar todas as notificações como lidas: {e}")
            flash('Ocorreu um erro ao marcar todas as notificações como lidas.')
        finally:
            conn.close()

        return redirect(url_for('notifications'))


    # Rota para limpar notificações lidas
    @app.route('/notifications/clear_read')
    @login_required
    def clear_read_notifications():
        conn = connect_to_sql_server()  # Função de conexão com SQL Server 2008
        cursor = conn.cursor()

        try:
            cursor.execute('DELETE FROM notifications WHERE user_id = ? AND is_read = 1', (current_user.id,))
            conn.commit()
            flash('Notificações lidas limpas com sucesso.')
        except Exception as e:
            app.logger.error(f"Erro ao limpar notificações lidas: {e}")
            flash('Ocorreu um erro ao limpar as notificações lidas.')
        finally:
            conn.close()

        return redirect(url_for('notifications'))

    # Rota para aceitar ordem de serviço
    @app.route('/accept/<int:sector_id>', methods=['POST'])
    @login_required
    def accept_os(sector_id):
        accepted_at = get_current_brasilia_time()
        conn = connect_to_sql_server()  # Função de conexão com SQL Server 2008
        cursor = conn.cursor()

        try:
            cursor.execute('''
                UPDATE sector 
                SET viewed = 1, accepted_by = ?, accepted_at = ? 
                WHERE id = ? AND user_id = ? AND user_id IN (SELECT id FROM users WHERE is_viewer = 0)
            ''', (current_user.username, accepted_at, sector_id, current_user.id))

            cursor.execute('SELECT os_id FROM sector WHERE id = ?', (sector_id,))
            os_id = cursor.fetchone()[0]

            cursor.execute('SELECT COUNT(*) FROM sector WHERE os_id = ? AND (viewed = 0 OR accepted_by IS NULL)', (os_id,))
            pending_count = cursor.fetchone()[0]

            if pending_count == 0:
                cursor.execute('UPDATE os SET status = ? WHERE id = ?', ('FINALIZADO', os_id))
                conn.commit()
                send_finalized_notification(os_id)
            else:
                cursor.execute('UPDATE os SET status = ? WHERE id = ?', ('PENDENTE', os_id))

            conn.commit()
        except Exception as e:
            app.logger.error(f"Erro ao aceitar a ordem de serviço: {e}")
            flash('Ocorreu um erro ao aceitar a ordem de serviço.')
        finally:
            conn.close()

        return redirect(url_for('view_os', id=os_id))

    @app.route('/unread_notifications_count')
    @login_required
    def unread_notifications_count():
        try:
            conn = connect_to_sql_server()
            cursor = conn.cursor()
    
            # Consulta para contar notificações não lidas
            cursor.execute(
                'SELECT COUNT(*) FROM notifications WHERE user_id = ? AND is_read = 0',
                (current_user.id,)
            )
            unread_count = cursor.fetchone()[0]
            conn.close()
    
            # Retorna a contagem de notificações não lidas
            return jsonify({'count': unread_count})
        except Exception as e:
            app.logger.error(f"Erro ao carregar contagem de notificações não lidas: {e}")
            return jsonify({'count': 0})






    
    @app.route('/history')
    @login_required
    def history():
        conn = connect_to_sql_server()
        conn.autocommit = True
        cursor = conn.cursor()

        # Consulta SQL para carregar todos os registros da tabela "os" com filtros
        base_query = '''
        SELECT DISTINCT 
            os.id, 
            os.name, 
            os.created_at, 
            os.status, 
            os.data_implantacao,
            COALESCE(users.username, 'Desconhecido') AS username,
            STUFF((
                SELECT DISTINCT ', ' + sector.name
                FROM dbo.sector
                WHERE sector.os_id = os.id
                FOR XML PATH(''), TYPE).value('.', 'NVARCHAR(MAX)'), 1, 2, '') AS sectors
        FROM dbo.os
        LEFT JOIN dbo.users ON os.creator_id = users.id
        WHERE os.status != 'EXCLUIDO'
        '''
        params = []

        # Aplicando os filtros de busca
        search = request.args.get('search')
        if search:
            base_query += ' AND os.name LIKE ?'
            params.append(f'%{search}%')

        # Filtro de criador atualizado na rota history
        filter_by_creator = request.args.get('filter_by_creator')
        if filter_by_creator:
            base_query += ' AND users.username = ?'
            params.append(filter_by_creator)

        filter_year = request.args.get('filter_year')
        if filter_year:
            base_query += " AND ISDATE(os.created_at) = 1 AND DATEPART(YEAR, CONVERT(DATETIME, os.created_at, 120)) = ?"
            params.append(filter_year)

        filter_month = request.args.get('filter_month')
        if filter_month:
            base_query += " AND ISDATE(os.created_at) = 1 AND DATEPART(MONTH, CONVERT(DATETIME, os.created_at, 120)) = ?"
            params.append(int(filter_month))

        # Filtro para data de implantação
        filter_data_implantacao = request.args.get('filter_implementation_date')
        if filter_data_implantacao:
            try:
                parsed_date = datetime.strptime(filter_data_implantacao, '%Y-%m-%d').strftime('%Y-%m-%d')
                base_query += ' AND os.data_implantacao = ?'
                params.append(parsed_date)
            except ValueError:
                flash('Formato de data inválido para o filtro de Data de Implantação')

        # Filtros adicionais
        filter_vale_transporte = request.args.get('filter_vale_transporte')
        if filter_vale_transporte:
            base_query += ' AND os.vale_transporte = ?'
            params.append(filter_vale_transporte)

        filter_material = request.args.get('filter_material')
        if filter_material:
            base_query += ' AND os.material = ?'
            params.append(filter_material)

        filter_equipamento = request.args.get('filter_equipamento')
        if filter_equipamento:
            base_query += ' AND os.equipamento = ?'
            params.append(filter_equipamento)

        filter_cartao_produtividade = request.args.get('filter_cartao_produtividade')
        if filter_cartao_produtividade:
            base_query += ' AND os.cartao_produtividade = ?'
            params.append(filter_cartao_produtividade)

        filter_empresa_simples = request.args.get('filter_empresa_simples')
        if filter_empresa_simples:
            base_query += ' AND os.empresa_simples = ?'
            params.append(filter_empresa_simples)

        filter_retencao_issqn = request.args.get('filter_retencao_issqn')
        if filter_retencao_issqn:
            base_query += ' AND os.retencao_issqn = ?'
            params.append(filter_retencao_issqn)

        filter_contratar_funcionario_proprio = request.args.get('filter_contratar_funcionario_proprio')
        if filter_contratar_funcionario_proprio:
            base_query += ' AND os.contratar_funcionario_proprio = ?'
            params.append(filter_contratar_funcionario_proprio)

        filter_cesta_basica = request.args.get('filter_cesta_basica')
        if filter_cesta_basica:
            base_query += ' AND os.cesta_basica = ?'
            params.append(filter_cesta_basica)

        filter_administradora = request.args.get('filter_administradora')
        if filter_administradora:
            base_query += " AND os.administradora_nome LIKE ?"
            params.append(f"%{filter_administradora}%")  # Permite buscas parciais

        filter_cartao_combustivel = request.args.get('filter_cartao_combustivel')
        if filter_cartao_combustivel:
            base_query += ' AND os.cartao_combustivel = ?'
            params.append(filter_cartao_combustivel)

        # Adiciona GROUP BY antes da ordenação
        base_query += ' GROUP BY os.id, os.name, os.created_at, os.status, os.data_implantacao, users.username'

        # Ordenação
        order_by_date = request.args.get('order_by_date', 'desc')
        if order_by_date == 'asc':
            base_query += ' ORDER BY os.created_at ASC'
        else:
            base_query += ' ORDER BY os.created_at DESC'

        try:
            cursor.execute(base_query, params)
            orders = cursor.fetchall()

            # Converte os resultados em dicionários para renderização
            orders = [dict(zip([column[0] for column in cursor.description], order)) for order in orders]

            # Formata datas para o formato DD/MM/YYYY
            for order in orders:
                created_at = order.get('created_at')
                if created_at and isinstance(created_at, str):
                    try:
                        created_at_dt = datetime.strptime(created_at, '%Y-%m-%d %H:%M:%S')
                        order['created_at'] = created_at_dt.strftime('%d/%m/%Y')
                    except ValueError:
                        try:
                            created_at_dt = datetime.strptime(created_at, '%Y-%m-%d')
                            order['created_at'] = created_at_dt.strftime('%d/%m/%Y')
                        except ValueError:
                            order['created_at'] = 'N/A'
                else:
                    order['created_at'] = 'N/A'

                order['data_implantacao'] = format_date(order.get('data_implantacao'))

            # Busca todos os criadores distintos para o filtro dropdown
            cursor.execute('SELECT DISTINCT username FROM dbo.users')
            creators = [row[0] for row in cursor.fetchall()]

        except pyodbc.ProgrammingError as e:
            app.logger.error(f"Erro ao executar a query: {e}")
            flash("Erro ao carregar o histórico.")
            return redirect(url_for('index'))

        conn.close()

        return render_template('history.html', orders=orders, creators=creators, order_by_date=order_by_date)














    # Rota para reenviar ordem de serviço
    @app.route('/resend/<int:id>', methods=['POST'])
    @login_required
    def resend_os(id):
        conn = connect_to_sql_server()  # Função de conexão com SQL Server 2008
        conn.autocommit = True
        cursor = conn.cursor()
    
        try:
            cursor.execute('SELECT * FROM os WHERE id = ?', (id,))
            order = cursor.fetchone()
    
            if not order or (order.creator_id != current_user.id and current_user.sector not in ['COMERCIAL', 'ADMIN']):
                flash('Você não tem permissão para reenviar esta OS.')
                conn.close()
                return redirect(url_for('view_os', id=id))
    
            errata_reason = request.form.get('errata_reason')
            cursor.execute('UPDATE os SET errata_reason = ? WHERE id = ?', (errata_reason, id))
            cursor.execute('UPDATE sector SET viewed = 0, accepted_by = NULL, accepted_at = NULL WHERE os_id = ?', (id,))
            conn.commit()
    
            cursor.execute('SELECT DISTINCT name FROM sector WHERE os_id = ?', (id,))
            sectors = cursor.fetchall()
    
            created_at = get_current_brasilia_time()
            for sector in sectors:
                cursor.execute('SELECT id, username FROM users WHERE sector = ? AND is_viewer = 0', (sector[0],))
                users = cursor.fetchall()
                for user in users:
                    cursor.execute('SELECT email, username FROM users WHERE id = ?', (user[0],))
                    chief_email, chief_name = cursor.fetchone()
                    message = f'A OS abaixo foi atualizada. Verifique o arquivo PDF anexado. Errata: {errata_reason}'
                    send_email_notification(chief_email, chief_name, 'Errata de OS', message, id, order.name)
                    cursor.execute('INSERT INTO notifications (user_id, message, created_at, os_id) VALUES (?, ?, ?, ?)', (user[0], f'A OS {order.name} foi atualizada. Por favor, aceite novamente.', created_at, id))
                conn.commit()
    
            if order.pipedrive_link:
                subject = os.path.basename(order.file_path)
                message = f'Segue em anexo os documentos atualizados relacionados à ordem de serviço. Errata: {errata_reason}'
                attachments = [os.path.join(app.config['UPLOAD_FOLDER'], order.file_path)]
                if order.materiais_path:
                    attachments.append(os.path.join(app.config['UPLOAD_FOLDER'], order.materiais_path))
                if order.additional_file_path:
                    attachments.append(os.path.join(app.config['UPLOAD_FOLDER'], order.additional_file_path))
                send_email_notification(order.pipedrive_link, 'Pipedrive', subject, message, id, order.name, attachments=attachments, pipedrive=True)
    
            conn.close()
            flash('OS reenviada e notificação enviada a todos os setores selecionados. Todos devem aceitar novamente.')
            return redirect(url_for('view_os', id=id))
    
        except Exception as e:
            print(f"Error: {e}")
            flash('Ocorreu um erro ao reenviar a OS. Tente novamente.')
            conn.close()
            return redirect(url_for('view_os', id=id))


    # Rota para a página de guia
    @app.route('/guide')
    @login_required
    def guide():
        return render_template('guide.html')
    
    @app.route('/delete_version/<int:version_id>', methods=['POST'])
    @login_required
    def delete_os_version(version_id):
        conn = connect_to_sql_server()  # Função de conexão com SQL Server 2008
        cursor = conn.cursor()

        try:
            # Obter o ID da OS e o caminho do arquivo da versão a ser removida
            cursor.execute('SELECT os_id, file_path FROM os_versions WHERE id = ?', (version_id,))
            version = cursor.fetchone()

            if not version:
                flash('Versão não encontrada.')
                return redirect(url_for('index'))

            os_id, version_file_path = version

            # Deletar a versão selecionada
            cursor.execute('DELETE FROM os_versions WHERE id = ?', (version_id,))
            conn.commit()

            # Verificar se existem outras versões restantes
            cursor.execute('SELECT TOP 1 file_path FROM os_versions WHERE os_id = ? ORDER BY version_number DESC', (os_id,))
            latest_version = cursor.fetchone()

            if latest_version:
                # Atualizar o caminho do arquivo da OS com a última versão restante
                cursor.execute('UPDATE os SET file_path = ? WHERE id = ?', (latest_version[0], os_id))
                conn.commit()
            else:
                # Se não houver mais versões, configurar um valor nulo
                cursor.execute('UPDATE os SET file_path = NULL WHERE id = ?', (os_id,))
                conn.commit()

            # Remover o arquivo físico do servidor
            if os.path.exists(version_file_path):
                os.remove(version_file_path)

            flash('Versão removida com sucesso.')
        except Exception as e:
            flash('Ocorreu um erro ao remover a versão.')
            print(f"Erro ao remover a versão: {e}")
        finally:
            conn.close()

        return redirect(url_for('view_os', id=os_id))


    # Helper function to upload files if needed and return the relative path
    def upload_file_if_needed(form_file, current_file_path, folder, version_count):
        if form_file and allowed_file(form_file.filename):
            filename = secure_filename(form_file.filename)
            # Se for uma nova versão, adiciona 'ERRATA_' mesmo se o nome do arquivo for diferente
            if version_count > 1:  # Apenas adiciona 'ERRATA_' se for uma nova versão
                filename = f"ERRATA_{filename}"
            file_path = os.path.join(folder, filename)
            form_file.save(file_path)
            return filename
        return current_file_path if current_file_path else None

    # Rota para editar uma OS existente (com controle de versão)
    @app.route('/edit/<int:id>', methods=['GET', 'POST'])
    @login_required
    def edit_os(id):
        conn = connect_to_sql_server()  # Função de conexão ao SQL Server 2008
        cursor = conn.cursor()
    
        # Selecionar a OS específica
        cursor.execute('SELECT * FROM os WHERE id = ?', (id,))
        order = cursor.fetchone()
        if not order:
            flash('OS não encontrada.')
            conn.close()
            return redirect(url_for('index'))
        # --- MODIFICAÇÃO: transformar order em dicionário ---
        order = dict(zip([desc[0] for desc in cursor.description], order))
    
        # Verificar se o usuário pertence ao setor comercial
        cursor.execute('SELECT sector FROM users WHERE id = ?', (current_user.id,))
        user_sector = cursor.fetchone()
    
        if user_sector and user_sector[0] != 'COMERCIAL':
            flash('Você não tem permissão para editar esta OS.')
            conn.close()
            return redirect(url_for('view_os', id=id))
    
        form = EditOSForm()
    
        # Buscar setores já associados a esta OS
        cursor.execute("SELECT name FROM sector WHERE os_id = ?", (id,))
        setores_vinculados = [row[0] for row in cursor.fetchall()]
    
        # Preencher os campos do formulário com os valores atuais na primeira carga (GET)
        if request.method == 'GET':
            form.name.data = order['name']
            form.vale_transporte.data = order['vale_transporte']
            form.material.data = order['material']
            form.equipamento.data = order['equipamento']
            form.cartao_produtividade.data = order['cartao_produtividade']
            form.cesta_basica.data = order['cesta_basica']
            form.cartao_combustivel.data = order['cartao_combustivel']
            form.plano_saude.data = order['plano_saude']
            form.contratar_funcionario_proprio.data = order['contratar_funcionario_proprio']
            form.additional_file_title.data = order['additional_file_name']
            form.pipedrive_link.data = order['pipedrive_link']
            form.empresa_simples.data = order['empresa_simples']
            form.retencao_issqn.data = order['retencao_issqn']
            form.administradora.data = order['administradora']
            form.administradora_nome.data = order['administradora_nome']
            form.email_faturamento.data = order['email_faturamento']
            form.responsavel_financeiro.data = order['responsavel_financeiro']
            form.telefone_financeiro.data = order['telefone_financeiro']
            form.errata_reason.data = order['errata_reason'] or ''
            form.numero_contrato.data = order['numero_contrato']
            if order['data_implantacao']:
                form.data_implantacao.data = datetime.strptime(order['data_implantacao'], '%Y-%m-%d').date()
    
            # Marcar os checkboxes dos setores conforme registros já existentes
            form.rh.data = 'RH' in setores_vinculados
            form.semst.data = 'SEMST' in setores_vinculados
            form.comercial.data = 'COMERCIAL' in setores_vinculados
            form.financeiro.data = 'FINANCEIRO' in setores_vinculados
            form.suprimentos.data = 'SUPRIMENTOS' in setores_vinculados
            form.operacional.data = 'OPERACIONAL' in setores_vinculados
            form.dp.data = 'DP' in setores_vinculados
            form.ti.data = 'TI' in setores_vinculados
            form.contabilidade.data = 'CONTABILIDADE' in setores_vinculados
            # Adicione outros setores se houver
    
        if form.validate_on_submit():
            pipedrive_link = form.pipedrive_link.data
            errata_reason = form.errata_reason.data or ''
            data_implantacao = form.data_implantacao.data.strftime('%Y-%m-%d') if form.data_implantacao.data else None

            campos_alterados = []
            campos_para_comparar = [
                ('name', 'Nome'),
                ('vale_transporte', 'Vale Transporte'),
                ('material', 'Material'),
                ('equipamento', 'Equipamento'),
                ('cartao_produtividade', 'Cartão Produtividade'),
                ('cesta_basica', 'Cesta Básica'),
                ('cartao_combustivel', 'Cartão Combustível'),
                ('plano_saude', 'Plano de Saúde'),
                ('contratar_funcionario_proprio', 'Contratar Funcionário Próprio'),
                ('pipedrive_link', 'Link do Pipedrive'),
                ('empresa_simples', 'Empresa Simples'),
                ('retencao_issqn', 'Retenção ISSQN'),
                ('administradora', 'Tem administradora'),
                ('administradora_nome', 'Nome da administradora'),
                ('email_faturamento', 'E-mail para faturamento'),
                ('responsavel_financeiro', 'Responsável financeiro'),
                ('telefone_financeiro', 'Telefone financeiro'),
                ('data_implantacao', 'Data de implantação'),
                ('numero_contrato', 'Número do contrato'),
            ]
            for attr, label in campos_para_comparar:
                valor_antigo = order.get(attr)
                valor_novo = getattr(form, attr).data if hasattr(form, attr) else None
                # Tratar datas
                if attr == 'data_implantacao':
                    if valor_antigo:
                        valor_antigo = str(valor_antigo)
                    if valor_novo:
                        valor_novo = str(valor_novo)
                # Só adiciona se o valor antigo não for None/vazio e mudou para outro valor
                if (
                    valor_antigo not in [None, '', 'None']
                    and str(valor_antigo) != str(valor_novo)
                ):
                    campos_alterados.append(f"{label}: {valor_novo}")
    
            new_file_uploaded = False
            materiais_file_uploaded = False
            additional_file_uploaded = False
    
            # Gerar a contagem de versões
            cursor.execute('SELECT COUNT(*) FROM os_versions WHERE os_id = ?', (id,))
            version_count = cursor.fetchone()[0] + 1
    
            # Pegar o nome da última versão no histórico
            cursor.execute('SELECT TOP 1 file_path FROM os_versions WHERE os_id = ? ORDER BY version_number DESC', (id,))
            last_version = cursor.fetchone()
            last_version_file_path = last_version[0] if last_version else None
    
            # Caso seja uma nova versão (maior que a versão 1), manter o prefixo ERRATA_
            if version_count > 1:
                form.name.data = f"ERRATA_{form.name.data}" if "ERRATA_" not in form.name.data else form.name.data
    
            # Carregar arquivos se necessário
            relative_file_path = upload_file_if_needed(form.file.data, last_version_file_path, app.config['UPLOAD_FOLDER'], version_count)
            if relative_file_path != order['file_path']:
                new_file_uploaded = True
                form.name.data = relative_file_path
    
            relative_materiais_file_path = upload_file_if_needed(form.materiais_file.data, order['materiais_path'], app.config['UPLOAD_FOLDER'], version_count)
            if relative_materiais_file_path != order['materiais_path']:
                materiais_file_uploaded = True
    
            relative_additional_file_path = upload_file_if_needed(form.additional_file.data, order['additional_file_path'], app.config['UPLOAD_FOLDER'], version_count)
            additional_file_name = form.additional_file_title.data
            if relative_additional_file_path != order['additional_file_path']:
                additional_file_uploaded = True
    
            created_at = get_current_brasilia_time()
    
            if new_file_uploaded or materiais_file_uploaded or additional_file_uploaded:
                cursor.execute('''
                    INSERT INTO os_versions (os_id, file_path, created_at, version_number, materiais_path, additional_file_path, additional_file_name)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                ''', (id, relative_file_path, created_at, version_count, relative_materiais_file_path, relative_additional_file_path, additional_file_name))
    
                if new_file_uploaded:
                    cursor.execute('UPDATE os SET file_path = ?, name = ?, created_at = ? WHERE id = ?', (relative_file_path, form.name.data, created_at, id))
                if materiais_file_uploaded:
                    cursor.execute('UPDATE os SET materiais_path = ?, created_at = ? WHERE id = ?', (relative_materiais_file_path, created_at, id))
                if additional_file_uploaded:
                    cursor.execute('UPDATE os SET additional_file_path = ?, additional_file_name = ?, created_at = ? WHERE id = ?', (relative_additional_file_path, additional_file_name, created_at, id))
    
            # Atualizar os outros campos da OS
            plano_saude_value = form.plano_saude.data if form.plano_saude.data else ''
            cursor.execute('''
                UPDATE os SET 
                    vale_transporte = ?, 
                    material = ?, 
                    equipamento = ?, 
                    cartao_produtividade = ?, 
                    cesta_basica = ?, 
                    cartao_combustivel = ?, 
                    plano_saude = ?, 
                    contratar_funcionario_proprio = ?, 
                    pipedrive_link = ?, 
                    name = ?, 
                    empresa_simples = ?, 
                    retencao_issqn = ?, 
                    administradora = ?, 
                    administradora_nome = ?, 
                    email_faturamento = ?, 
                    responsavel_financeiro = ?, 
                    telefone_financeiro = ?, 
                    data_implantacao = ?, 
                    errata_reason = ?, 
                    created_at = ?,
                    numero_contrato = ?
                WHERE id = ?
            ''', (form.vale_transporte.data or '', form.material.data or '', form.equipamento.data or '', form.cartao_produtividade.data or '', form.cesta_basica.data or '', form.cartao_combustivel.data or '', plano_saude_value, form.contratar_funcionario_proprio.data or '', form.pipedrive_link.data or '', form.name.data, form.empresa_simples.data or '', form.retencao_issqn.data or '', form.administradora.data or '', form.administradora_nome.data or '', form.email_faturamento.data or '', form.responsavel_financeiro.data or '', form.telefone_financeiro.data or '', data_implantacao, errata_reason, created_at, form.numero_contrato.data, id))
    
            # ==== SETORES: REMOVE TODOS E INSERE NOVAMENTE CONFORME MARCADOS ====
            cursor.execute("DELETE FROM sector WHERE os_id = ?", (id,))
            setores = []
            if form.rh.data: setores.append('RH')
            if form.semst.data: setores.append('SEMST')
            if form.comercial.data: setores.append('COMERCIAL')
            if form.financeiro.data: setores.append('FINANCEIRO')
            if form.suprimentos.data: setores.append('SUPRIMENTOS')
            if form.operacional.data: setores.append('OPERACIONAL')
            if form.dp.data: setores.append('DP')
            if form.ti.data: setores.append('TI')
            if form.contabilidade.data: setores.append('CONTABILIDADE')
            # Adicione outros setores se houver

            # Identificar setores novos e já existentes
            setores_novos = [s for s in setores if s not in setores_vinculados]
            setores_ja_existentes = [s for s in setores if s in setores_vinculados]

            for setor_nome in setores:
                cursor.execute(
                    'SELECT id, username FROM users WHERE sector = ? AND is_viewer = 0 AND ativo = 0',
                    (setor_nome,)
                )
                users = cursor.fetchall()
                for user in users:
                    cursor.execute('''
                        INSERT INTO sector (name, os_id, user_id, viewed)
                        VALUES (?, ?, ?, ?)
                    ''', (setor_nome, id, user[0], 0))

                    # Notificação interna
                    cursor.execute('SELECT email, username FROM users WHERE id = ?', (user[0],))
                    chief_email, chief_name = cursor.fetchone()
                    cursor.execute('''
                        INSERT INTO notifications (user_id, message, created_at, os_id)
                        VALUES (?, ?, ?, ?)
                    ''', (user[0], f'OS atualizada: {form.name.data}', created_at, id))

                    # Envio de e-mail diferenciado
                    if setor_nome in setores_novos:
                        send_email_notification(
                            chief_email,
                            'Nova OS Criada - JB Conservadora',
                            {'username': chief_name, 'setor_nome': setor_nome},
                            id,
                            form.name.data,
                            tipo='criada'
                        )
                    else:
                        send_email_notification(
                            chief_email,
                            'Errata/Atualização de OS',
                            {'username': chief_name, 'setor_nome': setor_nome},
                            id,
                            form.name.data,
                            tipo='errata',
                            motivo_errata=errata_reason,
                            campos_alterados=campos_alterados
                        )
    
            # Envio de e-mail para o Pipedrive, se necessário (igual seu código)
            if form.pipedrive_link.data:
                attachments = []
                if relative_file_path:
                    attachments.append(os.path.join(app.config['UPLOAD_FOLDER'], relative_file_path))
                if relative_materiais_file_path:
                    attachments.append(os.path.join(app.config['UPLOAD_FOLDER'], relative_materiais_file_path))
                if relative_additional_file_path:
                    attachments.append(os.path.join(app.config['UPLOAD_FOLDER'], relative_additional_file_path))
    
                subject = os.path.basename(attachments[0]) if attachments else form.name.data
                message = 'Os documentos da Ordem de Serviço foram atualizados. Segue em anexo.'
    
                try:
                    app.logger.info(f"Tentando enviar email para Pipedrive: {form.pipedrive_link.data}")
                    app.logger.info(f"Arquivos anexados: {attachments}")
    
                    success = send_email_notification(
                        email=form.pipedrive_link.data,
                        subject=subject,
                        message=message,
                        os_id=id,
                        os_name=form.name.data,
                        attachments=attachments,
                        pipedrive=True
                    )
    
                    if success:
                        flash('OS enviada ao Pipedrive com sucesso!')
                    else:
                        flash('Erro ao enviar OS para o Pipedrive. Verifique os logs para mais detalhes.')
                except Exception as e:
                    app.logger.error(f"Erro ao enviar para o Pipedrive: {str(e)}")
                    app.logger.error(f"Stack trace: {traceback.format_exc()}")
                    flash(f"Erro ao enviar para o Pipedrive: {str(e)}", 'danger')
                    conn.rollback()
    
            conn.commit()
            conn.close()
            flash('OS atualizada com sucesso!')
            return redirect(url_for('view_os', id=id))
    
        conn.close()
        return render_template('edit_os.html', form=form, order=order)

    # Rota para exibir errata da ordem de serviço
    @app.route('/errata_reason/<int:id>', methods=['GET'])
    @login_required
    def errata_reason(id):
        conn = connect_to_sql_server()  # Função de conexão ao SQL Server 2008
        cursor = conn.cursor()

        try:
            cursor.execute('SELECT errata_reason FROM os WHERE id = ?', (id,))
            errata = cursor.fetchone()

            if not errata or not errata[0]:
                flash('Nenhuma errata encontrada para esta OS.')
                conn.close()
                return redirect(url_for('view_os', id=id))

            errata_reason_text = errata[0]  # Obter o valor da coluna errata_reason

        except Exception as e:
            flash('Ocorreu um erro ao buscar a errata.')
            print(f"Erro ao buscar errata: {e}")
            errata_reason_text = None
        finally:
            conn.close()

        return render_template('view_os.html', errata_reason=errata_reason_text, order_id=id)

    # Rota para cancelar ordem de serviço
    @app.route('/cancel/<int:id>', methods=['POST'])
    @login_required
    def cancel_os(id):
        cancellation_reason = request.form.get('cancellation_reason')
        responsible = current_user.username
        created_at = get_current_brasilia_time()

        conn = connect_to_sql_server()  # Função de conexão ao SQL Server 2008
        cursor = conn.cursor()

        try:
            cursor.execute('SELECT name FROM os WHERE id = ?', (id,))
            result = cursor.fetchone()
            if not result:
                flash('OS não encontrada.')
                conn.close()
                return redirect(url_for('index'))

            os_name = result[0]

            cursor.execute(
                'UPDATE os SET status = ?, canceled = 1 WHERE id = ?',
                ('CANCELADO', id))
            conn.commit()

            cursor.execute(
                '''
                INSERT INTO observations (os_id, sector, observation, responsible, created_at)
                VALUES (?, ?, ?, ?, ?)
                ''', (id, 'Cancelamento', cancellation_reason,
                      responsible, created_at))
            conn.commit()

            # Obter os setores envolvidos
            cursor.execute('SELECT DISTINCT name FROM sector WHERE os_id = ?', (id,))
            sectors = cursor.fetchall()

            for sector in sectors:
                cursor.execute(
                    'SELECT id, email, username FROM users WHERE sector = ? AND is_viewer = 0',
                    (sector[0],))
                users = cursor.fetchall()
                for user in users:
                    subject = 'Cancelamento da OS'
                    # user[2] é o username
                    send_email_notification(
                        email=user[1],
                        subject=subject,
                        message={'username': user[2]},
                        os_id=id,
                        os_name=os_name,
                        tipo='cancelada',
                        motivo_cancelamento=cancellation_reason
                    )

                    # Adicionar notificação interna
                    cursor.execute(
                        '''
                        INSERT INTO notifications (user_id, message, created_at, os_id)
                        VALUES (?, ?, ?, ?)
                        ''', (user[0], message, created_at, id))
                conn.commit()

            conn.close()
            flash('OS cancelada com sucesso.')
            return redirect(url_for('index'))

        except Exception as e:
            print(f"Error: {e}")
            flash('Ocorreu um erro ao cancelar a OS. Tente novamente.')
            conn.close()
            return redirect(url_for('view_os', id=id))


    # Rota para deletar ordem de serviço
    @app.route('/delete/<int:id>', methods=['POST'])
    @login_required
    def delete_os(id):
        conn = connect_to_sql_server()  # Função de conexão ao SQL Server 2008
        cursor = conn.cursor()

        try:
            cursor.execute('SELECT creator_id FROM os WHERE id = ?', (id,))
            result = cursor.fetchone()
            if not result:
                flash('OS não encontrada.')
                conn.close()
                return redirect(url_for('index'))

            if result[0] != current_user.id and current_user.sector != 'COMERCIAL':
                flash('Você não tem permissão para excluir esta OS.')
                conn.close()
                return redirect(url_for('view_os', id=id))

            cursor.execute('UPDATE os SET status = ? WHERE id = ?', ('EXCLUIDO', id))
            conn.commit()

            conn.close()

        except Exception as e:
            print(f"Error: {e}")
            flash('Ocorreu um erro ao excluir a OS. Tente novamente.')
            conn.close()

        flash('OS excluída com sucesso.')
        return redirect(url_for('index'))

    # Rota para gerenciar setores
    @app.route('/manage_sectors', methods=['GET', 'POST'])
    @login_required
    def manage_sectors():
        if current_user.sector != 'ADMIN':
            flash('Acesso negado.')
            return redirect(url_for('index'))

        conn = connect_to_sql_server()
        cursor = conn.cursor()

        if request.method == 'POST':
            sector_name = request.form.get('sector_name')
            if sector_name:
                cursor.execute(
                    '''
                    INSERT INTO sector (name)
                    VALUES (?)
                ''', (sector_name,))
                conn.commit()
                flash('Setor adicionado com sucesso!')
            else:
                flash('O nome do setor não pode estar vazio.')

        cursor.execute('SELECT DISTINCT name FROM sector')
        sectors = cursor.fetchall()

        conn.close()
        return render_template('manage_sectors.html', sectors=sectors)

    @app.route('/test_email')
    def test_email():
        try:
            app.logger.info("Iniciando teste de e-mail...")
            
            # Configurar o e-mail
            app.config['MAIL_SERVER'] = 'smtp.jbconservadora.com.br'
            app.config['MAIL_PORT'] = 587
            app.config['MAIL_USE_TLS'] = True
            app.config['MAIL_USERNAME'] = 'suporteti@jbconservadora.com.br'
            app.config['MAIL_PASSWORD'] = 'Kinghost@2023'
            app.config['MAIL_DEFAULT_SENDER'] = 'suporteti@jbconservadora.com.br'
            app.config['MAIL_MAX_EMAILS'] = None
            app.config['MAIL_ASCII_ATTACHMENTS'] = False
            app.config['MAIL_USE_SSL'] = False
            
            app.logger.info("Configurações do e-mail definidas:")
            app.logger.info(f"Servidor: {app.config['MAIL_SERVER']}")
            app.logger.info(f"Porta: {app.config['MAIL_PORT']}")
            app.logger.info(f"Usuário: {app.config['MAIL_USERNAME']}")
            app.logger.info(f"TLS: {app.config['MAIL_USE_TLS']}")
            app.logger.info(f"SSL: {app.config['MAIL_USE_SSL']}")
            
            # Enviar e-mail de teste
            msg = Message('Teste de E-mail - JB Conservadora',
                        sender=('JB Conservadora', app.config.get('SENDER_EMAIL')),
                        recipients=['comercial@jbconservadora.com.br'])
            msg.body = 'Este é um e-mail de teste do sistema.'
            
            app.logger.info("Tentando enviar e-mail de teste...")
            app.logger.info(f"Remetente: {msg.sender}")
            
            with app.app_context():
                mail.send(msg)
                
            app.logger.info("E-mail de teste enviado com sucesso!")
            flash('E-mail de teste enviado com sucesso!')
            return redirect(url_for('index'))
            
        except Exception as e:
            app.logger.error(f"Erro ao enviar e-mail de teste: {str(e)}")
            app.logger.error(f"Stack trace: {traceback.format_exc()}")
            flash('Erro ao enviar e-mail de teste. Verifique os logs para mais detalhes.')
            return redirect(url_for('index'))

    @app.route('/static/<path:filename>')
    def static_files(filename):
        return send_from_directory('static', filename)

    @app.route('/download_os_report', methods=['GET'])
    @login_required
    def download_os_report():
        user_id = current_user.id  # Obtém o ID do usuário logado
        pending_os = get_pending_os_for_user(user_id)  # Busca as OS pendentes para o usuário
        print(pending_os)  # Verifica os dados retornados
        
        if not pending_os:
            flash('Nenhuma ordem de serviço pendente encontrada.')
            return redirect(url_for('index'))
        
        # Converter cada linha para uma tupla para garantir que os 8 valores sejam interpretados corretamente
        pending_os_flat = [tuple(row) for row in pending_os]
        
        # Cria o DataFrame usando os dados convertidos
        df = pd.DataFrame(pending_os_flat, columns=[
            'ID', 
            'Nome', 
            'Usuário', 
            'Data de Criação', 
            'Status', 
            'Aceites', 
            'Total',
            'Aceite'  # Adicionando a nova coluna 'Aceite'
        ])

        # Definir o nome do arquivo
        file_name = 'os_pendentes.xlsx'

        # Gerar o arquivo Excel
        df.to_excel(file_name, index=False, engine='openpyxl')
        return send_file(file_name, as_attachment=True)

    return app

if __name__ == "__main__":
    app = create_app()
    app.run(host="192.168.1.64", port=8080)


