from datetime import datetime
import sqlite3
from flask import render_template_string
from celery import Celery
from celery.schedules import crontab
import sendgrid
from sendgrid.helpers.mail import Mail, Attachment, FileContent, FileName, FileType, Disposition
import base64
import os
import mimetypes
import traceback


def make_celery(app):
    celery = Celery(
        app.import_name,
        broker=app.config['CELERY_BROKER_URL'],
        backend=app.config['CELERY_RESULT_BACKEND']
    )
    celery.conf.update(app.config)
    return celery

celery = Celery()

def send_app_notification(user_id, message):
    conn = sqlite3.connect('site.db')
    c = conn.cursor()
    created_at = datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')
    c.execute('''
        INSERT INTO notifications (user_id, message, created_at)
        VALUES (?, ?, ?)
    ''', (user_id, message, created_at))
    conn.commit()
    conn.close()

def send_email_notification(email, subject, message, os_id, os_name=None, attachments=None, pipedrive=False):
    try:
        app.logger.info(f"Iniciando envio de email para {email}")
        app.logger.info(f"Parâmetros: subject={subject}, os_id={os_id}, os_name={os_name}, pipedrive={pipedrive}")
        
    host_url = "http://192.168.0.97:8080/"
    current_year = datetime.utcnow().year

        # Configuração do SendGrid
        sg = sendgrid.SendGridAPIClient(api_key=os.environ.get('SENDGRID_API_KEY'))
        
        # Renderização do template HTML baseado no tipo de envio
        if pipedrive:
            html_content = render_template('email_template_pipedrive.html',
                                        message=message,
                                        os_id=os_id,
                                        os_name=os_name,
                                        host_url=host_url,
                                        current_year=current_year)
        else:
            html_content = render_template('email_template.html',
                                        message=message,
                                        os_id=os_id,
                                        os_name=os_name,
                                        host_url=host_url,
                                        current_year=current_year)
        
        # Criação do objeto de email usando a estrutura correta do SendGrid
        mail_data = {
            "personalizations": [{
                "to": [{"email": email}],
                "subject": subject
            }],
            "from": {"email": os.environ.get('MAIL_DEFAULT_SENDER')},
            "content": [{
                "type": "text/html",
                "value": html_content
            }]
        }
        
        # Adição de anexos
        if attachments:
            mail_data["attachments"] = []
            for file_path in attachments:
                try:
                    if not os.path.exists(file_path):
                        app.logger.error(f"Arquivo não encontrado: {file_path}")
                        continue
                        
                    with open(file_path, 'rb') as f:
                        file_content = f.read()
                        file_name = os.path.basename(file_path)
                        file_type = mimetypes.guess_type(file_path)[0] or 'application/octet-stream'
                        
                        mail_data["attachments"].append({
                            "content": base64.b64encode(file_content).decode(),
                            "filename": file_name,
                            "type": file_type,
                            "disposition": "attachment"
                        })
                    app.logger.info(f"Anexo adicionado com sucesso: {file_name}")
                except Exception as e:
                    app.logger.error(f"Erro ao adicionar anexo {file_path}: {str(e)}")
        
        # Adição da logo como anexo inline apenas para emails não-Pipedrive
        if not pipedrive:
    try:
        with open('static/images/logo.png', 'rb') as img:
            img_data = img.read()
            encoded_img = base64.b64encode(img_data).decode()
                    mail_data["attachments"].append({
                        "content": encoded_img,
                        "filename": "logo.png",
                        "type": "image/png",
                        "disposition": "inline",
                        "content_id": "logo"
                    })
                app.logger.info("Logo adicionada com sucesso")
    except Exception as e:
                app.logger.error(f"Erro ao adicionar logo: {str(e)}")
        
        # Envio do email
        try:
            response = sg.client.mail.send.post(request_body=mail_data)
            app.logger.info(f"Email enviado com sucesso. Status code: {response.status_code}")
            app.logger.info(f"Headers da resposta: {response.headers}")
            return True
        except Exception as e:
            app.logger.error(f"Erro ao enviar email via SendGrid: {str(e)}")
            app.logger.error(f"Stack trace: {traceback.format_exc()}")
            return False
            
    except Exception as e:
        app.logger.error(f"Erro ao enviar email: {str(e)}")
        app.logger.error(f"Detalhes do erro: {type(e).__name__}")
        app.logger.error(f"Stack trace: {traceback.format_exc()}")
        return False

celery.conf.timezone = 'America/Sao_Paulo'
